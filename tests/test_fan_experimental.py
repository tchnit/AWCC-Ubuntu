"""Experimental controls use fake helpers/temp files only; never hardware writes."""
from dataclasses import replace
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from awcc_linux import fan_client, fan_helper, fan_hardware, fan_integrity
from awcc_linux.fan_client import FanClient, FanClientState
from awcc_linux.fan_experimental import allowed_raw, valid_experimental_raw, measured_core_digest, MEASURED_CORE
from awcc_linux.fan_policy import FanControlError


class ExperimentalPolicyTests(unittest.TestCase):
    def test_only_106_sampled_passing_points_are_allowed_without_interpolation(self):
        self.assertEqual(sum(len(allowed_raw(c)) for c in (1, 2, 3, 4)), 106)
        for channel in (1, 2, 3, 4):
            self.assertIn(100, allowed_raw(channel))
            self.assertIn(255, allowed_raw(channel))
            for raw in range(256):
                expected = (raw % 10 == 0 or raw == 255) and not (raw == 0 and channel in (3, 4))
                self.assertEqual(valid_experimental_raw(channel, raw), expected)
        for channel, raw in ((True, 100), (0, 100), (5, 100), (1, True), (1, 256), (1, 10.0)):
            self.assertFalse(valid_experimental_raw(channel, raw))

    def test_modified_actuation_core_requires_new_hardware_evidence(self):
        source = Path(__file__).resolve().parents[1] / "src/awcc_linux"
        digest = measured_core_digest(source)
        self.assertNotEqual(digest, MEASURED_CORE)
        # Never rebase the evidence pin to make a workspace-only fix runnable.
        self.assertEqual(MEASURED_CORE, "46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615")
        with patch.object(fan_integrity, "fan_candidate_reason", return_value=None), \
             patch.object(fan_integrity, "measured_core_digest", return_value=digest):
            self.assertIn("Core", fan_integrity.fan_experimental_reason())


class ExperimentalGateTests(unittest.TestCase):
    def test_explicit_root_opt_in_does_not_open_production(self):
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "experimental.json"
            missing = Path(directory) / "no-production-record.json"
            with patch.object(fan_integrity, "fan_candidate_reason", return_value=None), \
                 patch.object(fan_integrity, "protected", return_value=True), \
                 patch.object(fan_integrity, "payload_digest", return_value="candidate"), \
                 patch.object(fan_integrity, "measured_core_digest", return_value=MEASURED_CORE), \
                 patch.object(fan_integrity, "EXPERIMENTAL", record), patch.object(fan_integrity, "DEPLOYMENT", missing):
                self.assertIsNotNone(fan_integrity.fan_experimental_reason())
                expected = fan_integrity.experimental_record()
                record.write_text(json.dumps(expected))
                self.assertIsNone(fan_integrity.fan_experimental_reason())
                self.assertIsNotNone(fan_integrity.fan_deployment_reason())
                self.assertFalse(missing.exists())
                for field in expected:
                    record.write_text(json.dumps({**expected, field:"wrong"}))
                    self.assertIsNotNone(fan_integrity.fan_experimental_reason(), field)

    def test_candidate_core_and_root_protection_are_all_mandatory(self):
        with patch.object(fan_integrity, "fan_candidate_reason", return_value="old helper"):
            self.assertEqual(fan_integrity.fan_experimental_reason(), "old helper")
        with patch.object(fan_integrity, "fan_candidate_reason", return_value=None), \
             patch.object(fan_integrity, "measured_core_digest", return_value="changed"):
            self.assertIn("Core", fan_integrity.fan_experimental_reason())
        with patch.object(fan_integrity, "fan_candidate_reason", return_value=None), \
             patch.object(fan_integrity, "measured_core_digest", return_value=MEASURED_CORE), \
             patch.object(fan_integrity, "protected", return_value=False):
            self.assertIn("root", fan_integrity.fan_experimental_reason())


class ExperimentalHelperTests(unittest.TestCase):
    def serve(self, raw, channel):
        session = Mock()
        session.levels = dict.fromkeys((1, 2, 3, 4), 100)
        session.deadline = 60
        session.clock.return_value = 0
        reader, writer = os.pipe()
        try:
            command = dict(op="set", channel=channel, raw=raw, seq=1)
            os.write(writer, b'{"op":"start"}\n' + json.dumps(command).encode() + b'\n{"op":"stop"}\n')
            os.close(writer); writer = None
            with patch.object(fan_helper, "reply"):
                fan_helper.serve(session, reader, experimental=True)
        finally:
            os.close(reader)
            if writer is not None: os.close(writer)
            self.session = session

    def test_root_rejects_unsampled_and_failed_values_before_target_write(self):
        for channel, raw in ((3, 0), (4, 0), (1, 64), (2, 1), (3, 254)):
            with self.assertRaises(FanControlError): self.serve(raw, channel)
            self.session.set_boost.assert_not_called()
        self.serve(255, 4)
        self.session.set_boost.assert_called_once_with(4, 255)

    def test_missing_experimental_opt_in_never_creates_port(self):
        with patch.object(fan_helper.os, "geteuid", return_value=0), \
             patch.object(fan_helper, "fan_experimental_reason", return_value="not enabled"), \
             patch.object(fan_helper, "reply"), patch.object(fan_hardware, "NativeFanPort") as port:
            self.assertEqual(fan_helper.main(["experimental-session"]), 77)
            port.assert_not_called()

    def test_experimental_server_failure_still_runs_recovery(self):
        port = Mock(directory=Path("/unused-test-runtime")); port.finish.return_value = True
        session = Mock(armed=True); session.stop.return_value = True
        with patch.object(fan_helper.os, "geteuid", return_value=0), patch.object(fan_helper.os, "umask"), \
             patch.dict(os.environ), patch.object(fan_helper.signal, "signal"), \
             patch.object(fan_helper, "fan_experimental_reason", return_value=None), \
             patch.object(fan_hardware, "acquire_singleton", return_value=123), \
             patch.object(fan_hardware, "NativeFanPort", return_value=port), \
             patch.object(fan_helper, "FanSession", return_value=session), \
             patch.object(fan_helper, "serve", side_effect=FanControlError("rejected experimental raw")) as serve, \
             patch.object(fan_helper.os, "close"), patch.object(fan_helper, "reply") as reply:
            self.assertEqual(fan_helper.main(["experimental-session"]), 1)
            serve.assert_called_once_with(session, experimental=True)
        session.stop.assert_called_once(); port.finish.assert_called_once()
        self.assertTrue(reply.call_args.kwargs["restored"])


class ExperimentalClientTests(unittest.TestCase):
    def setUp(self):
        self.client = FanClient(dispatch=lambda fn, *args: fn(*args))
        self.addCleanup(self.client.close)

    def test_mode_is_explicit_and_locked_for_running_sessions(self):
        self.assertFalse(self.client.experimental)
        self.assertFalse(self.client.set_experimental("yes"))
        self.assertTrue(self.client.set_experimental(True))
        self.client.state = replace(self.client.state, running=True)
        self.assertFalse(self.client.set_experimental(False))
        self.assertTrue(self.client.experimental)

    def test_default_client_keeps_production_gate_and_experimental_needs_own_gate(self):
        with patch.object(fan_client, "fan_deployment_reason", return_value="production closed"), \
             patch.object(fan_client, "fan_experimental_reason", return_value="not enabled"), \
             patch.object(fan_client.threading, "Thread") as launch:
            self.assertFalse(self.client.start())
            self.client.set_experimental(True)
            self.assertFalse(self.client.start())
            launch.assert_not_called()
        with patch.object(fan_client, "fan_experimental_reason", return_value=None), \
             patch.object(fan_client.threading, "Thread") as launch:
            self.assertTrue(self.client.start())
            launch.return_value.start.assert_called_once()

    def test_client_rejects_failed_or_unsampled_raw_without_queueing(self):
        self.client.set_experimental(True)
        self.client.state = FanClientState(running=True, ready=True)
        for channel, raw in ((3, 0), (4, 0), (1, 1), (2, 64), (3, 254)):
            self.assertFalse(self.client.set_boost(channel, raw))
            self.assertTrue(self.client.commands.empty())
        self.assertTrue(self.client.set_boost(3, 10))
        self.assertEqual(self.client.commands.get_nowait()["raw"], 10)

    def test_transport_selects_separate_route_and_rejects_wrong_handshake(self):
        self.client.set_experimental(True)
        child = Mock(); child.poll.return_value = 0
        child.stdout.read.return_value = b'{"protocol":1,"event":"starting","mode":"validation-session"}\n'
        with patch.object(fan_client.subprocess, "Popen", return_value=child) as launch, \
             patch.object(fan_client.select, "select", return_value=([child.stdout], [], [])):
            self.client._worker()
        self.assertEqual(launch.call_args.args[0][-1], "experimental-session")
        child.stdin.write.assert_not_called()
        child.kill.assert_not_called(); child.terminate.assert_not_called()
        self.assertFalse(self.client.state.ready)

    def test_transport_rejects_ready_levels_outside_experimental_allow_list(self):
        self.client.set_experimental(True)
        child = Mock(); child.poll.return_value = 0
        child.stdout.read.return_value = (b'{"protocol":1,"event":"starting","mode":"experimental-limited"}\n'
                                         b'{"protocol":1,"event":"ready","levels":{"1":100,"2":100,"3":0,"4":100},"remaining":50}\n')
        with patch.object(fan_client.subprocess, "Popen", return_value=child), \
             patch.object(fan_client.select, "select", return_value=([child.stdout], [], [])):
            self.client._worker()
        child.stdin.write.assert_called_once_with(b'{"op":"start"}\n')
        self.assertFalse(self.client.state.ready)
        self.assertIn("allow-list", self.client.state.message)
