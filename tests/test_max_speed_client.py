import json
from unittest.mock import Mock, PropertyMock, patch
import subprocess
import unittest

from awcc_linux import max_speed_client as module


class MaxSpeedClientTests(unittest.TestCase):
    def test_helper_integrity_blocks_request_on_any_kernel(self):
        client = module.MaxSpeedClient()
        callback = Mock()
        with patch.object(module.os, "uname", return_value=Mock(release="7.0.0-42-generic")), \
                patch.object(module, "protected", return_value=False), \
                patch.object(module.subprocess, "Popen") as spawn:
            self.assertIsNotNone(client.unavailable_reason)
            self.assertFalse(client.request(callback))
            spawn.assert_not_called()

    def test_reviewed_kernel_still_checks_installed_helper(self):
        client = module.MaxSpeedClient()
        for release in ("7.0.0-38-generic", "7.0.0-44-generic"):
            with self.subTest(release=release), \
                    patch.object(module.os, "uname", return_value=Mock(release=release)), \
                    patch.object(module, "protected", return_value=True), \
                    patch.object(module.Path, "stat", return_value=Mock(st_mode=0o100755)), \
                    patch.object(module.Path, "read_text", return_value=module.WRAPPER), \
                    patch.object(module.Path, "read_bytes", return_value=b"same"):
                self.assertIsNone(client.unavailable_reason)

    def ack(self, **changes):
        return json.dumps(dict(ok=True, operation="smm-max-once", value=255, written=[1, 2, 3, 4], error="", **changes))

    def test_ack_validates_operation_value_all_channels_and_process_exit(self):
        ack = dict(ok=True, operation="smm-max-once", value=255, written=[1, 2, 3, 4], error="")
        self.assertTrue(module.MaxSpeedClient.parse_result(0, json.dumps(ack), "").ok)
        for change in (dict(operation="other"), dict(value=0), dict(written=[1, 2]),
                       dict(written=[1, 2, 3, True]), dict(ok=1), dict(error="failed")):
            self.assertFalse(module.MaxSpeedClient.parse_result(0, json.dumps({**ack, **change}), "").ok)
        for output in ("[]", "null", "{}", "not json", json.dumps(ack) + "\n" + json.dumps(ack)):
            self.assertFalse(module.MaxSpeedClient.parse_result(0, output, "").ok)
        self.assertFalse(module.MaxSpeedClient.parse_result(1, json.dumps(ack), "").ok)

    def test_unavailable_busy_or_closed_never_spawn(self):
        client = module.MaxSpeedClient()
        with patch.object(module.MaxSpeedClient, "unavailable_reason", new_callable=PropertyMock, return_value="not installed"), \
                patch.object(module.subprocess, "Popen") as spawn:
            self.assertFalse(client.request(Mock()))
            client.busy = True
            self.assertFalse(client.request(Mock()))
            client.busy = False
            client.close()
            self.assertFalse(client.request(Mock()))
            spawn.assert_not_called()

    def test_integrity_rejects_unsafe_or_mismatched_root_code(self):
        client = module.MaxSpeedClient()
        with patch.object(module, "protected", return_value=False):
            self.assertIsNotNone(client.unavailable_reason)
        with patch.object(module, "protected", return_value=True), \
                patch.object(module.Path, "stat", return_value=Mock(st_mode=0o100755)), \
                patch.object(module.Path, "read_text", return_value="untrusted wrapper"):
            self.assertIsNotNone(client.unavailable_reason)
        def contents(path):
            return b"old" if str(path).startswith("/usr/lib/") else b"new"
        with patch.object(module, "protected", return_value=True), \
                patch.object(module.Path, "stat", return_value=Mock(st_mode=0o100755)), \
                patch.object(module.Path, "read_text", return_value=module.WRAPPER), \
                patch.object(module.Path, "read_bytes", contents):
            self.assertIsNotNone(client.unavailable_reason)

    def test_timeout_waits_without_kill_or_second_request_and_validates_final_ack(self):
        client = module.MaxSpeedClient()
        child = Mock(returncode=0)
        child.communicate.side_effect = [subprocess.TimeoutExpired("helper", 15), (self.ack(), "")]
        pending, results = [], []
        def thread(target, **kwargs):
            pending.append(target)
            return Mock()
        def callback(result):
            results.append(result)
            if len(results) == 1:
                self.assertTrue(client.busy)
                self.assertFalse(client.request(callback))
        with patch.object(module.MaxSpeedClient, "unavailable_reason", new_callable=PropertyMock, return_value=None), \
                patch.object(module.subprocess, "Popen", return_value=child) as spawn, \
                patch.object(module.threading, "Thread", side_effect=thread), \
                patch.object(module.GLib, "idle_add", side_effect=lambda fn, *args: fn(*args)):
            self.assertTrue(client.request(callback))
            pending.pop()()
            spawn.assert_called_once()
            self.assertEqual(spawn.call_args.args[0], ["pkexec", str(module.HELPER), "max-once"])
        self.assertFalse(client.busy)
        self.assertTrue(results[-1].ok)
        child.kill.assert_not_called(); child.terminate.assert_not_called()

    def test_close_drops_callback_but_does_not_cancel_running_writer(self):
        client = module.MaxSpeedClient()
        callback = Mock()
        client.busy = True
        client.close()
        client._finish(callback, module.ClientResult(True, "done"))
        callback.assert_not_called()
        self.assertFalse(client.busy)

    def test_start_hold_streams_ready_permanent_and_final_ack(self):
        client = module.MaxSpeedClient()
        final_ack = json.dumps(dict(ok=True, operation="smm-max-hold", value=255, written=[1, 2, 3, 4], cycles=5, error=""))
        child = Mock(returncode=0)
        child.poll.return_value = None
        child.stdin = Mock()
        child.stdout = [
            json.dumps({"event": "ready", "operation": "smm-max-hold"}) + "\n",
            json.dumps({"event": "permanent", "operation": "smm-max-hold"}) + "\n",
            final_ack + "\n",
        ]
        child.stderr = Mock(read=Mock(return_value=""))
        pending, results = [], []
        def thread(target, **kwargs):
            pending.append(target)
            return Mock()
        with patch.object(module.MaxSpeedClient, "unavailable_reason", new_callable=PropertyMock, return_value=None), \
                patch.object(module.subprocess, "Popen", return_value=child) as spawn, \
                patch.object(module.threading, "Thread", side_effect=thread), \
                patch.object(module.GLib, "idle_add", side_effect=lambda fn, *args: fn(*args)):
            self.assertTrue(client.start_hold(results.append))
            pending.pop()()
            spawn.assert_called_once()
            self.assertEqual(spawn.call_args.args[0], ["pkexec", str(module.HELPER), "max-hold"])
        self.assertEqual(len(results), 3)
        self.assertTrue(all(r.ok for r in results))
        self.assertIn("5 phút", results[0].message)
        self.assertIn("vĩnh viễn", results[1].message)
        self.assertIn("5 chu kỳ", results[2].message)
        self.assertFalse(client.holding)
        self.assertFalse(client.permanent)
        self.assertFalse(client.busy)

    def test_close_before_hold_popen_completes_still_stops_child(self):
        client = module.MaxSpeedClient()
        child = Mock(returncode=0)
        child.poll.return_value = None
        child.stdin = Mock()
        child.stdout = []
        child.stderr = Mock(read=Mock(return_value=""))
        pending = []

        def thread(target, **kwargs):
            pending.append(target)
            return Mock()

        with patch.object(module.MaxSpeedClient, "unavailable_reason", new_callable=PropertyMock, return_value=None), \
                patch.object(module.subprocess, "Popen", return_value=child), \
                patch.object(module.threading, "Thread", side_effect=thread), \
                patch.object(module.GLib, "idle_add", side_effect=lambda fn, *args: fn(*args)):
            self.assertTrue(client.start_hold(lambda _r: None))
            client.close()
            pending.pop()()
        child.stdin.write.assert_called_once_with("STOP\n")
        child.stdin.close.assert_called_once()
