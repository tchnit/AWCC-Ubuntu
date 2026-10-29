import json
from unittest.mock import Mock, PropertyMock, patch
import subprocess
import unittest

from awcc_linux import max_speed_client as module


class MaxSpeedClientTests(unittest.TestCase):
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
