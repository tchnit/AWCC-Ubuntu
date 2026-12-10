from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location(
    "keyboard_kernel44_trial", Path(__file__).resolve().parents[1] / "research/keyboard_kernel44_trial.py")
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


class KeyboardKernel44TrialTests(unittest.TestCase):
    def test_exact_confirmation_and_fixed_frame(self):
        for user, args in ((1000, [trial.CONFIRM]), (0, []), (0, [trial.CONFIRM, "extra"])):
            with patch.object(trial.os, "geteuid", return_value=user), \
                    patch.object(trial.helper, "KeyboardPort") as port, redirect_stderr(io.StringIO()):
                self.assertEqual(trial.main(args), 64)
                port.assert_not_called()
        port = Mock()
        def make_port():
            self.assertIs(trial.helper.find_device, trial.find_device_44)
            return port
        with patch.object(trial.os, "geteuid", return_value=0), \
                patch.object(trial.helper, "protected_fd", return_value=123), \
                patch.object(trial.fcntl, "flock"), patch.object(trial.os, "close"), \
                patch.object(trial.helper, "KeyboardPort", side_effect=make_port), \
                patch.object(trial.helper, "apply_frame", return_value={"error": "", "ack_count": 12}) as apply, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main([trial.CONFIRM]), 0)
            frame = tuple((index, (0, 255, 0)) for index in trial.helper.VERIFIED_IDS)
            apply.assert_called_once_with(port, frame)
            self.assertEqual(len(trial.helper.frame_reports(frame, allow_applied=True)), 12)
            port.close.assert_called_once()

    def test_device_kernel_interface_and_descriptor_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dmi = root / "class/dmi/id"
            dmi.mkdir(parents=True)
            (dmi / "product_name").write_text("Alienware x17 R1\n")
            (dmi / "bios_version").write_text("1.27.0\n")
            node = root / "class/hidraw/hidraw2"
            node.mkdir(parents=True)
            device = root / "usb/3-9:1.0"
            device.mkdir(parents=True)
            (device / "uevent").write_text("HID_ID=0003:00000D62:0000BABC\n")
            (device / "report_descriptor").write_bytes(b"reviewed")
            (node / "device").symlink_to(device)
            with patch.object(trial.helper, "DESCRIPTOR_HASH", hashlib.sha256(b"reviewed").hexdigest()), \
                    patch.object(trial.os, "uname", return_value=Mock(release="7.0.0-44-generic")):
                self.assertEqual(trial.find_device_44(root), node)
                other = root / "usb/3-8:1.0"
                other.mkdir()
                (other / "uevent").write_text("HID_ID=0003:00000D62:0000BABC\n")
                (node / "device").unlink()
                (node / "device").symlink_to(other)
                with self.assertRaisesRegex(RuntimeError, "interface"):
                    trial.find_device_44(root)
                (node / "device").unlink()
                (node / "device").symlink_to(device)
                (device / "report_descriptor").write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "descriptor"):
                    trial.find_device_44(root)
            with patch.object(trial.os, "uname", return_value=Mock(release="7.0.0-38-generic")):
                with self.assertRaisesRegex(RuntimeError, "kernel"):
                    trial.find_device_44(root)


if __name__ == "__main__":
    unittest.main()
