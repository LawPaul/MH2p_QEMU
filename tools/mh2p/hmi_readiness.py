#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check original HMI startup evidence, not sustained unit readiness."""
import argparse
from pathlib import Path
import re
import shlex


DISPLAY_SUCCESS = (
    rb"\bDEBUG[ \t]+<Fw\.Display>[ \t]+"
    rb"waitForDSIDisplayManagement: succeeded!")
DISPLAY_TIMEOUT = b"NATIVE_HMI_DISPLAY_WAIT_TIMEOUT"
DISPLAY_LOG_ERROR = b"NATIVE_HMI_DISPLAY_LOG_ERROR"
HMI_BUNDLE_FAILURE = (
    rb"\bERROR[ \t]+<Fw\.Startup>[ \t]+"
    rb"Start of Bundle ATIPHMIPAG2p failed!")
DISPLAY_FAILURE = (
    rb"\bERROR[ \t]+<Fw\.Display>[ \t]+"
    rb"waitForDSIDisplayManagement: failed!")
MMX_WATCHDOG_FAILURE = re.compile(
    rb"(?m)^[ \t\r]*(?P<event>"
    rb"\[OOC:WTD:ERR\][ \t]+Request System Reset: "
    rb"service manager alive timeout|"
    rb"[A-Z][a-z]{2}[ \t]+[0-9]{1,2}[ \t]+"
    rb"[0-9]{2}:[0-9]{2}:[0-9]{2}[ \t]+"
    rb"[0-9]+[ \t]+[0-9]+[ \t]+[0-9]+[ \t]+"
    rb"\[[0-9]+\][ \t]+[0-9:.]+[ \t]+"
    rb"ERROR[ \t]+<Fw\.Error>[ \t]+"
    rb'WatchDog "Start of bundle timed out: [^"\r\n]+" timed out'
    rb")[ \t\r]*$")
M4_WATCHDOG_FAILURE = re.compile(
    rb"(?m)^[ \t\r]*(?P<tick>[0-9]{10})[ \t]+"
    rb"(?P<event>\[IPC WD\][ \t]+REBOOT ! ! ![ \t]*|"
    rb"\[M4PW\]J6 WD reset req[^\r\n]*|"
    rb"\[MIWD\][ \t]+Timeout\([^\r\n]*|"
    rb"\[MAWD\] Enter infinity loop[^\r\n]*|"
    rb"[^\r\n]*M4 Application WatchDog Failed[^\r\n]*)\r*$")
RCC_LOG_PREFIX = (
    rb"(?m)^[ \t\r]*(?:(?:#[ \t]+)?|"
    rb"[A-Z][a-z]{2}[ \t]+[0-9]{1,2}[ \t]+"
    rb"[0-9]{2}:[0-9]{2}:[0-9]{2}[ \t]+"
    rb"[0-9]+[ \t]+[0-9]+[ \t]+[0-9]+[ \t]+)")
DSP_WATCHDOG_RESET = re.compile(
    RCC_LOG_PREFIX + rb"\[SLK_CYC\][ \t]+"
    rb"(?P<seconds>[0-9]+\.[0-9]+)"
    rb"[ \t]+\[SL_DSP_Watchdog\]Reset:[ \t]+DSP WD Detection[ \t]*\r*$")
RCC_THREAD_WATCHDOG_SIGNAL = re.compile(
    RCC_LOG_PREFIX + rb"\[SigHand\][ \t]+"
    rb"(?P<seconds>[0-9]+\.[0-9]+)[ \t]+"
    rb"CATCH the SIGNAL = SIGWD\.[ \t]+"
    rb"pid = [0-9]+, tid = [0-9]+[ \t]+(?P<process>[^\r\n]+)\r*$")
# A captured console stream interleaved one input byte before a TWD record.
RCC_THREAD_WATCHDOG_ERROR = re.compile(
    RCC_LOG_PREFIX + rb"[!-~]?\[TWD_MON\][ \t]+"
    rb"(?P<seconds>[0-9]+\.[0-9]+)[ \t]+<Error>"
    rb"PName:(?P<process>[^ \t\r\n]+)[ \t]+"
    rb"TName:(?P<thread>[^ \t\r\n]+)[ \t]+"
    rb"StTid:[0-9]+[ \t]+EnTid:[0-9]+[ \t]*\r*$")
RCC_PROCESS_SHUTDOWN = re.compile(
    RCC_LOG_PREFIX + rb"\[PMR_RBT\][ \t]+(?P<tick>[0-9]+)"
    rb"[ \t]+-[ \t]+Process shutdown is done\.\.\.[ \t]*\r*$")


def verify_native_mmx_watchdogs(console):
    """Reject observed MMX reset requests and bundle watchdog failures."""
    match = MMX_WATCHDOG_FAILURE.search(console)
    if match:
        raise RuntimeError(
            "Native MMX watchdog failure: " +
            match["event"].decode("ascii", errors="backslashreplace"))


def verify_native_m4_watchdogs(uart):
    """Reject recorded native reset requests; absence is not proof of health."""
    match = M4_WATCHDOG_FAILURE.search(uart)
    if match:
        raise RuntimeError(
            "Native M4 watchdog failure at tick " +
            match["tick"].decode("ascii") + ": " +
            match["event"].decode("ascii", errors="backslashreplace").rstrip())


def verify_native_dsp_watchdogs(console):
    """Reject recorded resets; replies or absent reset logs do not prove health."""
    match = DSP_WATCHDOG_RESET.search(console)
    if match:
        raise RuntimeError(
            "Native DSP watchdog reset at " +
            match["seconds"].decode("ascii") + " seconds")


def verify_native_rcc_audio(console):
    """Reject watchdog errors, signals, DSP resets or completed shutdowns."""
    dsp = DSP_WATCHDOG_RESET.search(console)
    thread_signal = RCC_THREAD_WATCHDOG_SIGNAL.search(console)
    thread_error = RCC_THREAD_WATCHDOG_ERROR.search(console)
    shutdown = RCC_PROCESS_SHUTDOWN.search(console)
    first = min((m for m in (dsp, thread_signal, thread_error, shutdown)
                 if m is not None),
                key=lambda m: m.start(), default=None)
    if first is None:
        return
    if first is dsp:
        raise RuntimeError(
            "Native DSP watchdog reset at " +
            first["seconds"].decode("ascii") + " seconds")
    if first is thread_signal:
        raise RuntimeError(
            "Native RCC thread watchdog signal at " +
            first["seconds"].decode("ascii") + " seconds: " +
            first["process"].decode("ascii", errors="backslashreplace").rstrip())
    if first is thread_error:
        raise RuntimeError(
            "Native RCC thread watchdog error at " +
            first["seconds"].decode("ascii") + " seconds: " +
            first["process"].decode("ascii", errors="backslashreplace") + "/" +
            first["thread"].decode("ascii", errors="backslashreplace"))
    raise RuntimeError(
        "Native RCC ProcessManager shutdown at tick " +
        first["tick"].decode("ascii"))


def verify_original_hmi_display(connection):
    if re.search(rb"(?m)^[^\r\n]*" + HMI_BUNDLE_FAILURE + rb"\r*$", connection):
        raise RuntimeError("Original HMI core bundle ATIPHMIPAG2p failed to start")
    if re.search(rb"(?m)^[^\r\n]*\b" + DISPLAY_LOG_ERROR + rb"\r*$", connection):
        raise RuntimeError("Original HMI display log capture failed")
    if re.search(rb"(?m)^[^\r\n]*\b" + DISPLAY_TIMEOUT + rb"\r*$", connection):
        raise RuntimeError("Original HMI display-management wait timed out")
    if re.search(rb"(?m)^[^\r\n]*" + DISPLAY_FAILURE + rb"\r*$", connection):
        raise RuntimeError("Original HMI display-management initialization failed")
    if not re.search(rb"(?m)^[^\r\n]*" + DISPLAY_SUCCESS + rb"\r*$", connection):
        raise RuntimeError(
            "Original HMI display-management success log line is missing")


def display_wait_command(log="/tmp/hmi.log", attempts=180, *, slog=False):
    """Poll QNX slog or a file; also capture HMI stdout and verify the result."""
    if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts <= 0:
        raise ValueError("Display wait attempts must be a positive integer")
    if not isinstance(log, str) or not log or "\0" in log:
        raise ValueError("Display log must be a nonempty shell path without NUL")
    if not isinstance(slog, bool):
        raise ValueError("Select QNX slog with a boolean")
    path = shlex.quote(log)
    # Split the success literal so a console echo cannot satisfy the wait.
    pattern = (
        r"(^|[[:space:]])(DEBUG|ERROR)[[:space:]]+<Fw\.Display>[[:space:]]+"
        r"waitForDSIDisplayManagement: (suc''ceeded!|fai''led!)[[:cntrl:]]?$")
    startup_pattern = (
        r"(^|[[:space:]])ERROR[[:space:]]+<Fw\.Startup>[[:space:]]+"
        r"Start of Bundle ATIPHMIPAG2p fai''led![[:cntrl:]]?$")
    capture = ""
    search = f"grep -Eq '{pattern}' -- {path}"
    startup_search = f"grep -Eq '{startup_pattern}' -- {path}"
    emit = ""
    if slog:
        capture = (
            "if ! display_log=$(sloginfo); then "
            "echo NATIVE_HMI_DISPLAY_LOG_ERROR >&2; break; fi; ")
        search = f'printf "%s\\n" "$display_log" | grep -Eq \'{pattern}\''
        startup_search += (
            f' || printf "%s\\n" "$display_log" | grep -Eq \'{startup_pattern}\'')
        emit = 'printf "%s\\n" "$display_log"; '
    return (
        f"attempt=0; while :; do {capture}"
        f"if {startup_search}; then break; fi; "
        f"if {search}; then break; fi; "
        f'if [ "$attempt" -ge {attempts} ]; then '
        "echo NATIVE_HMI_DISPLAY_WAIT_TIMEOUT >&2; break; fi; "
        "sleep 1; attempt=$((attempt + 1)); done; "
        f"{emit}cat -- {path}; netstat -an; pidin -p j9; pidin ar; "
        "echo PRIORITY_HMI_OBSERVER_END")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="Captured guest console output")
    parser.add_argument("--m4-uart", type=Path,
                        help="Also reject native watchdog failures in UART7")
    parser.add_argument("--mmx-watchdog-log", type=Path,
                        help="Also reject observed native MMX watchdog failures")
    parser.add_argument("--rcc-audio-log", type=Path,
                        help="Also reject native DSP resets and application "
                             "shutdowns in RCC output")
    args = parser.parse_args()
    try:
        if args.mmx_watchdog_log is not None:
            verify_native_mmx_watchdogs(args.mmx_watchdog_log.read_bytes())
        if args.m4_uart is not None:
            verify_native_m4_watchdogs(args.m4_uart.read_bytes())
        if args.rcc_audio_log is not None:
            verify_native_rcc_audio(args.rcc_audio_log.read_bytes())
        verify_original_hmi_display(args.capture.read_bytes())
    except (OSError, RuntimeError) as error:
        parser.exit(1, f"MH2P display readiness failed: {error}\n")
    print("Original HMI display initialization observed; sustained health unverified")


if __name__ == "__main__":
    main()
