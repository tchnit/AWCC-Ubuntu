import stat
import struct
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from awcc_linux import keyboard_led_helper as helper


class KeyboardLedHelperTests(unittest.TestCase):
    def test_three_frames_uniquely_encode_every_fixed_candidate(self):
        codes = [tuple(helper.PHOTO_FRAMES[frame][index][1] for frame in range(3))
                 for index in helper.CANDIDATE_IDS]
        self.assertEqual(len(codes), 96)
        self.assertEqual(len(set(codes)), 96)
        self.assertEqual(tuple(index for index, _rgb in helper.CYAN_FRAME),
                         helper.CANDIDATE_IDS)

    def test_reports_are_fixed_api5_feature_frames_without_save(self):
        values = helper.frame_reports(helper.PHOTO_FRAMES[0])
        self.assertEqual(len(values), 13)
        self.assertTrue(all(len(value) == 64 and value[0] == 0xCC for value in values))
        self.assertEqual(values[0][1], 0x94)
        self.assertEqual(values[1][1:9], bytes((0x80, 1, 0xFE, 0, 0, 1, 1, 1)))
        self.assertEqual(values[2][1:4], bytes((0x8B, 1, 0xFF)))
        self.assertEqual(values[-2][1:3], bytes((0x8C, 0x13)))
        self.assertEqual(values[-1][1:4], bytes((0x8B, 1, 0xFF)))
        self.assertNotIn(0x95, [value[1] for value in values])
        encoded_ids = []
        for value in values[4:-2]:
            self.assertEqual(value[1:4], bytes((0x8C, 2, 0)))
            encoded_ids.extend(value[pos] for pos in range(4, 64, 4) if value[pos])
        self.assertEqual(encoded_ids, list(range(1, 97)))

    def test_arbitrary_indices_or_colors_are_rejected(self):
        with self.assertRaises(ValueError):
            helper.color_reports(((0, helper.CYAN),))
        changed = list(helper.CYAN_FRAME)
        changed[0] = (0, (1, 2, 3))
        with self.assertRaises(ValueError):
            helper.color_reports(tuple(changed))

    def test_trial_holds_three_frames_then_always_finishes_cyan(self):
        port, sleep = Mock(), Mock()
        port.set_frame.return_value = [{}] * 13
        result = helper.photo_trial(port, sleep=sleep,
                                    monotonic=Mock(side_effect=[1, 2, 3, 4]))
        self.assertEqual([item.args[0] for item in port.set_frame.call_args_list],
                         [*helper.PHOTO_FRAMES, helper.CYAN_FRAME])
        self.assertEqual(sleep.call_args_list, [call(15), call(15), call(15)])
        self.assertTrue(result["final_cyan_sent"])
        self.assertFalse(result["color_verified"])

    def test_failed_frame_stops_mapping_but_still_attempts_cyan(self):
        port = Mock()
        port.set_frame.side_effect = [[{}] * 13, OSError("frame failed"), [{}] * 13]
        result = helper.photo_trial(port, sleep=Mock(),
                                    monotonic=Mock(side_effect=[1, 2, 3]))
        self.assertEqual([item.args[0] for item in port.set_frame.call_args_list],
                         [helper.PHOTO_FRAMES[0], helper.PHOTO_FRAMES[1], helper.CYAN_FRAME])
        self.assertTrue(result["final_cyan_sent"])
        self.assertIn("frame failed", result["error"])

    def test_feature_write_is_deadline_bounded_and_never_retried(self):
        port = object.__new__(helper.KeyboardPort)
        port.fd = 123
        with patch.object(helper.time, "monotonic", return_value=5), \
                patch.object(helper.fcntl, "ioctl") as ioctl:
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                port.set_frame(helper.CYAN_FRAME, 5)
            ioctl.assert_not_called()
        with patch.object(helper.time, "monotonic", return_value=1), \
                patch.object(helper.fcntl, "ioctl", return_value=0) as ioctl:
            result = port.set_frame(helper.CYAN_FRAME, 2)
            self.assertEqual(len(result), 13)
            self.assertEqual(ioctl.call_count, 13)
            ioctl.assert_any_call(123, helper.HIDIOCSFEATURE_64,
                                  bytearray(helper.frame_reports(helper.CYAN_FRAME)[0]), True)

    def test_wrong_opened_identity_closes_without_feature_write(self):
        node = Mock()
        node.name = "hidraw6"
        node.__truediv__ = Mock(return_value=Mock(read_text=Mock(return_value="240:6")))
        meta = SimpleNamespace(st_mode=stat.S_IFCHR | 0o600, st_uid=0,
                               st_rdev=helper.os.makedev(240, 6))
        with patch.object(helper, "find_device", return_value=node), \
                patch.object(helper.os, "open", return_value=123), \
                patch.object(helper.os, "fstat", return_value=meta), \
                patch.object(helper.os, "close") as close, \
                patch.object(helper.fcntl, "ioctl",
                             side_effect=lambda fd, req, data, mutate:
                             data.__setitem__(slice(None), struct.pack("Ihh", 3, 0x0D62, 0x1234))):
            with self.assertRaises(RuntimeError):
                helper.KeyboardPort()
            close.assert_called_once_with(123)

    def test_invalid_command_nonroot_and_check_never_write(self):
        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper, "KeyboardPort") as port:
            for args in ([], ["raw"], [helper.COMMAND, "extra"]):
                self.assertEqual(helper.main(args), 64)
            port.assert_not_called()
        with patch.object(helper.os, "geteuid", return_value=1000), \
                patch.object(helper, "KeyboardPort") as port:
            self.assertEqual(helper.main([helper.COMMAND]), 64)
            port.assert_not_called()
        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.fcntl, "flock"), \
                patch.object(helper.os, "close"), \
                patch.object(helper, "KeyboardPort") as port, \
                patch("builtins.print"):
            self.assertEqual(helper.main(["check"]), 0)
            port.return_value.set_frame.assert_not_called()

    def test_installer_only_copies_fixed_helper_and_never_runs_it(self):
        installer = (Path(__file__).resolve().parents[1]
                     / "tools/install-keyboard-led-helper.sh").read_text()
        self.assertNotIn("/dev/hidraw", installer)
        self.assertNotIn("udevadm", installer)
        self.assertNotIn("pkexec", installer)
        self.assertNotIn(helper.COMMAND, installer)


if __name__ == "__main__":
    unittest.main()
