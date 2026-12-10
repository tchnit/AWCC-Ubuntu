import stat
import struct
import io
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from awcc_linux import keyboard_led_helper as helper


class KeyboardLedHelperTests(unittest.TestCase):
    def test_all_keyboard_commands_succeed_regardless_of_kernel(self):
        frame = [[index, 0, 255, 0] for index in helper.VERIFIED_IDS]

        for kernel in ("7.0.0-38-generic", "7.0.0-44-generic", "6.14.0-generic", "7.0.0-45-generic"):
            port = Mock()
            with patch.object(helper.os, "geteuid", return_value=0), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                    patch.object(helper, "protected_fd", return_value=123), \
                    patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                    patch.object(helper, "KeyboardPort", return_value=port), \
                    patch("builtins.print"):
                self.assertEqual(helper.main(["check"]), 0)
                port.set_frame.assert_not_called()
                port.close.assert_called_once()

            port = Mock()
            with patch.object(helper.os, "geteuid", return_value=0), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                    patch.object(helper, "protected_fd", return_value=123), \
                    patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                    patch.object(helper.signal, "signal"), patch.object(helper, "KeyboardPort", return_value=port), \
                    patch.object(helper, "apply_frame", return_value={"error": "", "ack_count": 12}) as apply, \
                    patch.object(helper.sys, "stdin", io.StringIO(json.dumps({"colors": frame}))), \
                    patch("builtins.print"):
                self.assertEqual(helper.main([helper.APPLY_COMMAND]), 0)
                apply.assert_called_once()
                self.assertEqual(len(apply.call_args.args[1]), 84)
                port.close.assert_called_once()

            port = Mock()
            with patch.object(helper.os, "geteuid", return_value=0), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                    patch.object(helper, "protected_fd", return_value=123), \
                    patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                    patch.object(helper.signal, "signal"), patch.object(helper, "KeyboardPort", return_value=port), \
                    patch.object(helper, "stream_frames", return_value={"error": "", "frame_count": 1}) as stream, \
                    patch("builtins.print"):
                self.assertEqual(helper.main([helper.STREAM_COMMAND]), 0)
                stream.assert_called_once()
                port.close.assert_called_once()

    def test_find_device_retains_model_bios_device_and_descriptor_checks(self):
        import hashlib
        import tempfile

        digest = hashlib.sha256(b"reviewed").hexdigest()

        def make_sysfs(root, *, product="Alienware x17 R1\n", bios="1.27.0\n",
                       usb_iface="3-9:1.0", hid_id="0003:00000D62:0000BABC",
                       descriptor=b"reviewed", duplicate=False):
            dmi = root / "class/dmi/id"
            dmi.mkdir(parents=True)
            (dmi / "product_name").write_text(product)
            (dmi / "bios_version").write_text(bios)
            device = root / "usb" / usb_iface
            device.mkdir(parents=True)
            (device / "uevent").write_text(f"HID_ID={hid_id}\n")
            (device / "report_descriptor").write_bytes(descriptor)
            for name in (("hidraw2", "hidraw3") if duplicate else ("hidraw2",)):
                node = root / "class/hidraw" / name
                node.mkdir(parents=True)
                (node / "device").symlink_to(device)

        cases = (
            ({"product": "Alienware x17 R2\n"}, "Machine/BIOS"),
            ({"bios": "1.28.0\n"}, "Machine/BIOS"),
            ({"usb_iface": "3-8:1.0"}, "USB interface"),
            ({"descriptor": b"tampered"}, "report descriptor"),
            ({"hid_id": "0003:00000D62:00009999"}, "Exactly one"),
            ({"duplicate": True}, "Exactly one"),
        )
        for overrides, pattern in cases:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                make_sysfs(root, **overrides)
                with patch.object(helper, "DESCRIPTOR_HASH", digest):
                    with self.assertRaisesRegex(RuntimeError, pattern):
                        helper.find_device(root)

    def test_find_device_ignores_kernel_version_when_hardware_matches(self):
        import hashlib
        import tempfile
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
            digest = hashlib.sha256(b"reviewed").hexdigest()
            with patch.object(helper, "DESCRIPTOR_HASH", digest), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release="6.14.0-generic")):
                self.assertEqual(helper.find_device(root), node)

    def test_apply_frame_accepts_only_complete_verified_map(self):
        colors = tuple((index, (1, 2, 3)) for index in helper.VERIFIED_IDS)
        reports = helper.frame_reports(colors, allow_applied=True)
        self.assertEqual(len(reports), 12)
        with self.assertRaises(ValueError):
            helper.frame_reports(colors[:-1], allow_applied=True)
        payload = json.dumps({"colors": [[index, 1, 2, 3]
                                          for index in helper.VERIFIED_IDS]})
        self.assertEqual(helper._read_applied_colors(io.StringIO(payload)), colors)
        with self.assertRaises(ValueError):
            helper._read_applied_colors(io.StringIO('{"colors":[],"colors":[]}'))

        port = Mock()
        port.set_frame.return_value = [{}] * 12
        result = helper.apply_frame(port, colors, monotonic=Mock(return_value=1))
        port.set_frame.assert_called_once_with(colors, 4, True)
        self.assertEqual(result["ack_count"], 12)
        self.assertFalse(result["color_verified"])

    def test_stream_frames_processes_lines_and_stops_cleanly(self):
        port = Mock()
        port.init_stream.return_value = [{}] * 3
        port.set_stream_frame.return_value = [{}] * 8
        colors_payload = [[index, 10, 20, 30] for index in helper.VERIFIED_IDS]
        valid_line = json.dumps({"colors": colors_payload})
        stream_input = io.StringIO(f"{valid_line}\n\ninvalid_json\n{valid_line}\nSTOP\n{valid_line}\n")
        emitted = Mock()
        result = helper.stream_frames(port, stream_input, monotonic=Mock(return_value=5), emit=emitted)
        emitted.assert_called_once_with({"event": "ready", "stream": "keyboard"})
        self.assertEqual(result["frame_count"], 2)
        port.init_stream.assert_called_once()
        self.assertEqual(port.set_stream_frame.call_count, 2)
        self.assertEqual(result["error"], "")

        port.init_stream.side_effect = OSError("init failed")
        emitted.reset_mock()
        result = helper.stream_frames(port, io.StringIO(""), emit=emitted)
        emitted.assert_not_called()
        self.assertIn("init failed", result["error"])

        # Verify stream report counts: init (3 reports), frame (8 reports)
        init_reports = helper.stream_init_reports()
        self.assertEqual(len(init_reports), 3)
        self.assertEqual(init_reports[0][1], 0x94)
        self.assertEqual(init_reports[1][1:4], bytes((0x80, 0x01, 0xFE)))
        self.assertEqual(init_reports[2][1], 0x94)

        colors_tuple = tuple((idx, (0, 255, 255)) for idx in helper.VERIFIED_IDS)
        stream_reports = helper.stream_frame_reports(colors_tuple, allow_applied=True)
        self.assertEqual(len(stream_reports), 8)
        self.assertEqual(stream_reports[-2][:3], bytes((0xCC, 0x8C, 0x13)))
        self.assertEqual(stream_reports[-1][:4], bytes((0xCC, 0x8B, 0x01, 0xFF)))

    def test_stream_frames_rejects_oversized_line(self):
        result = helper.stream_frames(Mock(), io.StringIO("x" * (helper.MAX_STREAM_LINE_BYTES + 1)))
        self.assertIn("too large", result["error"])

    def test_stream_frames_rejects_oversized_backlog_line_on_pipe(self):
        import os
        r_fd, w_fd = os.pipe()
        try:
            first = json.dumps({"colors": [[i, 1, 2, 3] for i in helper.VERIFIED_IDS]}).encode() + b"\n"
            oversized = b"x" * (helper.MAX_STREAM_LINE_BYTES + 8) + b"\n"
            os.write(w_fd, first + oversized)
            os.close(w_fd)
            w_fd = -1
            with os.fdopen(r_fd, "r", encoding="utf-8") as pipe_in:
                r_fd = -1
                port = Mock()
                result = helper.stream_frames(port, pipe_in)
            self.assertIn("too large", result["error"])
            port.set_stream_frame.assert_not_called()
        finally:
            if w_fd >= 0:
                os.close(w_fd)
            if r_fd >= 0:
                os.close(r_fd)

    def test_stream_reports_frame_write_failure(self):
        port = Mock()
        port.set_stream_frame.side_effect = OSError("device failed")
        payload = json.dumps({"colors": [[i, 1, 2, 3] for i in helper.VERIFIED_IDS]})
        result = helper.stream_frames(port, io.StringIO(payload + "\n"))
        self.assertIn("device failed", result["error"])
        self.assertEqual(result["frame_count"], 0)

    def test_feature_write_is_deadline_bounded_and_never_retried(self):
        frame = tuple((index, (0, 255, 255)) for index in helper.VERIFIED_IDS)
        port = object.__new__(helper.KeyboardPort)
        port.fd = 123
        with patch.object(helper.time, "monotonic", return_value=5), \
                patch.object(helper.fcntl, "ioctl") as ioctl:
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                port.set_frame(frame, 5, allow_applied=True)
            ioctl.assert_not_called()
        with patch.object(helper.time, "monotonic", return_value=1), \
                patch.object(helper.fcntl, "ioctl", return_value=0) as ioctl:
            result = port.set_frame(frame, 2, allow_applied=True)
            self.assertEqual(len(result), 12)
            self.assertEqual(ioctl.call_count, 12)
            ioctl.assert_any_call(123, helper.HIDIOCSFEATURE_64,
                                  bytearray(helper.frame_reports(frame, allow_applied=True)[0]), True)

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
        old_commands = (
            "test-babc-photo-map-3x15s-cyan-final",
            "test-babc-photo-map-96-135-3x15s-cyan-0-135-final",
            "test-babc-unique-0-135-15s-cyan-final",
            "test-babc-unique-0-135-no-recovery",
        )
        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")), \
                patch.object(helper, "KeyboardPort") as port:
            for args in ([], ["raw"], *([cmd] for cmd in old_commands),
                         [helper.APPLY_COMMAND, "extra"],
                         [helper.STREAM_COMMAND, "extra"]):
                self.assertEqual(helper.main(args), 64)
            port.assert_not_called()
        with patch.object(helper.os, "geteuid", return_value=1000), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")), \
                patch.object(helper, "KeyboardPort") as port:
            self.assertEqual(helper.main([helper.APPLY_COMMAND]), 64)
            port.assert_not_called()
        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.fcntl, "flock"), \
                patch.object(helper.os, "close"), \
                patch.object(helper, "KeyboardPort") as port, \
                patch("builtins.print"):
            self.assertEqual(helper.main(["check"]), 0)
            port.return_value.set_frame.assert_not_called()

        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.fcntl, "flock"), \
                patch.object(helper.os, "close"), \
                patch.object(helper.sys, "stdin", io.StringIO('{"colors":[]}')), \
                patch.object(helper, "KeyboardPort") as port, \
                patch("builtins.print"):
            self.assertEqual(helper.main([helper.APPLY_COMMAND]), 1)
            port.assert_not_called()

    def test_installer_only_copies_fixed_helper_and_never_runs_it(self):
        installer = (Path(__file__).resolve().parents[1]
                     / "tools/install-keyboard-led-helper.sh").read_text()
        self.assertNotIn("/dev/hidraw", installer)
        self.assertNotIn("udevadm", installer)
        self.assertNotIn("pkexec", installer)
        self.assertNotIn("test-babc-", installer)


if __name__ == "__main__":
    unittest.main()
