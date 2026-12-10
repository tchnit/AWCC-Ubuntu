from contextlib import redirect_stdout, redirect_stderr
import importlib.util
import io
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, call, patch


PATH = Path(__file__).resolve().parents[1] / "research/led_kernel42_logo_trial.py"
spec = importlib.util.spec_from_file_location("led_kernel42_logo_trial", PATH)
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


class Kernel42LogoTrialTests(unittest.TestCase):
    def test_kernel44_power_requires_confirmation_and_only_blue_zone_zero(self):
        for user, args in ((1000, [trial.CONFIRM_44_POWER]), (0, [trial.CONFIRM_44_POWER, "extra"])):
            with patch.object(trial.os, "geteuid", return_value=user), \
                    patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
                self.assertEqual(trial.main(args), 64)
                port.assert_not_called()
        port = Mock()
        def make_port():
            self.assertIs(trial.led_helper.find_device, trial.find_device_44)
            return port
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "protected_fd", return_value=123), \
                patch.object(trial.fcntl, "flock"), patch.object(trial.os, "close"), \
                patch.object(trial.led_helper, "ChassisPort", side_effect=make_port), \
                patch.object(trial.led_helper, "apply_frame", return_value={"error": "", "ack_count": 4}) as apply, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM_44_POWER]), 0)
            apply.assert_called_once_with(port, ((0, trial.led_helper.BLUE),))
            port.close.assert_called_once()
        with patch.object(trial.led_helper.time, "monotonic", return_value=0):
            trial.led_helper.ChassisPort.set_applied_colors(port, ((0, trial.led_helper.BLUE),), 10)
        self.assertEqual([c.args[0] for c in port.send_control_output.call_args_list], [
            trial.led_helper.control_packet(4), trial.led_helper.control_packet(1),
            trial.led_helper.applied_packet(trial.led_helper.BLUE, 0), trial.led_helper.control_packet(3)])

    def test_kernel44_full_stadium_requires_confirmation_and_fixed_palette(self):
        for user, args in ((1000, [trial.CONFIRM_44_STADIUM_FULL]), (0, [trial.CONFIRM_44_STADIUM_FULL, "extra"])):
            with patch.object(trial.os, "geteuid", return_value=user), \
                    patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
                self.assertEqual(trial.main(args), 64)
                port.assert_not_called()
        port = Mock()
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "protected_fd", return_value=123), \
                patch.object(trial.fcntl, "flock"), patch.object(trial.os, "close"), \
                patch.object(trial.led_helper, "ChassisPort", return_value=port), \
                patch.object(trial.led_helper, "apply_frame", return_value={"error": "", "ack_count": 13}) as apply, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM_44_STADIUM_FULL]), 0)
            apply.assert_called_once_with(port, trial.led_helper.STADIUM_PALETTE)
            port.close.assert_called_once()
        with patch.object(trial.led_helper.time, "monotonic", return_value=0):
            trial.led_helper.ChassisPort.set_applied_colors(port, trial.led_helper.STADIUM_PALETTE, 10)
        self.assertEqual(port.send_control_output.call_count, 13)
        self.assertEqual([c.args[0] for c in port.send_control_output.call_args_list], [
            trial.led_helper.control_packet(4), trial.led_helper.control_packet(1),
            *[trial.led_helper.applied_packet(color, zone) for zone, color in trial.led_helper.STADIUM_PALETTE],
            trial.led_helper.control_packet(3)])

    def test_kernel44_stadium_requires_confirmation_and_selects_only_zone_10(self):
        for user, args in ((1000, [trial.CONFIRM_44_STADIUM]), (0, [trial.CONFIRM_44_STADIUM, "extra"])):
            with patch.object(trial.os, "geteuid", return_value=user), \
                    patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
                self.assertEqual(trial.main(args), 64)
                port.assert_not_called()
        port = Mock()
        def make_port():
            self.assertIs(trial.led_helper.find_device, trial.find_device_44)
            return port
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "protected_fd", return_value=123), \
                patch.object(trial.fcntl, "flock"), patch.object(trial.os, "close"), \
                patch.object(trial.led_helper, "ChassisPort", side_effect=make_port), \
                patch.object(trial.led_helper, "apply_frame", return_value={"error": "", "ack_count": 4}) as apply, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM_44_STADIUM]), 0)
            apply.assert_called_once_with(port, ((10, trial.led_helper.GREEN),))
            port.close.assert_called_once()

    def test_stadium_frame_contains_exactly_four_control_reports(self):
        port = Mock()
        with patch.object(trial.led_helper.time, "monotonic", return_value=0):
            trial.led_helper.ChassisPort.set_applied_colors(port, ((10, trial.led_helper.GREEN),), 10)
        port.send_control_output.assert_has_calls([
            call(trial.led_helper.control_packet(4)),
            call(trial.led_helper.control_packet(1)),
            call(trial.led_helper.applied_packet(trial.led_helper.GREEN, 10)),
            call(trial.led_helper.control_packet(3)),
        ])
        self.assertEqual(port.send_control_output.call_count, 4)

    def test_kernel44_red_requires_confirmation_and_sends_only_red_logo(self):
        for user, args in ((1000, [trial.CONFIRM_44_RED]), (0, [trial.CONFIRM_44_RED, "extra"])):
            with patch.object(trial.os, "geteuid", return_value=user), \
                    patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
                self.assertEqual(trial.main(args), 64)
                port.assert_not_called()
        port = Mock()
        def make_port():
            self.assertIs(trial.led_helper.find_device, trial.find_device_44)
            return port
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "protected_fd", return_value=123), \
                patch.object(trial.fcntl, "flock"), patch.object(trial.os, "close"), \
                patch.object(trial.led_helper, "ChassisPort", side_effect=make_port), \
                patch.object(trial.led_helper, "apply_frame", return_value={"error": "", "ack_count": 4}) as apply, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM_44_RED]), 0)
            apply.assert_called_once_with(port, ((1, trial.led_helper.RED),))
            port.close.assert_called_once()

    def test_kernel44_requires_matching_identity_and_reviewed_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dmi = root / "class/dmi/id"
            dmi.mkdir(parents=True)
            (dmi / "product_name").write_text("Alienware x17 R1\n")
            (dmi / "bios_version").write_text("1.27.0\n")
            node = root / "class/hidraw/hidraw2"
            node.mkdir(parents=True)
            device = root / "usb/3-4:1.0"
            device.mkdir(parents=True)
            (device / "uevent").write_text("HID_ID=0003:0000187C:00000550\n")
            (device / "report_descriptor").write_bytes(b"reviewed")
            (node / "device").symlink_to(device)
            digest = hashlib.sha256(b"reviewed").hexdigest()
            with patch.object(trial.led_helper, "DESCRIPTOR_HASH", digest), \
                    patch.object(trial.os, "uname", return_value=Mock(release="7.0.0-44-generic")):
                self.assertEqual(trial.find_device_44(root), node)
                with self.assertRaisesRegex(RuntimeError, "kernel"):
                    trial.find_device_42(root)
                (device / "report_descriptor").write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "descriptor"):
                    trial.find_device_44(root)
            with patch.object(trial.os, "uname", return_value=Mock(release="7.0.0-42-generic")):
                with self.assertRaisesRegex(RuntimeError, "kernel"):
                    trial.find_device_44(root)

    def test_kernel44_requires_exact_confirmation_and_selects_one_cyan_logo(self):
        with patch.object(trial.os, "geteuid", return_value=1000), \
                patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM_44]), 64)
            port.assert_not_called()
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM_44, "extra"]), 64)
            port.assert_not_called()
        port = Mock()
        def make_port():
            self.assertIs(trial.led_helper.find_device, trial.find_device_44)
            return port
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "protected_fd", return_value=123), \
                patch.object(trial.fcntl, "flock"), patch.object(trial.os, "close"), \
                patch.object(trial.led_helper, "ChassisPort", side_effect=make_port), \
                patch.object(trial.led_helper, "apply_frame", return_value={"error": "", "ack_count": 4}) as apply, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM_44]), 0)
            apply.assert_called_once_with(port, ((1, trial.led_helper.CYAN),))
            port.close.assert_called_once()

    def test_preflight_requires_exact_kernel_identity_and_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dmi = root / "class/dmi/id"
            dmi.mkdir(parents=True)
            (dmi / "product_name").write_text("Alienware x17 R1\n")
            (dmi / "bios_version").write_text("1.27.0\n")
            node = root / "class/hidraw/hidraw2"
            node.mkdir(parents=True)
            device = root / "usb/3-4:1.0"
            device.mkdir(parents=True)
            (device / "uevent").write_text("HID_ID=0003:0000187C:00000550\n")
            (device / "report_descriptor").write_bytes(b"reviewed")
            (node / "device").symlink_to(device)
            digest = hashlib.sha256(b"reviewed").hexdigest()
            with patch.object(trial.led_helper, "DESCRIPTOR_HASH", digest), \
                    patch.object(trial.os, "uname", return_value=Mock(release="7.0.0-42-generic")):
                self.assertEqual(trial.find_device_42(root), node)
                (device / "report_descriptor").write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "descriptor"):
                    trial.find_device_42(root)
            with patch.object(trial.os, "uname", return_value=Mock(release="7.0.0-43-generic")):
                with self.assertRaisesRegex(RuntimeError, "kernel"):
                    trial.find_device_42(root)

    def test_confirmation_and_root_are_required_before_open(self):
        with patch.object(trial.os, "geteuid", return_value=1000), \
                patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM]), 64)
            port.assert_not_called()
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "ChassisPort") as port, redirect_stderr(io.StringIO()):
            self.assertEqual(trial.main([]), 64)
            port.assert_not_called()

    def test_one_fixed_logo_frame_and_close(self):
        port = Mock()
        result = {"error": "", "ack_count": 4}
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.led_helper, "protected_fd", return_value=123), \
                patch.object(trial.fcntl, "flock"), patch.object(trial.os, "close"), \
                patch.object(trial.led_helper, "ChassisPort", return_value=port), \
                patch.object(trial.led_helper, "apply_frame", return_value=result) as apply, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM]), 0)
            apply.assert_called_once_with(port, ((1, trial.led_helper.CYAN),))
            port.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
