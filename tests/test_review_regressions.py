import os
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from awcc_linux import max_speed
from awcc_linux import fan_integrity, led_helper, keyboard_led_helper
from awcc_linux.led_control import LedControlClient
from awcc_linux.max_speed_client import MaxSpeedClient
from awcc_linux.profile_control import ProfileController
import test_max_speed
import test_power_profiles


class ReviewRegressionTests(unittest.TestCase):
    def setUp(self):
        test_max_speed.MaxSpeedTests.setUp(self)

    def test_hold_command_requires_root_and_exact_argument(self):
        with patch.object(max_speed.os, "geteuid", return_value=1000), \
                patch.object(max_speed, "run_hold") as hold:
            self.assertEqual(max_speed.main(["max-hold"]), 64)
            hold.assert_not_called()

    def test_pending_stop_prevents_first_hold_write(self):
        read_fd, write_fd = os.pipe()
        try:
            os.write(write_fd, b"STOP\n")
            with patch.object(max_speed.os, "write") as write:
                with self.assertRaises(max_speed.MaxSpeedError):
                    max_speed.run_hold(self.root, stop_fd=read_fd)
                write.assert_not_called()
        finally:
            os.close(read_fd)
            os.close(write_fd)

    def test_hold_failure_ack_keeps_error_and_written_channels(self):
        payload = json.dumps(dict(ok=False, operation=max_speed.HOLD_OPERATION, value=255,
                                  written=[1, 2], cycles=0, error="failed channel 3"))
        message = MaxSpeedClient.parse_hold_result(1, payload, "").message
        self.assertIn("failed channel 3", message)
        self.assertIn("[1, 2]", message)

    def test_hold_rejects_long_input_and_releases_lock(self):
        read_fd, write_fd = os.pipe()
        try:
            def emit(*args, **kwargs):
                os.write(write_fd, b"x" * 1100)
            with self.assertRaises(max_speed.MaxSpeedError):
                max_speed.run_hold(self.root, stop_fd=read_fd, emit=emit, interval=1)
            fd = max_speed.acquire_singleton()
            os.close(fd)
        finally:
            os.close(read_fd)
            os.close(write_fd)

    def test_fan_digest_includes_control_and_recovery_modules(self):
        self.assertTrue({"fan_helper.py", "fan_hardware.py", "fan_session.py"} <= set(fan_integrity.FAN_MODULES))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (*fan_integrity.HELPER_MODULES, *fan_integrity.FAN_MODULES):
                (root / name).write_bytes(b"before")
            before = fan_integrity.payload_digest(root)
            (root / "fan_hardware.py").write_bytes(b"changed")
            self.assertNotEqual(before, fan_integrity.payload_digest(root))

    def test_helper_files_needed_by_installer_exist(self):
        directory = Path(__file__).resolve().parents[1] / "src/awcc_linux"
        for name in ("fan_helper.py", "fan_hardware.py", "fan_session.py", "fan_client.py"):
            self.assertTrue((directory / name).is_file())

    def test_failed_quiet_recovery_does_not_write_performance_directly(self):
        test = test_power_profiles.PowerProfileTransactionTests()
        original = ProfileController._set_profile_locked
        writes = []
        def recovery(controller, requested, delays):
            if not controller._in_ppd_recovery:
                return original(controller, requested, delays)
            root = controller.sys_root.resolve()
            real_write = Path.write_text
            def write(path, value, *args, **kwargs):
                self.assertTrue(path.resolve().is_relative_to(root))
                writes.append(value.strip())
                if value.strip() == "quiet":
                    raise OSError("simulated failure")
                return real_write(path, value, *args, **kwargs)
            with patch.object(Path, "write_text", write):
                return original(controller, requested, delays)
        try:
            with patch.object(ProfileController, "_set_profile_locked", recovery):
                test.run_request(initial="performance", initial_platform="quiet", target="balanced", fail_get=3)
        finally:
            test.doCleanups()
        self.assertEqual(writes, ["quiet"])
