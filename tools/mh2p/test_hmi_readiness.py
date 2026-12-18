# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
from contextlib import redirect_stderr, redirect_stdout
import io
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from hmi_readiness import (display_wait_command, main,
                           verify_native_dsp_watchdogs,
                           verify_native_m4_watchdogs,
                           verify_native_mmx_watchdogs,
                           verify_native_rcc_audio,
                           verify_original_hmi_display)


VALID = (
    b"Jan 01 00:04:28    5 10203     1 [268210] 00:04:28.210 "
    b"DEBUG <Fw.Display>         waitForDSIDisplayManagement: succeeded!\r\n")
TIMEOUT = b"NATIVE_HMI_DISPLAY_WAIT_TIMEOUT\r\n"
SLOG_PREFIX = b"Jan 01 00:00:03    4    42     0 "


class MmxWatchdogTests(unittest.TestCase):
    RESET = b"[OOC:WTD:ERR] Request System Reset: service manager alive timeout"
    BUNDLE = (b"Jan 01 00:06:33    5 10203     1 [393220] 00:06:33.220 "
              b'ERROR <Fw.Error> WatchDog "Start of bundle timed out: '
              b'InitSystem" timed out')

    def test_native_records_are_rejected(self):
        for event in (self.RESET, self.BUNDLE):
            for newline in (b"\n", b"\r\n", b"\r\r\n"):
                with self.subTest(event=event, newline=newline), \
                        self.assertRaisesRegex(RuntimeError, "Native MMX watchdog"):
                    verify_native_mmx_watchdogs(event + newline)

    def test_warning_and_shell_echo_are_not_failures(self):
        verify_native_mmx_watchdogs(
            b"# echo '" + self.RESET + b"'\r\n" +
            self.BUNDLE.replace(b"ERROR", b"DEBUG") + b"\r\n" +
            b"[OOC:WTD:INF] service manager alive\r\n")

    def test_cli_mmx_failure_overrides_display_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            display = root / "display.log"
            mmx = root / "mmx.log"
            display.write_bytes(VALID)
            mmx.write_bytes(self.RESET + b"\n")
            with patch.object(sys, "argv", [
                    "hmi_readiness", str(display), "--mmx-watchdog-log", str(mmx)
                    ]), redirect_stderr(io.StringIO()) as stderr, \
                    self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 1)
            self.assertIn("Native MMX watchdog failure", stderr.getvalue())


class DspWatchdogTests(unittest.TestCase):
    RESET = b"[SLK_CYC] 74.174  [SL_DSP_Watchdog]Reset: DSP WD Detection"

    def test_native_reset_and_console_newlines(self):
        for prefix in (b"", b"\r", b"# ", b"\r# "):
            for newline in (b"\n", b"\r\n", b"\r\r\n"):
                with self.subTest(prefix=prefix, newline=newline), \
                        self.assertRaisesRegex(
                            RuntimeError, "DSP watchdog reset at 74.174 seconds"):
                    verify_native_dsp_watchdogs(prefix + self.RESET + newline)

    def test_warning_echo_and_missing_evidence_are_not_resets(self):
        verify_native_dsp_watchdogs(
            b"[SLK_CYC] 64.074  [SL_DSP_Watchdog]Warning: "
            b"DSP WD Detection soon\r\n"
            b"# echo '" + self.RESET + b"'\r\n"
            b"cmd = RCC2_PINGME_REQ\r\n")
        verify_native_dsp_watchdogs(b"")

    def test_first_reset_is_reported_despite_subsequent_replies(self):
        with self.assertRaisesRegex(RuntimeError, "74.174 seconds"):
            verify_native_dsp_watchdogs(
                self.RESET + b"\ncmd = RCC2_PINGME_REQ\n" +
                self.RESET.replace(b"74.174", b"134.711") + b"\n")

    def test_cli_audio_failure_overrides_display_success(self):
        for record, message in (
                (self.RESET, "Native DSP watchdog reset"),
                (b"[SigHand] 144.116  CATCH the SIGNAL = SIGWD. "
                 b"pid = 221206, tid = 2 DIRANA3_APP",
                 "Native RCC thread watchdog signal"),
                (b"[PMR_RBT] 314234 - Process shutdown is done...",
                 "Native RCC ProcessManager shutdown")):
            with self.subTest(message=message), \
                    tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                display = root / "display.log"
                audio = root / "audio.log"
                display.write_bytes(VALID)
                audio.write_bytes(record + b"\r\n")
                with patch.object(sys, "argv", [
                        "hmi_readiness", str(display),
                        "--rcc-audio-log", str(audio)]), \
                        redirect_stderr(io.StringIO()) as stderr, \
                        self.assertRaises(SystemExit) as error:
                    main()
                self.assertEqual(error.exception.code, 1)
                self.assertIn(message, stderr.getvalue())


class AudioLifecycleTests(unittest.TestCase):
    SIGWD = (b"[SigHand] 144.116  CATCH the SIGNAL = SIGWD. "
             b"pid = 221206, tid = 2 DIRANA3_APP")
    THREAD_ERROR = (b"[TWD_MON] 161.043  <Error>PName:SYS_LINK "
                    b"TName:SLK_CYC StTid:7 EnTid:0")

    def test_slog_header_does_not_hide_watchdog_failures(self):
        for record, message in (
                (DspWatchdogTests.RESET, "DSP watchdog reset at 74.174"),
                (self.SIGWD, "thread watchdog signal at 144.116"),
                (self.THREAD_ERROR, "thread watchdog error at 161.043"),
                (b"[PMR_RBT] 314234 - Process shutdown is done...",
                 "ProcessManager shutdown at tick 314234")):
            with self.subTest(record=record), \
                    self.assertRaisesRegex(RuntimeError, message):
                verify_native_rcc_audio(SLOG_PREFIX + record + b"\r\n")
        with self.assertRaisesRegex(RuntimeError, "DSP watchdog reset at 74.174"):
            verify_native_dsp_watchdogs(SLOG_PREFIX + DspWatchdogTests.RESET + b"\n")

    def test_slog_echoes_and_warnings_are_not_failures(self):
        verify_native_rcc_audio(
            SLOG_PREFIX + b"echo '" + self.SIGWD + b"'\r\n" +
            SLOG_PREFIX + self.THREAD_ERROR.replace(b"<Error>", b"<Warning>") +
            b"\r\n")

    def test_native_thread_watchdog_signal_is_rejected(self):
        for prefix in (b"", b"\r", b"# ", b"\r# "):
            for newline in (b"\n", b"\r\n", b"\r\r\n"):
                with self.subTest(prefix=prefix, newline=newline), \
                        self.assertRaisesRegex(
                            RuntimeError, "thread watchdog signal at 144.116"):
                    verify_native_rcc_audio(prefix + self.SIGWD + newline)

    def test_native_thread_watchdog_error_is_rejected(self):
        for prefix in (b"", b"\r", b"# ", b"\r# ", b"k"):
            for newline in (b"\n", b"\r\n", b"\r\r\n"):
                with self.subTest(prefix=prefix, newline=newline), \
                        self.assertRaisesRegex(
                            RuntimeError,
                            "thread watchdog error at 161.043 seconds: "
                            "SYS_LINK/SLK_CYC"):
                    verify_native_rcc_audio(prefix + self.THREAD_ERROR + newline)

    def test_interleaved_historical_first_thread_error(self):
        with self.assertRaisesRegex(
                RuntimeError,
                "thread watchdog error at 144.110 seconds: DIRANA3_APP/SND_MON"):
            verify_native_rcc_audio(
                b"k[TWD_MON] 144.110  <Error>PName:DIRANA3_APP "
                b"TName:SND_MON StTid:3 EnTid:3\r\n"
                + self.THREAD_ERROR + b"\r\n")

    def test_first_audio_lifecycle_failure_is_reported(self):
        reset = DspWatchdogTests.RESET
        for records, message in (
                (self.SIGWD + b"\n" + reset, "thread watchdog signal at 144.116"),
                (reset + b"\n" + self.SIGWD, "DSP watchdog reset at 74.174")):
            with self.subTest(message=message), \
                    self.assertRaisesRegex(RuntimeError, message):
                verify_native_rcc_audio(records + b"\n")

    def test_completed_shutdown_rejected_despite_subsequent_startup(self):
        for prefix in (b"", b"# "):
            for newline in (b"\n", b"\r\n", b"\r\r\n"):
                with self.subTest(prefix=prefix, newline=newline), \
                        self.assertRaisesRegex(
                            RuntimeError,
                            "ProcessManager shutdown at tick 314234"):
                    verify_native_rcc_audio(
                        prefix +
                        b"[PMR_RBT] 314234 - Process shutdown is done..." +
                        newline + b"[CAR_MAS] 320.646  Startup event sent to "
                        b"ProcessManager\n")

    def test_startup_process_list_and_command_echo_do_not_fail(self):
        verify_native_rcc_audio(
            b"4100 ./usr/bin/ProcessManager\r\n"
            b"[CAR_MAS] 10.646  Startup event sent to ProcessManager\r\n"
            b"# echo '[PMR_RBT] 314234 - Process shutdown is done...'\r\n"
            b"# echo '" + self.SIGWD + b"'\r\n"
            b"# echo '" + self.THREAD_ERROR + b"'\r\n"
            b"[TWD_MON] 161.043  <Warning>PName:SYS_LINK "
            b"TName:SLK_CYC StTid:7 EnTid:0\r\n")


class M4WatchdogTests(unittest.TestCase):
    def test_native_fatal_records_and_console_newlines(self):
        events = (
            b"[IPC WD] REBOOT ! ! ! ",
            b"[M4PW]J6 WD reset req,ID:7 1-4:0 0 238 82 5-8:0 0 0 0",
            b"[M4PW]J6 WD reset req Id:0x12.Audio Control",
            b"[MAWD] Enter infinity loop",
            b"[MAWD] M4 Application WatchDog Failed",
            b"[MIWD] Timeout(784271:0009041e:0009ac83)",
        )
        for event in events:
            for newline in (b"\n", b"\r\n", b"\r\r\n"):
                with self.subTest(event=event, newline=newline), \
                        self.assertRaisesRegex(RuntimeError, "tick 0000061010"):
                    verify_native_m4_watchdogs(
                        b"\r0000061010  " + event + newline)

    def test_normal_watchdog_setup_and_echoes_are_not_failures(self):
        verify_native_m4_watchdogs(
            b"\r0000000014  [MAWD] START_APP_WATCHDOG: 00 80595ae8\n"
            b"\r0000021978  [UARTP_C]UartP receive watchdog status, 1.\n"
            b"\r0000021978  [UARTP_C]Rcv watchdog status from M4 Power. "
            b"WatchdogStatus: 01\n"
            b"\r0000006963  [MIWD] 1st(709433:0009f3ae:0009f3ab)\n"
            b"\r0000006983  [MIWD] 2nd(747833:0009041e:0009ac83)\n"
            b"\r0000007026  [MIWD] Hwi ISR Table\n"
            b"# grep '[IPC WD] REBOOT ! ! !' /tmp/log\n")
        verify_native_m4_watchdogs(b"")

    def test_first_native_failure_is_reported(self):
        with self.assertRaisesRegex(RuntimeError, r"tick 0000061010: \[IPC WD\]"):
            verify_native_m4_watchdogs(
                b"\r0000061010  [IPC WD] REBOOT ! ! ! \n"
                b"\r0000061063  [M4PW]J6 WD reset req,ID:14\n")

    def test_cli_m4_failure_overrides_display_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            display = root / "display.log"
            uart = root / "uart.log"
            display.write_bytes(VALID)
            uart.write_bytes(b"\r0000061010  [IPC WD] REBOOT ! ! ! \n")
            with patch.object(sys, "argv", [
                    "hmi_readiness", str(display), "--m4-uart", str(uart)]), \
                    redirect_stderr(io.StringIO()) as stderr, \
                    self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 1)
            self.assertIn("Native M4 watchdog failure", stderr.getvalue())


class DisplayReadinessTests(unittest.TestCase):
    def test_original_line_with_console_newline_translation(self):
        for line in (VALID, VALID.replace(b"\r\n", b"\n"),
                     VALID.replace(b"\r\n", b"\r\r\n")):
            with self.subTest(line=line):
                verify_original_hmi_display(line)

    def test_missing_or_malformed_original_line_is_rejected(self):
        for capture in (
            b"", b"waitForDSIDisplayManagement: succeeded!\r\n",
            b"mh2p# grep 'waitForDSIDisplayManagement: succeeded!' /tmp/hmi.log\r\n",
            VALID.replace(b"succeeded!", b"succeeded?"),
            VALID.rstrip() + b" unexpected suffix\n",
            VALID.replace(b"DEBUG ", b"DEBUG\n"),
            VALID.replace(b">         ", b">\r\n"),
            VALID.replace(b">         ", b">\n"),
        ):
            with self.subTest(capture=capture), self.assertRaises(RuntimeError):
                verify_original_hmi_display(capture)

    def test_timeout_takes_precedence_over_success(self):
        for capture in (TIMEOUT + VALID, VALID + TIMEOUT,
                        VALID + b"console-prefix " + TIMEOUT,
                        VALID + TIMEOUT.replace(b"\r\n", b"\r\r\n")):
            with self.subTest(capture=capture), \
                    self.assertRaisesRegex(RuntimeError, "timed out"):
                verify_original_hmi_display(capture)

    def test_log_capture_failure_takes_precedence_over_success(self):
        error = b"NATIVE_HMI_DISPLAY_LOG_ERROR\r\n"
        for capture in (error + VALID, VALID + error,
                        VALID + b"console-prefix " + error):
            with self.subTest(capture=capture), \
                    self.assertRaisesRegex(RuntimeError, "log capture failed"):
                verify_original_hmi_display(capture)

    def test_original_failure_takes_precedence_and_stops_native_poll(self):
        failed = VALID.replace(b"DEBUG", b"ERROR").replace(b"succeeded!", b"failed!")
        for capture in (failed, VALID + failed, failed + VALID):
            with self.subTest(capture=capture), \
                    self.assertRaisesRegex(RuntimeError, "initialization failed"):
                verify_original_hmi_display(capture)
        captured, ticks = self.observe(failed, slog=True)
        self.assertEqual(ticks, 0)
        self.assertNotIn(TIMEOUT.strip(), captured)
        with self.assertRaisesRegex(RuntimeError, "initialization failed"):
            verify_original_hmi_display(captured)

    def test_core_bundle_failure_stops_poll_without_waiting_for_timeout(self):
        failed = (b"00:01:48.010 ERROR <Fw.Startup> "
                  b"Start of Bundle ATIPHMIPAG2p failed!\r\n")
        for slog in (False, True):
            with self.subTest(slog=slog):
                captured, ticks = self.observe(failed, slog=slog)
                self.assertEqual(ticks, 0)
                self.assertNotIn(TIMEOUT.strip(), captured)
                for evidence in (captured, VALID + captured, captured + VALID):
                    with self.assertRaisesRegex(
                            RuntimeError, "ATIPHMIPAG2p failed to start"):
                        verify_original_hmi_display(evidence)
        captured, ticks = self.observe(VALID, slog=True, stdout=failed)
        self.assertEqual(ticks, 0)
        with self.assertRaisesRegex(RuntimeError, "ATIPHMIPAG2p failed to start"):
            verify_original_hmi_display(captured)

    def test_other_bundle_failure_does_not_replace_display_wait(self):
        failed = (b"00:01:48.010 ERROR <Fw.Startup> "
                  b"Start of Bundle OptionalAddon failed!\r\n")
        captured, ticks = self.observe(failed)
        self.assertEqual(ticks, 3)
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            verify_original_hmi_display(captured)

    def test_echoed_command_contains_no_success_literal(self):
        for slog in (False, True):
            command = display_wait_command(slog=slog)
            self.assertNotIn("waitForDSIDisplayManagement: succeeded!", command)
            self.assertNotIn("Start of Bundle ATIPHMIPAG2p failed!", command)
            self.assertNotIn("\r", command)
            self.assertNotIn("\n", command)
            with self.assertRaises(RuntimeError):
                verify_original_hmi_display(command.encode() + b"\r\n")

    def test_invalid_wait_inputs(self):
        for attempts in (0, -1, True, 1.5, "180"):
            with self.subTest(attempts=attempts), self.assertRaises(ValueError):
                display_wait_command(attempts=attempts)
        for path in ("", "bad\0path", None):
            with self.subTest(path=path), self.assertRaises(ValueError):
                display_wait_command(log=path)
        for slog in (None, 1, "true"):
            with self.subTest(slog=slog), self.assertRaises(ValueError):
                display_wait_command(slog=slog)

    def observe(self, initial, delayed=False, *, slog=False, slog_status=0,
                stdout=None):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "hmi 'quoted' log"
            path.write_bytes(initial)
            source = path
            if slog:
                source = Path(temporary) / "native slog"
                source.write_bytes(initial)
                path.write_bytes(stdout if stdout is not None else
                                 b"JVM stdout without display initialization\n")
            ticks = Path(temporary) / "ticks"
            stubs = "netstat() { :; }; pidin() { :; }; ticks=0; "
            if slog:
                stubs += (
                    "sloginfo() { cat -- " + shlex.quote(str(source)) +
                    f"; return {slog_status}; }}; ")
            stubs += "sleep() { ticks=$((ticks+1)); "
            if delayed:
                stubs += (
                    'if [ "$ticks" = 3 ]; then printf "%s\\n" ' +
                    shlex.quote(VALID.decode().rstrip()) + " > " +
                    shlex.quote(str(source)) + "; fi; ")
            stubs += "}; "
            command = (
                stubs + display_wait_command(str(path), 3, slog=slog) +
                '; printf "%s" "$ticks" > ' + shlex.quote(str(ticks)))
            result = subprocess.run(
                ["/bin/sh", "-c", command], capture_output=True,
                check=True, timeout=10)
            self.assertIn(b"PRIORITY_HMI_OBSERVER_END", result.stdout)
            return result.stdout + result.stderr, int(ticks.read_text())

    def test_wait_accepts_actual_original_line_immediately(self):
        captured, ticks = self.observe(VALID)
        self.assertEqual(ticks, 0)
        verify_original_hmi_display(captured)

    def test_wait_accepts_success_at_final_attempt(self):
        captured, ticks = self.observe(b"", delayed=True)
        self.assertEqual(ticks, 3)
        verify_original_hmi_display(captured)

    def test_wait_rejects_bare_success_and_stops_at_exact_bound(self):
        captured, ticks = self.observe(
            b"waitForDSIDisplayManagement: succeeded!\n")
        self.assertEqual(ticks, 3)
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            verify_original_hmi_display(captured)

    def test_native_slog_success_is_not_required_in_jvm_stdout(self):
        captured, ticks = self.observe(VALID, slog=True)
        self.assertEqual(ticks, 0)
        self.assertIn(b"JVM stdout without display initialization", captured)
        verify_original_hmi_display(captured)

    def test_native_slog_final_attempt_and_timeout(self):
        captured, ticks = self.observe(b"", delayed=True, slog=True)
        self.assertEqual(ticks, 3)
        verify_original_hmi_display(captured)
        captured, ticks = self.observe(b"", slog=True)
        self.assertEqual(ticks, 3)
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            verify_original_hmi_display(captured)

    def test_failed_native_slog_cannot_supply_success(self):
        captured, ticks = self.observe(VALID, slog=True, slog_status=7)
        self.assertEqual(ticks, 0)
        with self.assertRaisesRegex(RuntimeError, "log capture failed"):
            verify_original_hmi_display(captured)

    def test_cli_reports_display_only_and_fails_for_invalid_capture(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "capture.log"
            for content, accepted in ((VALID, True), (VALID + TIMEOUT, False),
                                      (b"", False)):
                path.write_bytes(content)
                out, err = io.StringIO(), io.StringIO()
                with self.subTest(content=content), \
                        patch.object(sys, "argv", ["hmi_readiness.py", str(path)]), \
                        redirect_stdout(out), redirect_stderr(err):
                    if accepted:
                        main()
                        self.assertIn("sustained health unverified", out.getvalue())
                        self.assertEqual(err.getvalue(), "")
                    else:
                        with self.assertRaises(SystemExit) as failure:
                            main()
                        self.assertEqual(failure.exception.code, 1)
                        self.assertIn("readiness failed", err.getvalue())
                        self.assertEqual(out.getvalue(), "")

    def test_cli_missing_capture_fails_explicitly(self):
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(sys, "argv", [
                    "hmi_readiness.py", str(Path(temporary) / "missing")]), \
                redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as failure:
                main()
            self.assertEqual(failure.exception.code, 1)
            self.assertIn("readiness failed", error.getvalue())


if __name__ == "__main__":
    unittest.main()
