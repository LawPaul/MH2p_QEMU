#!/usr/bin/env python3
"""Firmware-free checks for the local ModKit experiment harness."""
import json
from pathlib import Path
import stat
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo

import check_modkit as modkit


class ModKitChecks(unittest.TestCase):
    def test_scanout_waits_for_matching_pixels_with_bounded_jpeg_tolerance(self):
        with tempfile.TemporaryDirectory() as directory:
            guest = modkit.Guest.__new__(modkit.Guest)
            guest.output = Path(directory)
            guest.collect = Mock()
            expected = b"P6\n1 1\n255\n" + bytes((100, 110, 120))
            frames = iter((b"P6\n1 1\n255\n" + bytes((104, 110, 120)),
                           b"P6\n1 1\n255\n" + bytes((103, 109, 121))))
            guest.qmp = Mock(side_effect=lambda _, **args:
                             Path(args["filename"]).write_bytes(next(frames)))
            actual = guest.scanout("splash", expected, tolerance=3)
            self.assertTrue(actual.endswith(bytes((103, 109, 121))))
            guest.collect.assert_called_once_with(0.5)

    def test_native_scanout_requires_visible_pixels_and_cleared_splash(self):
        before = b"P6\n2 1\n255\n" + b"\0\0\xff\0\0\xff"
        visible = b"P6\n2 1\n255\n" + b"\xff\0\0\0\xff\0"
        hidden = b"P6\n2 1\n255\n" + bytes(6)
        result = modkit.verify_scanout(before, visible, hidden)
        self.assertEqual(result["changed_pixels"], 2)
        self.assertTrue(result["hidden_is_black"])
        with self.assertRaisesRegex(RuntimeError, "did not change"):
            modkit.verify_scanout(before, before, hidden)
        with self.assertRaisesRegex(RuntimeError, "did not clear"):
            modkit.verify_scanout(before, visible, visible)
        with self.assertRaisesRegex(ValueError, "dimensions or pixel count"):
            modkit.verify_scanout(before, visible[:-1], before)
        with self.assertRaisesRegex(ValueError, "Invalid native scanout"):
            modkit.verify_scanout(b"", visible, before)

    def test_background_script_remains_valid_with_console_status_suffix(self):
        guest = modkit.Guest.__new__(modkit.Guest)
        guest.command = Mock(side_effect=[
            (0, ""), (0, ""), (0, "script output"), (0, "diagnostics")])
        self.assertEqual(guest.script("display", background=True), "script output")
        command = guest.command.call_args_list[0].args[0]
        modkit.subprocess.run(
            ["sh", "-n"], input=command + "; echo __MODKIT_status:$?\n",
            text=True, check=True, capture_output=True)

    def test_graphics_guest_connects_renderer_and_cleans_up_processes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            renderer, qemu = Mock(), Mock()
            renderer.poll.return_value = qemu.poll.return_value = None
            with patch.object(modkit.subprocess, "Popen",
                              side_effect=[renderer, qemu]) as launch, \
                    patch.object(modkit.socket, "socket"), \
                    patch.object(modkit.Guest, "qmp_line"), \
                    patch.object(modkit.Guest, "qmp"):
                guest = modkit.Guest(
                    root / "qemu", root / "startup", root / "dtb", root / "disk",
                    root / "evidence", root / "catalog", root / "store",
                    root / "renderer", root / "programs")
                bridge = Path(guest.sockets.name) / "bridge"
                self.assertTrue(Path(str(bridge) + ".in").is_fifo())
                self.assertTrue(Path(str(bridge) + ".out").is_fifo())
                renderer_call, qemu_call = launch.call_args_list
                self.assertEqual(renderer_call.args[0], [str(root / "renderer")])
                self.assertEqual(renderer_call.kwargs["env"]["MH2P_SHADER_CACHE"],
                                 str(root / "programs"))
                self.assertIn(f"pipe,id=glbridge,path={bridge}", qemu_call.args[0])
                for setting in (
                        "tegra124-sor.experimental-configuration=on",
                        "tegra124-dc.experimental-window-scanout=on",
                        "tegra124-vic.experimental-execution=on",
                        "gk20a.experimental-engine-init=on"):
                    self.assertIn(setting, qemu_call.args[0])
                guest.close()
                renderer.terminate.assert_called_once()
                qemu.terminate.assert_called_once()
                self.assertTrue(renderer_call.kwargs["stdin"].closed)
                self.assertTrue(renderer_call.kwargs["stdout"].closed)
                self.assertFalse(bridge.parent.exists())

    def test_guest_clock_pacing(self):
        for paced in (False, True):
            with self.subTest(paced=paced), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with patch.object(modkit.subprocess, "Popen") as launch, \
                        patch.object(modkit.socket, "socket"), \
                        patch.object(modkit.Guest, "qmp_line"), \
                        patch.object(modkit.Guest, "qmp"):
                    guest = modkit.Guest(
                        root / "qemu", root / "startup", root / "dtb", root / "disk",
                        root / "evidence", root / "catalog", root / "store",
                        icount_sleep=paced)
                    command = launch.call_args.args[0]
                    self.assertEqual(
                        command[command.index("-icount") + 1],
                        "shift=1,align=off,sleep=on" if paced
                        else "shift=0,align=off,sleep=off")
                    guest.close()

    def test_graphics_renderer_is_cleaned_up_when_qemu_launch_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            renderer = Mock()
            renderer.poll.return_value = None
            with patch.object(modkit.subprocess, "Popen",
                              side_effect=[renderer, OSError("launch failed")]) as launch, \
                    patch.object(modkit.socket, "socket"):
                with self.assertRaisesRegex(OSError, "launch failed"):
                    modkit.Guest(
                        root / "qemu", root / "startup", root / "dtb", root / "disk",
                        root / "evidence", root / "catalog", root / "store",
                        root / "renderer", root / "programs")
                renderer.terminate.assert_called_once()
                self.assertTrue(launch.call_args_list[0].kwargs["stdin"].closed)
                command = json.loads((root / "evidence/command.json").read_text())
                bridge = next(arg for arg in command if arg.startswith("pipe,id=glbridge,"))
                self.assertFalse(Path(bridge.partition("path=")[2]).parent.exists())

    def test_pc_blob_requires_exact_contiguous_bytes(self):
        blob = modkit.VERSION.encode().ljust(25, b"\0")
        dump = "\r\n".join(
            f"{at:08X}:  {blob[at:at + 16].hex(' ').upper():47}  printable text"
            for at in range(0, len(blob), 16))
        self.assertEqual(modkit.pc_blob("echo pc\n" + dump), blob)
        with self.assertRaisesRegex(ValueError, "Noncontiguous"):
            modkit.pc_blob(dump.replace("00000010:", "00000011:"))
        with self.assertRaisesRegex(ValueError, "Invalid"):
            modkit.pc_blob(dump.replace("4D ", "XX ", 1))
        self.assertEqual(modkit.pc_blob("no dump received"), b"")

    def test_unpack_stages_only_declared_flat_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "modkit.zip"
            prefix = "Data/Test.fec/0/"
            metadata = {
                "Type": "filecopy", "PermissionFile": "755",
                "Mountpoint": "/mnt/persist_new",
                "Operations": [{"Type": "Copy", "Destination": "/mnt/persist_new",
                                "Files": [{"Source": "modkit_install.sh", "FileSize": 4}]}],
            }
            with ZipFile(archive, "w") as stream:
                stream.writestr(prefix + "modkit_install.sh", "test")
                stream.writestr(prefix + "installer.txt", json.dumps(metadata))
            script = modkit.unpack_package(archive, root / "media")
            self.assertEqual(script, "cp -p /fs/sda0/Data/Test.fec/0/modkit_install.sh "
                             "/mnt/persist_new/modkit_install.sh\n"
                             "chmod 755 /mnt/persist_new/modkit_install.sh\n")
            metadata["Operations"][0]["Files"][0]["Source"] = "../modkit_install.sh"
            with ZipFile(archive, "w") as stream:
                stream.writestr(prefix + "modkit_install.sh", "test")
                stream.writestr(prefix + "installer.txt", json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, "Invalid staged"):
                modkit.unpack_package(archive, root / "bad-media")

    def test_unpack_refuses_escape_and_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("../escape", "/absolute", "back\\slash", "link"):
                with self.subTest(name=name):
                    archive = root / "modkit.zip"
                    entry = ZipInfo(name)
                    if name == "link":
                        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                    with ZipFile(archive, "w") as stream:
                        stream.writestr(entry, "elsewhere")
                    with self.assertRaisesRegex(ValueError, "Unsupported package entry"):
                        modkit.unpack_package(archive, root / "media")
            self.assertFalse((root / "escape").exists())

    def test_fixture_partition_numbers_and_source_preservation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "source", root / "output"
            mbr = bytearray(512)
            mbr[446:462] = modkit.partition(
                177, modkit.CRASH_SECTOR, modkit.DISK_SIZE // 512 - modkit.CRASH_SECTOR)
            mbr[462:478] = modkit.partition(
                5, modkit.EXT_SECTOR, modkit.CRASH_SECTOR - modkit.EXT_SECTOR)
            mbr[510:] = b"\x55\xaa"
            ebr = bytearray(512)
            ebr[446:462] = modkit.partition(
                177, modkit.APP_SECTOR - modkit.EXT_SECTOR, modkit.APP_SIZE // 512)
            ebr[510:] = b"\x55\xaa"
            with source.open("wb") as stream:
                stream.truncate(modkit.DISK_SIZE)
                stream.write(mbr)
                stream.seek(modkit.EXT_SECTOR * 512)
                stream.write(ebr)
                stream.seek(modkit.APP_SECTOR * 512)
                stream.write(b"original app")
            swup, payload = root / "swup", root / "payload"
            swup.write_bytes(b"swup")
            payload.write_bytes(b"payload")
            modkit.create_disk(source, swup, payload, output)
            with source.open("rb") as stream:
                self.assertEqual(stream.read(512), mbr)
                stream.seek(modkit.EXT_SECTOR * 512)
                self.assertEqual(stream.read(512), ebr)
            with output.open("rb") as stream:
                stream.seek(modkit.APP_SECTOR * 512)
                self.assertEqual(stream.read(12), b"original app")
                at = modkit.EXT_SECTOR
                locations = {}
                for logical in range(1, 18):
                    stream.seek(at * 512)
                    block = stream.read(512)
                    relative, sectors = struct.unpack_from("<II", block, 454)
                    locations[logical] = at + relative
                    self.assertLessEqual(at + relative + sectors, modkit.CRASH_SECTOR)
                    if logical == 17:
                        self.assertEqual(block[462:478], bytes(16))
                    else:
                        at = modkit.EXT_SECTOR + struct.unpack_from("<I", block, 470)[0]
                for logical, expected in ((2, b"swup"), (7, b"payload")):
                    stream.seek(locations[logical] * 512)
                    self.assertEqual(stream.read(len(expected)), expected)
                self.assertEqual(len(set(locations.values())), 17)
            with source.open("r+b") as stream:
                stream.seek(modkit.EXT_SECTOR * 512 + 462)
                stream.write(b"unit disk link!!")
            with self.assertRaisesRegex(ValueError, "app-only"):
                modkit.create_disk(source, swup, payload, root / "must-not-exist")
            self.assertFalse((root / "must-not-exist").exists())


if __name__ == "__main__":
    unittest.main()
