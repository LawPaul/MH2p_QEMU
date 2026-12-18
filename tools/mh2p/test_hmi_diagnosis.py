# SPDX-License-Identifier: GPL-2.0-or-later
from contextlib import redirect_stdout
from io import StringIO
import json
import socket
import subprocess
import re
import shlex
import tempfile
import unittest
from unittest.mock import patch

from hmi_diagnosis import (
    DiagnosisError, HmiDiagnosis, UNIT_GETTERS, is_read_only_command,
    listener_wait_command, persistent_diagnosis_command, main)


class HmiDiagnosisTests(unittest.TestCase):
    def test_persistent_reply_keeps_marker_and_value_in_one_printf(self):
        shell = shlex.split(persistent_diagnosis_command("getbundles"))[2]
        # Console process notices during cat must precede the complete frame.
        start = shell.index("reply=$(cat ")
        end = shell.index("; exit $?;", start)
        emit = shell[start:end]
        setup = (
            "cat() { printf '[pfsn] New PID=123\\n' >&2; "
            "printf 'response_getbundlesAppSettings,164,\\n'; }; ")
        result = subprocess.run(
            ["sh", "-c", setup + emit], text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=5)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout,
                         "[pfsn] New PID=123\n\n"
                         "DEVELOPMENT_DIAG_REPLY:response_getbundlesAppSettings,164,\n")
        failed = subprocess.run(
            ["sh", "-c", "cat() { echo READ_FAILED >&2; return 1; }; " + emit],
            text=True, capture_output=True, timeout=5)
        self.assertEqual(failed.returncode, 1)
        self.assertNotIn("DEVELOPMENT_DIAG_REPLY", failed.stdout)
        self.assertIn("READ_FAILED", failed.stderr)

    def test_persistent_request_quotes_one_line_and_preserves_bounds(self):
        value = "getvalue,0,a'quoted;value"
        shell = shlex.split(persistent_diagnosis_command(value))[2]
        self.assertIn(shlex.quote(value), shell)
        self.assertIn('kill -0 "$DIAGNOSIS_PID"', shell)
        self.assertIn("waitfor /tmp/mh2p-diagnosis-response.ready 10", shell)
        parsed = subprocess.run(["sh", "-n"], input=shell,
                                text=True, capture_output=True)
        self.assertEqual(parsed.returncode, 0, parsed.stderr)
        for invalid in ("", "getapps\n", "getapps\r", None):
            with self.subTest(invalid=invalid), self.assertRaises(DiagnosisError):
                persistent_diagnosis_command(invalid)

    def test_listener_wait_is_bounded_and_matches_local_tcp_listener_only(self):
        command = listener_wait_command()
        self.assertIn('"$n" -lt 120', command)
        self.assertIn("sleep 1 || exit 1", command)
        self.assertIn("netstat -an", command)
        self.assertLess(len(command), 500)
        parsed = subprocess.run(["sh", "-n"], input=command, text=True, capture_output=True)
        self.assertEqual(parsed.returncode, 0, parsed.stderr)
        pattern = re.search(r"grep -E '([^']+)'", command)[1]
        for line, expected in (
                ("tcp 0 0 127.0.0.1.1501 *.* LISTEN", True),
                ("tcp4 0 0 *.1501 *.* LISTEN", True),
                ("tcp6 0 0 ::1:1501 *:* LISTEN", True),
                ("tcp 0 0 *.15010 *.* LISTEN", False),
                ("tcp 0 0 *.1 127.0.0.1.1501 LISTEN", False),
                ("tcp 0 0 *.1501 *.* ESTABLISHED", False),
                ("udp 0 0 *.1501 *.* LISTEN", False),
                ("class load: TcpDiagnosisServer", False)):
            result = subprocess.run(["grep", "-E", pattern], input=line + "\n",
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode == 0, expected, line)

    def test_listener_wait_reports_success_failures_and_timeout(self):
        cases = (
            ("netstat() { echo 'tcp 0 0 *.1501 *.* LISTEN'; }; ",
             0, "ORIGINAL_DIAG_LISTENER_READY", None),
            ("netstat() { echo 'tcp 0 0 *.1501 *.* ESTABLISHED'; }; "
             "sleep() { :; }; ",
             1, "ORIGINAL_DIAG_LISTENER_TIMEOUT", "ORIGINAL_DIAG_LISTENER_READY"),
            ("netstat() { echo NETSTAT_FAILED; return 2; }; ",
             1, "NETSTAT_FAILED", "ORIGINAL_DIAG_LISTENER_READY"),
            ("netstat() { echo 'tcp 0 0 *.1501 *.* ESTABLISHED'; }; "
             "sleep() { echo SLEEP_FAILED; return 1; }; ",
             1, "SLEEP_FAILED", "ORIGINAL_DIAG_LISTENER_READY"),
            ("netstat() { if [ \"$n\" -ge 2 ]; then "
             "echo 'tcp 0 0 *.1501 *.* LISTEN'; fi; }; sleep() { :; }; ",
             0, "ORIGINAL_DIAG_LISTENER_READY", None),
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = temporary + "/listeners"
            command = listener_wait_command().replace("/tmp/diagnosis-listeners", path)
            for setup, code, present, absent in cases:
                with self.subTest(present=present, setup=setup):
                    result = subprocess.run(
                        ["sh", "-c", setup + command],
                        text=True, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, code, result.stderr)
                    self.assertIn(present, result.stdout)
                    if absent:
                        self.assertNotIn(absent, result.stdout)

    def test_read_only_surface_includes_bundle_inventory_but_not_commands(self):
        for command in ("getapps", "getbundles", "getcommands,101", "getkeys,32",
                        "getmodelvalue,0,367", "getmodelvalue,3,100000",
                        "getvalue,103,SM-0_statistics",
                        "getbundleinfo,123", "getvalue,102,getCurrentScreenData"):
            self.assertTrue(is_read_only_command(command), command)
        for command in ("getbundles\n", "getapps;anything", "getbundleinfo,1000",
                        "getmodel,0,367", "getmodelvalue,-1,367",
                        "getmodelvalue,0,367\n", "getmodelvalue,0,367,1",
                        "getmodelvalue,0,100000000",
                        "getvalue,32,Configuration\n", "", None,
                        "processcommand,101,cmdStartApp,TerminalMode",
                        "processcommand,101,cmdChangeToApp,32"):
            self.assertFalse(is_read_only_command(command), command)

    def setUp(self):
        self.client, self.server = socket.socketpair()
        self.client.settimeout(0.1)
        self.addCleanup(self.server.close)
        self.addCleanup(self.client.close)
        self.connector = patch("hmi_diagnosis.socket.create_connection",
                               return_value=self.client)
        self.connector.start()
        self.addCleanup(self.connector.stop)

    def connect(self):
        self.server.sendall(b"response_diag\n")
        diagnosis = HmiDiagnosis("example", timeout=0.1)
        self.addCleanup(diagnosis.close)
        self.assertEqual(self.server.recv(4096), b"diag\n")
        return diagnosis

    def test_handshake_and_screen(self):
        diagnosis = self.connect()
        self.server.sendall(b"response_getvaluecurrent-screen-data\n")
        self.assertEqual(diagnosis.screen(),
                         "response_getvaluecurrent-screen-data")
        self.assertEqual(self.server.recv(4096),
                         b"getvalue,102,getCurrentScreenData\n")

    def test_touch_methods_and_exact_success(self):
        diagnosis = self.connect()
        for action, method in (
                ("tap", "cmdTouchScreenTyped"),
                ("press", "cmdGestureScreenPressed"),
                ("release", "cmdGestureScreenReleased"),
                ("move", "cmdGestureScreenMoved")):
            with self.subTest(action=action):
                self.server.sendall(
                    b"response_processcommand   Call executed successfully.\r\n")
                diagnosis.touch(action, 1919, 719)
                self.assertEqual(
                    self.server.recv(4096),
                    f"processcommand,102,{method},1919,719\n".encode())

    def test_model_uses_original_wire_name_and_preserves_choice_status(self):
        diagnosis = self.connect()
        reply = ("response_getmodelvalue===== HMITerminal.MAIN ====="
                 "<newline>ModelID: 509<newline>status: 0<newline>value: 0<newline>")
        self.server.sendall((reply + "\n").encode())
        self.assertEqual(diagnosis.model(0, 509), reply)
        self.assertEqual(self.server.recv(4096), b"getmodelvalue,0,509\n")

    def test_model_rejects_invalid_ids_before_sending(self):
        diagnosis = self.connect()
        for app_id, model_id in ((True, 367), (0, -1), ("0", 367),
                                 (0, 100000000), (0, "367\n")):
            with self.subTest(app_id=app_id, model_id=model_id):
                with self.assertRaises(ValueError):
                    diagnosis.model(app_id, model_id)

    def test_model_failure_is_not_a_ready_choice(self):
        diagnosis = self.connect()
        self.server.sendall(b"response_error\n")
        with self.assertRaises(DiagnosisError):
            diagnosis.model(0, 509)

    def test_units_reads_all_original_settings_and_preserves_view_options(self):
        diagnosis = self.connect()
        expected = {
            name: f"response_getvalue{index} Disabled"
            for index, name in enumerate(UNIT_GETTERS)
        }
        self.server.sendall(
            ("\r\n".join(expected.values()) + "\r\n").encode())
        self.assertEqual(diagnosis.units(), expected)
        sent = self.server.recv(4096).decode().splitlines()
        self.assertEqual(sent, [
            f"getvalue,10003,{method}" for method in UNIT_GETTERS.values()
        ])
        self.assertFalse(any("processcommand" in command for command in sent))

    def test_units_does_not_replace_missing_original_data_with_defaults(self):
        diagnosis = self.connect()
        self.server.sendall(
            b"response_getvalueException occured in getDistance() : "
            b"java.lang.reflect.InvocationTargetException\n")
        with self.assertRaises(DiagnosisError):
            diagnosis.units()
        self.assertEqual(self.server.recv(4096), b"getvalue,10003,getDistance\n")

    def test_units_preserves_specific_original_disabling_reason(self):
        diagnosis = self.connect()
        reasons = [
            "DisabledClamp15", "DisabledSpeed", "DisabledDefect",
            "DisabledStandstill", "Visible", "Invisible", "Disabled",
            "Disabled", "Disabled",
        ]
        replies = [f"response_getvalue{index} {reason}"
                   for index, reason in enumerate(reasons)]
        self.server.sendall(("\n".join(replies) + "\n").encode())
        self.assertEqual(list(diagnosis.units().values()), replies)

    def test_units_cli_emits_original_replies_without_claiming_native_touch(self):
        expected = {name: f"response_getvalue{name} Disabled"
                    for name in UNIT_GETTERS}
        self.server.sendall(
            ("response_diag\n" + "\n".join(expected.values()) + "\n").encode())
        output = StringIO()
        with (patch("sys.argv", ["hmi_diagnosis.py", "--host", "example", "units"]),
              redirect_stdout(output)):
            main()
        result = json.loads(output.getvalue())
        self.assertEqual(result["action"], "units")
        self.assertEqual(result["reply"], expected)
        self.assertFalse(result["native_touch_verified"])
        commands = self.server.recv(4096).decode().splitlines()
        self.assertEqual(commands, ["diag", *[
            f"getvalue,10003,{method}" for method in UNIT_GETTERS.values()
        ]])

    def test_rejects_invalid_input_before_sending(self):
        diagnosis = self.connect()
        for action, x, y in (("tap", -1, 0), ("tap", 1920, 0),
                             ("tap", 0, 720), ("tap", True, 0),
                             ("tap", 0.5, 0), ("other", 0, 0)):
            with self.subTest(action=action, x=x, y=y):
                with self.assertRaises(ValueError):
                    diagnosis.touch(action, x, y)
        self.server.settimeout(0.01)
        with self.assertRaises(TimeoutError):
            self.server.recv(1)

    def test_rejects_unknown_handshake_and_closes_connection(self):
        self.server.sendall(b"unknown\n")
        with self.assertRaises(DiagnosisError):
            HmiDiagnosis("example")
        self.assertEqual(self.client.fileno(), -1)

    def test_rejects_failed_touch(self):
        diagnosis = self.connect()
        self.server.sendall(b"response_processcommand   No such method\n")
        with self.assertRaises(DiagnosisError):
            diagnosis.touch("tap", 0, 0)

    def test_rejects_original_reflection_exception(self):
        diagnosis = self.connect()
        self.server.sendall(
            b"response_getvalueException occured in getCurrentScreenData() : "
            b"java.lang.reflect.InvocationTargetException\n")
        with self.assertRaises(DiagnosisError):
            diagnosis.screen()

    def test_rejects_raw_original_java_getter_failure(self):
        diagnosis = self.connect()
        self.server.sendall(b"response_getvaluejava.lang.NullPointerException\n")
        with self.assertRaisesRegex(DiagnosisError, "Original diagnosis method failed"):
            diagnosis.units()
        self.assertEqual(self.server.recv(4096), b"getvalue,10003,getDistance\n")

    def test_multiple_replies_stay_framed(self):
        diagnosis = self.connect()
        self.server.sendall(b"response_getcommandscmdTouchScreenTyped\n"
                            b"response_getvaluescreen\n")
        self.assertIn("cmdTouchScreenTyped", diagnosis.commands())
        self.assertEqual(diagnosis.screen(), "response_getvaluescreen")

    def test_truncated_oversized_and_timeout(self):
        for payload in (b"response_getvalue", b"x" * 65537, None):
            with self.subTest(payload_length=(
                    len(payload) if payload is not None else None)):
                client, server = socket.socketpair()
                client.settimeout(0.01)
                diagnosis = HmiDiagnosis.__new__(HmiDiagnosis)
                diagnosis.socket = client
                diagnosis.reader = client.makefile("rb")
                try:
                    if payload is not None:
                        server.sendall(payload)
                        server.shutdown(socket.SHUT_WR)
                    with self.assertRaises((DiagnosisError, TimeoutError)):
                        diagnosis.screen()
                finally:
                    diagnosis.close()
                    server.close()


if __name__ == "__main__":
    unittest.main()
