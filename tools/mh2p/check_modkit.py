#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Locally test an experimental ModKit core install and cold restart in P2865 QNX."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import select
import shlex
import shutil
import socket
import stat
import struct
import subprocess
import tempfile
import time
import uuid
from zipfile import BadZipFile, ZipFile

from prepare import diagnostic_shell
from prepare_hmi_development import development_service_startup
from prepare_mnand import (
    APP_SECTOR, APP_SIZE, CRASH_SECTOR, DISK_SIZE, EXT_SECTOR, digest, partition,
)
from qnx6_image import build
from sparse_copy import copy_sparse


VERSION = "MH2p_ER_POG35_P2865"
VOLUMES = ((16, "/mnt/ota"), (5, "/mnt/persist_new"), (17, "/fs/sda0"),
           (4, "/mnt/misc1"), (6, "/mnt/irc"))
SERVICES = r"""#!/bin/ksh
set -e
export RUN_MODE=normal IPL_CONFIG_DIR=/etc/eso/production LOGFILES_DIR=/tmp
slogger -s 256
waitfor /dev/slog 5
random -U 103:103 -pt -i2
waitfor /dev/urandom 10
io-pkt-v6-hc
waitfor /dev/socket 10
ifconfig lo0 127.0.0.1 up
mkdir -p /mnt/persist_new/persistence
chown 1012:1012 /mnt/persist_new/persistence
setconf _CS_HOSTNAME mmx
setconf _CS_DOMAIN mib2p
/eso/bin/mapper
/eso/bin/broker --node mmx </dev/null >/tmp/broker.log 2>&1 &
sed '/\/usr\/bin\/runmode-mgr/,$d' /usr/sbin/ooc-starter.sh >/tmp/rstp-only.sh
sh /tmp/rstp-only.sh </dev/null >/tmp/rstp.log 2>&1
waitfor /dev/rstp/persistence 15
waitfor /tmp/rstpinitframe 15
/usr/bin/rccpersistencebackend -r /dev/rstp/persistence -m /etc/persistence_mapping.json </dev/null >/tmp/rcc-persistence.log 2>&1 &
/eso/bin/traceserver </dev/null >/tmp/traceserver.log 2>&1 &
cp /etc/eso/production/*.json /tmp/
sed 's@/run/enforcer/eso/bin/@/eso/bin/@g' /etc/eso/production/framework.json >/tmp/framework.json
cp /mnt/payload/servicemgr.json /tmp/servicemgr.json
export IPL_CONFIG_DIR=/tmp
cd /eso
/eso/bin/servicemgrmibhigh </dev/null >/tmp/servicemgr.log 2>&1 &
sleep 2
"""
DISPLAY = r"""
native-hdmi-probe --hdmi-only
sed 's/blit-config = nvidia/blit-config = mh2p-cpu/' /etc/graphics.conf >/tmp/graphics.conf
screen -c /tmp/graphics.conf
cd /eso
LD_PRELOAD=/lib/libmh2p-screen.so GLBRIDGE_W=1920 GLBRIDGE_H=720 ./bin/apps/displaymanager -splashShow 0 -2nd libdmfw.so -dbg 0 -dbgcl 1 -t </dev/null >/tmp/displaymanager.log 2>&1 &
waitfor /dev/name/local/ipte-dm 20
"""


def expected_file(text):
    path, separator, checksum = text.partition("=")
    if (not separator or not re.fullmatch(r"/[A-Za-z0-9_./-]+", path)
            or any(part in ("", ".", "..") for part in path[1:].split("/"))
            or not re.fullmatch(r"[0-9a-f]{64}", checksum)):
        raise argparse.ArgumentTypeError("Expected /absolute/guest/path=lowercase-sha256")
    return path, checksum


def pc_blob(output):
    result = bytearray()
    for line in output.replace("\r", "").splitlines():
        match = re.fullmatch(r"([0-9A-Fa-f]{8}):  (.+)", line)
        if match:
            if int(match[1], 16) != len(result):
                raise ValueError("Noncontiguous pc dump")
            fields = match[2][:47].split()
            if not fields or any(not re.fullmatch(r"[0-9A-Fa-f]{2}", field)
                                 for field in fields):
                raise ValueError("Invalid pc dump")
            result.extend(bytes.fromhex(" ".join(fields)))
    return bytes(result)


def scanout_pixels(data):
    header = re.match(rb"P6\n([1-9][0-9]*) ([1-9][0-9]*)\n255\n", data)
    if header is None:
        raise ValueError("Invalid native scanout PPM")
    size = int(header[1]), int(header[2])
    pixels = data[header.end():]
    if len(pixels) != size[0] * size[1] * 3:
        raise ValueError("Native scanout dimensions or pixel count differ")
    return size, pixels


def splash_reference(path, size):
    try:
        from PIL import Image
    except ImportError as error:
        raise RuntimeError("Display pixel verification requires Pillow") from error
    with Image.open(path) as image:
        if image.width > size[0] or image.height > size[1]:
            raise ValueError("Packaged splash exceeds the native test display")
        reference = Image.new("RGB", size)
        reference.paste(image.convert("RGB"), (0, 0))
    return f"P6\n{size[0]} {size[1]}\n255\n".encode() + reference.tobytes()


def verify_scanout(before, visible, hidden):
    decoded = [scanout_pixels(data) for data in (before, visible, hidden)]
    dimensions = decoded[0][0]
    if any(size != dimensions for size, _ in decoded):
        raise ValueError("Native scanout dimensions or pixel count differ")
    frames = [pixels for _, pixels in decoded]
    if frames[0] == frames[1]:
        raise RuntimeError("showimage did not change native scanout")
    if any(frames[2]):
        raise RuntimeError("Hiding showimage did not clear native scanout")
    return {
        "width": dimensions[0], "height": dimensions[1],
        "changed_pixels": sum(frames[0][at:at + 3] != frames[1][at:at + 3]
                              for at in range(0, len(frames[0]), 3)),
        "hidden_is_black": True,
        "before_sha256": hashlib.sha256(before).hexdigest(),
        "visible_sha256": hashlib.sha256(visible).hexdigest(),
        "hidden_sha256": hashlib.sha256(hidden).hexdigest(),
    }


def unpack_package(package, destination):
    """Extract data only; never run package contents on the host."""
    with ZipFile(package) as archive:
        names = set()
        total = 0
        if len(archive.infolist()) > 4096:
            raise ValueError("Package has too many entries")
        for item in archive.infolist():
            path = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            total += item.file_size
            if (not path.parts or path.is_absolute() or ".." in path.parts
                    or "\\" in item.filename or "\0" in item.filename
                    or any(ord(char) < 32 for char in item.filename)
                    or str(path) in names
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or total > 256 * 1024**2):
                raise ValueError(f"Unsupported package entry: {item.filename!r}")
            names.add(str(path))
            target = destination.joinpath(*path.parts)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
                target.chmod(0o755 if mode & 0o111 else 0o644)
    installers = list(destination.glob("Data/*/0/modkit_install.sh"))
    if len(installers) != 1:
        raise ValueError("Expected exactly one packaged core installer")
    source = installers[0].parent
    metadata = json.loads((source / "installer.txt").read_text())
    operations = metadata["Operations"]
    if (metadata["Type"] != "filecopy" or metadata["PermissionFile"] != "755"
            or metadata["Mountpoint"] != "/mnt/persist_new"
            or len(operations) != 1 or operations[0]["Type"] != "Copy"
            or operations[0]["Destination"] != "/mnt/persist_new"):
        raise ValueError("Unsupported FileCopy contract")
    files = operations[0]["Files"]
    seen = set()
    commands = []
    for item in files:
        name = item["Source"]
        if (not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in (".", "..")
                or name in seen or (source / name).stat().st_size != item["FileSize"]):
            raise ValueError(f"Invalid staged file: {name!r}")
        seen.add(name)
        original = "/fs/sda0/" + (source / name).relative_to(destination).as_posix()
        commands.append(f"cp -p {shlex.quote(original)} /mnt/persist_new/{name}")
        commands.append(f"chmod 755 /mnt/persist_new/{name}")
    if "modkit_install.sh" not in seen:
        raise ValueError("Core installer is not in the FileCopy operation")
    return "\n".join(commands) + "\n"


def create_disk(source, swup, payload, output):
    # Only the disposable copy is rewritten. Reject other layouts, even if they fit.
    if source.stat().st_size != DISK_SIZE:
        raise ValueError("Expected a prepare_mnand.py 4 GiB diagnostic disk")
    with source.open("rb") as stream:
        mbr = stream.read(512)
        stream.seek(EXT_SECTOR * 512)
        ebr = stream.read(512)
    if (mbr[510:] != b"\x55\xaa" or ebr[510:] != b"\x55\xaa"
            or mbr[446:462] != partition(177, CRASH_SECTOR,
                                       DISK_SIZE // 512 - CRASH_SECTOR)
            or mbr[462:478] != partition(5, EXT_SECTOR, CRASH_SECTOR - EXT_SECTOR)
            or any(mbr[478:510])
            or ebr[446:462] != partition(177, APP_SECTOR - EXT_SECTOR, APP_SIZE // 512)
            or any(ebr[462:510])):
        raise ValueError("Expected an app-only diagnostic disk, not a unit's disk")
    at = (APP_SECTOR + APP_SIZE // 512 + 2047) // 2048 * 2048
    volumes = []
    for logical in range(2, 18):
        image = swup if logical == 2 else payload if logical == 7 else None
        size = image.stat().st_size if image else (
            128 if logical in (4, 5, 16, 17) else 32) * 1024**2
        sectors = (size + 511) // 512
        volumes.append((at, sectors, image))
        at = (at + 2048 + sectors + 2047) // 2048 * 2048
    if at > CRASH_SECTOR:
        raise ValueError("Fixture volumes do not fit before the crash partition")
    copy_sparse(source, output)
    with output.open("r+b") as stream:
        stream.seek(EXT_SECTOR * 512 + 462)
        stream.write(partition(5, volumes[0][0] - EXT_SECTOR,
                               CRASH_SECTOR - volumes[0][0]))
        for index, (at, sectors, image) in enumerate(volumes):
            ebr = bytearray(512)
            ebr[446:462] = partition(177, 2048, sectors)
            if index + 1 < len(volumes):
                following = volumes[index + 1][0]
                ebr[462:478] = partition(5, following - EXT_SECTOR, CRASH_SECTOR - following)
            ebr[510:] = b"\x55\xaa"
            stream.seek(at * 512)
            stream.write(ebr)
            if image:
                stream.seek((at + 2048) * 512)
                with image.open("rb") as incoming:
                    shutil.copyfileobj(incoming, stream)


class Guest:
    def __init__(self, qemu, startup, dtb, disk, output, catalog, store,
                 renderer=None, shader_cache=None, icount_sleep=False):
        output.mkdir()
        self.output = output
        self.pending = bytearray()
        self.captured = bytearray()
        self.sockets = tempfile.TemporaryDirectory(prefix="mh2p-modkit-")
        address = str(Path(self.sockets.name) / "uart")
        self.log = (output / "uart.log").open("wb")
        self.errors = (output / "qemu.log").open("wb")
        self.console = socket.socket(socket.AF_UNIX)
        filename = str(disk).replace(",", ",,")
        command = [
            str(qemu), "-M", "mh2p", "-S", "-kernel", str(startup), "-dtb", str(dtb),
            "-display", "none", "-monitor", "none", "-qmp", "stdio", "-nic", "none",
            "-serial", "null", "-serial", f"unix:{address},server=on,wait=off",
            "-icount", f"shift={int(icount_sleep)},align=off,"
            f"sleep={'on' if icount_sleep else 'off'}",
            "-drive", f"if=sd,index=0,format=raw,file={filename}",
        ]
        self.process = None
        self.renderer = None
        self.renderer_files = ExitStack()
        try:
            if renderer:
                bridge = Path(self.sockets.name) / "bridge"
                for suffix in (".in", ".out"):
                    os.mkfifo(str(bridge) + suffix)
                tx = self.renderer_files.enter_context(
                    open(str(bridge) + ".out", "r+b", buffering=0))
                rx = self.renderer_files.enter_context(
                    open(str(bridge) + ".in", "r+b", buffering=0))
                errors = self.renderer_files.enter_context(
                    (output / "renderer.log").open("wb"))
                env = {key: value for key, value in os.environ.items()
                       if not key.startswith("MH2P_GL_") and key != "MH2P_SHADER_CACHE"}
                env.update(EGL_PLATFORM="surfaceless", LIBGL_ALWAYS_SOFTWARE="1",
                           MH2P_GL_FRAME=str(output / "renderer.ppm"))
                if shader_cache:
                    env["MH2P_SHADER_CACHE"] = str(shader_cache)
                self.renderer = subprocess.Popen(
                    [str(renderer)], stdin=tx, stdout=rx, stderr=errors, env=env)
                command += [
                    "-chardev", f"pipe,id=glbridge,path={bridge}",
                    "-global", "tegra124-sor.experimental-configuration=on",
                    "-global", "tegra124-dc.experimental-window-scanout=on",
                    "-global", "tegra124-vic.experimental-execution=on",
                    "-global", "gk20a.experimental-engine-init=on",
                    "-d", "guest_errors",
                ]
            (output / "command.json").write_text(json.dumps(command, indent=2) + "\n")
            self.process = subprocess.Popen(
                command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=self.errors, bufsize=0)
            self.qmp_line()
            self.qmp("qmp_capabilities")
            self.console.connect(address)
            self.qmp("chardev-change", id="serial0", backend={"type": "mh2p-rstp", "data": {}})
            self.qmp("qom-set", path="/chardevs/serial0", property="persistence-catalog",
                     value=str(catalog))
            self.qmp("qom-set", path="/chardevs/serial0", property="persistence-file",
                     value=str(store))
        except BaseException:
            self.close()
            raise

    def qmp_line(self):
        deadline = time.monotonic() + 15
        while b"\n" not in self.pending:
            if not select.select([self.process.stdout], [], [],
                                 max(0, deadline - time.monotonic()))[0]:
                raise TimeoutError("QMP response timed out")
            data = os.read(self.process.stdout.fileno(), 65536)
            if not data:
                raise RuntimeError("QEMU exited during QMP")
            self.pending.extend(data)
        line, _, self.pending = self.pending.partition(b"\n")
        return json.loads(line)

    def qmp(self, command, **arguments):
        request = {"execute": command, "arguments": arguments}
        self.process.stdin.write((json.dumps(request) + "\n").encode())
        while True:
            response = self.qmp_line()
            if "error" in response:
                raise RuntimeError(f"QMP {command}: {response['error']}")
            if "return" in response:
                return response["return"]

    def collect(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if self.renderer is not None and self.renderer.poll() is not None:
                raise RuntimeError(f"Graphics renderer exited with {self.renderer.returncode}")
            if self.process.poll() is not None:
                raise RuntimeError(f"QEMU exited with {self.process.returncode}")
            if select.select([self.console], [], [],
                             min(0.1, max(0, deadline - time.monotonic())))[0]:
                chunk = self.console.recv(65536)
                if not chunk:
                    raise RuntimeError("Guest serial connection closed")
                self.captured.extend(chunk)
                self.log.write(chunk)
                self.log.flush()

    def wait(self, marker, start=0, timeout=180):
        deadline = time.monotonic() + timeout
        while marker not in self.captured[start:]:
            if time.monotonic() >= deadline:
                status = self.qmp("query-status")
                registers = self.qmp("human-monitor-command",
                                     **{"command-line": "info registers"})
                (self.output / "timeout-cpu.log").write_text(
                    json.dumps(status) + "\n" + registers)
                raise TimeoutError(f"Guest did not reach {marker!r}; see {self.output}")
            self.collect(0.1)

    def command(self, text, required=True):
        marker = "__MODKIT_" + uuid.uuid4().hex
        start = len(self.captured)
        payload = (text + "; echo " + marker + ":$?\n").encode()
        for offset in range(0, len(payload), 8):
            self.console.sendall(payload[offset:offset + 8])
            time.sleep(0.001)
        self.wait(("\n" + marker + ":").encode(), start)
        pattern = re.compile(rb"(?m)^" + marker.encode() + rb":(\d+)\r?\n")
        deadline = time.monotonic() + 180
        match = pattern.search(self.captured[start:])
        while match is None:
            if time.monotonic() >= deadline:
                raise TimeoutError("Incomplete guest command status line")
            self.collect(0.1)
            match = pattern.search(self.captured[start:])
        self.wait(b"mh2p# ", start + match.end())
        self.collect(0.1)
        output = bytes(self.captured[start:]).decode(errors="replace").replace("\r", "")
        status = int(match[1])
        if status and required:
            raise RuntimeError(f"Guest command exited {status}: {text}; see {self.output}")
        return status, output

    def boot(self, executable_volumes, initialize):
        self.qmp("cont")
        self.wait(b"MH2P diagnostic shell: normal services are NOT started.")
        self.wait(b"mh2p# ")
        self.command("devg-nvsku && waitfor /dev/nvsku/sku && devg-nvos && waitfor /dev/nvos && devg-nvgpio && waitfor /dev/nvgpio")
        self.command("devb-sdmmc-tegra3 blk cache=10m sdio addr=0x700b0600,irq=63,emmc,bw=8,clk=52000000,timing=hs disk name=mnanda; waitfor /dev/mnanda0t177.17 10 && mount -tqnx6 -oro /dev/mnanda0t177.1 /mnt/app")
        self.command("res_init -d 0,31 && ifsloader -s 32505856 -a 18087936 -r 0x92000000,0x0B400000 -m / -v -n0 -d /mnt/app/img_restore/main_stage2.ifs.lzo")
        self.command(". /etc/global.env && export LD_LIBRARY_PATH=/lib:/usr/lib:/eso/lib:/armle/lib:/armle/usr/lib && mount -tqnx6 -oro /dev/mnanda0t177.7 /mnt/payload")
        self.command("pipe & waitfor /dev/pipe 10")
        for logical, mount in VOLUMES:
            prefix = f"mkqnx6fs -q /dev/mnanda0t177.{logical} && " if initialize else ""
            options = " -onoexec,nosuid" if logical != 17 and not executable_volumes else ""
            self.command(prefix + f"mount -tqnx6{options} /dev/mnanda0t177.{logical} {mount}")
        self.command("mount -uw /mnt/app")

    def scanout(self, name, expected=None, tolerance=0):
        reference = scanout_pixels(expected) if expected is not None else None
        deadline = time.monotonic() + 60
        path = self.output / f"{name}.ppm"
        while True:
            self.qmp("screendump", device="display0", filename=str(path))
            data = path.read_bytes()
            size, pixels = scanout_pixels(data)
            if reference is None:
                ready = any(pixels)
            else:
                ready = size == reference[0] and (
                    pixels == reference[1] if not tolerance else
                    all(abs(actual - wanted) <= tolerance
                        for actual, wanted in zip(pixels, reference[1])))
            if ready:
                return data
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Native {name} frame did not match; see {path}")
            self.collect(0.5)

    def script(self, name, background=False):
        if background:
            log, result = f"/tmp/modkit-{name}.log", f"/tmp/modkit-{name}.status"
            self.command(
                f"(on -p 10 /bin/ksh /mnt/payload/{name}.sh </dev/null; "
                f"echo $? >{result}) >{log} 2>&1 & modkit_script_pid=$!")
            deadline = time.monotonic() + 180
            while self.command(f"test -f {result}", required=False)[0]:
                if time.monotonic() >= deadline:
                    self.command(f"pidin ar; pidin -p displaymanager; "
                                 f"pidin -p showimage; cat {log}", required=False)
                    raise TimeoutError(f"Guest {name} script timed out; see {self.output}")
                self.collect(1)
            status, output = self.command(
                f'cat {log}; (exit "$(cat {result})")', required=False)
        else:
            status, output = self.command(
                f"on -p 10 /bin/ksh /mnt/payload/{name}.sh </dev/null", required=False)
        _, diagnostics = self.command(
            "pidin ar; cat /tmp/servicemgr.log /tmp/rcc-persistence.log; "
            "if [ -f /mnt/ota/core-install.log ]; then cat /mnt/ota/core-install.log; fi; "
            "if [ -f /fs/sda0/Logs/_Native_Update.log ]; then cat /fs/sda0/Logs/_Native_Update.log; fi",
            required=False)
        if status:
            errors = "\n".join(line for line in diagnostics.splitlines()
                               if " ERROR:" in line or "Permission denied" in line)[-2000:]
            raise RuntimeError(f"Guest {name} script exited {status}; see {self.output}\n{errors}")
        return output

    def close(self):
        for process in (self.process, self.renderer):
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        if self.process is not None:
            self.process.stdin.close()
            self.process.stdout.close()
        self.renderer_files.close()
        self.console.close()
        self.log.close()
        self.errors.close()
        self.sockets.cleanup()


def check(args):
    args.output.mkdir(parents=True, exist_ok=False)
    report = {
        "passed": False, "scope": "core-install-and-cold-restart-with-manual-filecopy",
        "full_swup_acceptance_verified": False, "manual_filecopy_staging": True,
        "manual_boot_wrapper_staging": False, "core_installer_verified": False,
        "reboot_verified": False, "firmware_persistence_roundtrip": False,
        "noexec_enforcement_verified": False,
        "firmware_persistence_across_restart": False, "display_postscript_verified": False,
        "native_splash_scanout_verified": False,
        "hmi_or_rf_verified": False, "guest_firmware": VERSION,
        "synthetic_firmware_version_provisioning": VERSION, "mount_profile": args.mount_profile,
        "expected_files": dict(args.expected_file), "qemu_binary": str(args.qemu),
    }
    print(f"Evidence: {args.output}", flush=True)
    try:
        report["input_sha256"] = {
            name: digest(path) for name, path in (
                ("package", args.package), ("mnand", args.mnand), ("swup", args.swup),
                ("mcc_xml", args.mcc_xml), ("rcc_catalog", args.rcc_catalog),
                ("qemu", args.qemu),
                ("servicemgr", args.service_config / "servicemgr.json"),
                ("dsistartup", args.service_config / "dsistartup.json"))}
        if args.renderer:
            report["input_sha256"]["renderer"] = digest(args.renderer)
            programs = sorted(args.shader_cache.glob("*.program"))
            if not programs:
                raise ValueError("Original diagnostic shader program cache is empty")
            report["shader_cache_sha256"] = {path.name: digest(path) for path in programs}
        manifest = json.loads((args.media / "manifest.json").read_text())
        image = (args.media / "startup.bin").read_bytes()
        dtb = args.media / "board.dtb"
        if (hashlib.sha256(image).hexdigest() != manifest["startup_sha256"]
                or digest(dtb) != manifest["dtb_sha256"]):
            raise ValueError("Prepared boot media differs from its manifest")
        report["input_sha256"]["startup"] = manifest["startup_sha256"]
        report["input_sha256"]["dtb"] = manifest["dtb_sha256"]
        if args.graphics_media:
            graphics_manifest = json.loads((args.graphics_media / "manifest.json").read_text())
            image = (args.graphics_media / "startup.bin").read_bytes()
            checksum = hashlib.sha256(image).hexdigest()
            if checksum != graphics_manifest["startup_sha256"]:
                raise ValueError("Graphics startup differs from its manifest")
            report["input_sha256"]["graphics_startup"] = checksum
        fs_offset = struct.unpack_from("<I", image, 40)[0] + 8
        image, _ = diagnostic_shell(image, fs_offset, priority=30)
        report["diagnostic_startup_sha256"] = hashlib.sha256(image).hexdigest()
        with tempfile.TemporaryDirectory(prefix="private-media-", dir=args.output) as temporary:
            work = Path(temporary)
            tree = work / "payload"
            tree.mkdir()
            staging = unpack_package(args.package, tree / "media")
            shutil.copyfile(args.mcc_xml, tree / "mcc_countrycode.xml")
            manager = development_service_startup(
                (args.service_config / "servicemgr.json").read_text(),
                (args.service_config / "dsistartup.json").read_text(), ["persistence"])
            (tree / "servicemgr.json").write_text(json.dumps(manager))
            expected = "".join(
                f'test "$(/mnt/app/eso/bin/apps/.modkit-native-core/sha256 < {shlex.quote(path)})" = {checksum}\n'
                for path, checksum in args.expected_file)
            verify = "/bin/ksh /mnt/ota/modkit/NativeMods/modkit.sh check-files\n" + expected
            verify += (
                "for temporary in /mnt/app/eso/bin/apps/.modkit-support-* "
                "/mnt/app/eso/bin/apps/.modkit-native-core/patch-*; do\n"
                "    if [ -e \"$temporary\" ] || [ -L \"$temporary\" ]; then\n"
                "        echo 'MODKIT_TEST ERROR: executable snapshot was not cleaned' >&2\n"
                "        exit 1\n"
                "    fi\n"
                "done\n")
            (tree / "verify.sh").write_text("#!/bin/ksh\nset -e\n" + verify)
            install = SERVICES + (
                f"/eso/bin/dumb_persistence_writer --flush 46924065 401 "
                f"{VERSION.encode().ljust(25, bytes(1)).hex()} </dev/null\n"
                "/mnt/app/armle/usr/bin/pc b:46924065:401 </dev/null\n"
                "mount -tqnx6 /dev/mnanda0t177.2 /\n") + staging + (
                "MEDIA_PATH=/fs/sda0 /bin/ksh /mnt/persist_new/modkit_install.sh "
                "</dev/null >/mnt/ota/core-install.log 2>&1\n") + verify + "sync\n"
            reboot = SERVICES + (
                "/mnt/app/armle/usr/bin/pc b:46924065:401 </dev/null\n") + verify + (
                "test ! -f /mnt/ota/modkit/NativeMods/disabled\n"
                "grep -F 'MODKIT_PATCH: published files verified' /mnt/ota/modkit/Logs/_Native_Boot.log\n"
                "pidin ar | grep -E '^ *[0-9]+ /eso/bin/servicemgrmibhigh0( |$)'\n"
                "sync\n")
            (tree / "install.sh").write_text(install)
            (tree / "reboot.sh").write_text(reboot)
            postscripts = list((tree / "media").glob("Data/*POSTSCRIPT*/0/modkit.sh"))
            if args.probe_display:
                if len(postscripts) != 1:
                    raise ValueError("Expected one packaged postscript")
                splashes = list((tree / "media").glob("Data/*/0/splashscreen.jpg"))
                if len(splashes) != 1:
                    raise ValueError("Expected one packaged splash image")
                postscript = "/fs/sda0/" + postscripts[0].relative_to(tree / "media").as_posix()
                (tree / "display.sh").write_text(
                    "#!/bin/ksh\nset -e\nexport GRAPHICS_ROOT=/lib\n" + DISPLAY)
                (tree / "postscript.sh").write_text(
                    "#!/bin/ksh\nset -e\n"
                    + f"/bin/ksh -x {shlex.quote(postscript)} </dev/null\n"
                    + "grep -F -- '----- Done ModKit update from /fs/sda0 -----' "
                    "/fs/sda0/Logs/_ModKit_Update.log\n")
                for name, operation in (
                        ("show", "s 0 /mnt/persist_new/splashscreen.jpg"), ("hide", "h 0")):
                    (tree / f"{name}.sh").write_text(
                        "#!/bin/ksh\nset -e\n"
                        f"/mnt/app/eso/bin/apps/showimage {operation} </dev/null\n")
            build(str(tree), str(work / "payload.qnx6"))
            disk = work / "mnand.bin"
            create_disk(args.mnand, args.swup, work / "payload.qnx6", disk)
            startup = work / "startup.bin"
            startup.write_bytes(image)
            version_blob = VERSION.encode().ljust(25, bytes(1))
            for name in ("install", "reboot"):
                guest = Guest(args.qemu, startup, dtb, disk, args.output / name,
                              args.rcc_catalog, args.output / "rcc-store.txt",
                              args.renderer, args.shader_cache, args.pace_clock)
                try:
                    guest.boot(args.mount_profile == "executable-bench", name == "install")
                    if name == "install":
                        guest.command("cp -Rp /mnt/payload/media/. /fs/sda0/ && mkdir -p /mnt/misc1/connectivity && cp /mnt/payload/mcc_countrycode.xml /mnt/misc1/connectivity/mcc_countrycode.xml")
                    output = guest.script(name)
                    if pc_blob(output) != version_blob:
                        raise RuntimeError(f"Wrong firmware persistence readback during {name}")
                    if args.mount_profile == "fstab":
                        for helper in ("/mnt/persist_new/native_sha256",
                                       "/mnt/ota/modkit/NativeMods/sha256"):
                            status, rejection = guest.command(
                                f"{helper} </dev/null", required=False)
                            if status == 0 or "Permission denied" not in rejection:
                                raise RuntimeError(f"noexec enforcement was not preserved: {helper}")
                        report["noexec_enforcement_verified"] = name == "reboot"
                    if name == "install":
                        report["core_installer_verified"] = True
                        report["firmware_persistence_roundtrip"] = True
                    else:
                        report["reboot_verified"] = True
                        report["firmware_persistence_across_restart"] = True
                        if args.probe_display:
                            guest.command(
                                "export GRAPHICS_ROOT=/lib "
                                "LIBIMG_CFGFILE=/eso/hmi/graphics/img.conf "
                                "LD_LIBRARY_PATH=$LD_LIBRARY_PATH:/armle/lib/dll")
                            guest.command("mount -tqnx6 /dev/mnanda0t177.2 /")
                            guest.command("nvmemctrl && devg-nvclock && waitfor /dev/nvclock 5 && devg-nvpowergate && waitfor /dev/nvpowergate 5 && powergate_init && clock_init && devg-nvsys && waitfor /dev/nvsys/tegra_chip_id 5 && devg-nvrm && waitfor /dev/nvmap 5 && waitfor /dev/nvhost-ctrl 5")
                            try:
                                guest.script("display", background=True)
                                before = guest.scanout("before")
                                reference = splash_reference(splashes[0], scanout_pixels(before)[0])
                                guest.script("show", background=True)
                                visible = guest.scanout("splash", reference, tolerance=3)
                                guest.script("hide", background=True)
                                size, rgb = scanout_pixels(before)
                                cleared = f"P6\n{size[0]} {size[1]}\n255\n".encode() + bytes(len(rgb))
                                hidden = guest.scanout("hidden", cleared)
                                pixels = verify_scanout(before, visible, hidden)
                                pixels["splash_max_channel_error"] = max(
                                    abs(actual - wanted)
                                    for actual, wanted in zip(scanout_pixels(visible)[1],
                                                              scanout_pixels(reference)[1]))
                                report["native_splash_scanout"] = pixels
                                report["native_splash_scanout_verified"] = True
                                guest.script("postscript", background=True)
                                guest.script("verify")
                                report["display_postscript_verified"] = True
                            finally:
                                guest.command("if [ -f /tmp/displaymanager.log ]; then cat /tmp/displaymanager.log; fi",
                                              required=False)
                finally:
                    guest.close()
            report["passed"] = True
    except (OSError, ValueError, RuntimeError, BadZipFile, struct.error) as error:
        report["error"] = f"{type(error).__name__}: {error}"
        print(report["error"], flush=True)
    finally:
        (args.output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return report["passed"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", type=Path,
                        default=Path(__file__).resolve().parents[2] / "build/qemu-system-arm")
    parser.add_argument("--media", type=Path, required=True, help="prepared P2865 startup/DTB/manifest directory")
    parser.add_argument("--mnand", type=Path, required=True, help="app-only prepare_mnand.py disk; never modified")
    parser.add_argument("--swup", type=Path, required=True, help="original P2865 swup.img")
    parser.add_argument("--package", type=Path, required=True, help="experimental ModKit ZIP")
    parser.add_argument("--mcc-xml", type=Path, required=True, help="original private MCC XML")
    parser.add_argument("--service-config", type=Path, required=True,
                        help="original servicemgr.json/dsistartup.json directory")
    parser.add_argument("--rcc-catalog", type=Path, required=True,
                        help="RCC catalog with M4 defaults and diagnostic provisioning")
    parser.add_argument("--expected-file", action="append", type=expected_file, required=True,
                        help="independently expected /guest/path=sha256; repeatable")
    parser.add_argument("--mount-profile", choices=("fstab", "executable-bench"), default="fstab",
                        help="fstab preserves noexec; executable-bench explicitly relaxes test volumes")
    parser.add_argument("--pace-clock", action="store_true",
                        help="pace idle guest time to avoid artificial OOC watchdog timeouts")
    parser.add_argument("--probe-display", action="store_true",
                        help="also try stock display/postscript; requires diagnostic graphics boot media")
    parser.add_argument("--graphics-media", type=Path,
                        help="diagnostic graphics startup/manifest directory, for --probe-display")
    parser.add_argument("--renderer", type=Path,
                        help="diagnostic GLES host renderer, required with --probe-display")
    parser.add_argument("--shader-cache", type=Path,
                        help="original diagnostic shader program cache, required with --probe-display")
    parser.add_argument("--output", type=Path, required=True, help="new report directory")
    args = parser.parse_args()
    for name in ("qemu", "media", "mnand", "swup", "package", "mcc_xml",
                 "service_config", "rcc_catalog", "output"):
        setattr(args, name, getattr(args, name).resolve())
    if len(dict(args.expected_file)) != len(args.expected_file):
        parser.error("--expected-file paths must be unique")
    if any(args.probe_display != bool(value)
           for value in (args.graphics_media, args.renderer, args.shader_cache)):
        parser.error("--probe-display, --graphics-media, --renderer and --shader-cache "
                     "must be supplied together")
    if args.graphics_media:
        args.graphics_media = args.graphics_media.resolve()
        args.renderer = args.renderer.resolve()
        args.shader_cache = args.shader_cache.resolve()
    if not check(args):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
