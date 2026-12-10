from pathlib import Path
import signal
import io
import json
import stat
import struct
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

from awcc_linux import led_helper as helper


class LedHelperTests(unittest.TestCase):
    def test_partial_effect_is_rejected_before_opening_device(self):
        payload = json.dumps({"effect": "morph", "zone": 1, "color": [1, 2, 3]})
        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                patch.object(helper, "ChassisPort") as port, \
                patch.object(helper.sys, "stdin", io.StringIO(payload)), patch("builtins.print"):
            self.assertEqual(helper.main([helper.EFFECT_COMMAND]), 1)
            port.assert_not_called()

    def test_complete_region_combinations_are_accepted_without_partial_stadium(self):
        colors = [[0, 1, 2, 3], *[[zone, 3, 2, 1] for zone in range(10, 20)]]
        self.assertEqual(len(helper._read_applied_colors(io.StringIO(json.dumps({"colors": colors})))), 11)
        with self.assertRaises(ValueError):
            helper._read_applied_colors(io.StringIO(json.dumps({"colors": colors[:-1]})))

    def test_all_led_commands_and_combined_frames_succeed_regardless_of_kernel(self):
        combined = [[0, 1, 2, 3], [1, 1, 2, 3], *[[z, 1, 2, 3] for z in range(10, 20)]]
        effect_payload = json.dumps({"effects": [{"effect": "morph", "zone": 1, "color": [255, 0, 0]}],
                                     "static_colors": [[0, 1, 2, 3], *[[z, 1, 2, 3] for z in range(10, 20)]]})

        for kernel in ("7.0.0-38-generic", "7.0.0-44-generic", "6.14.0-generic", "7.0.0-45-generic"):
            port = Mock()
            with patch.object(helper.os, "geteuid", return_value=0), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                    patch.object(helper, "protected_fd", return_value=123), \
                    patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                    patch.object(helper, "ChassisPort", return_value=port), \
                    patch("builtins.print"):
                self.assertEqual(helper.main(["check"]), 0)
                port.set_applied_colors.assert_not_called()
                port.send_control_output.assert_not_called()
                port.close.assert_called_once()

            for payload_colors in (
                [[0, 1, 2, 3]],
                [[1, 1, 2, 3]],
                [[z, 1, 2, 3] for z in range(10, 20)],
                combined,
            ):
                port = Mock()
                with patch.object(helper.os, "geteuid", return_value=0), \
                        patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                        patch.object(helper, "protected_fd", return_value=123), \
                        patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                        patch.object(helper.signal, "signal"), patch.object(helper, "ChassisPort", return_value=port), \
                        patch.object(helper, "apply_frame", return_value={"error": "", "ack_count": 4}) as apply, \
                        patch.object(helper.sys, "stdin", io.StringIO(json.dumps({"colors": payload_colors}))), \
                        patch("builtins.print"):
                    if payload_colors == combined:
                        self.assertEqual(helper.main([helper.APPLY_COMMAND]), 0)
                        apply.assert_called_once()
                        port.close.assert_called_once()
                    else:
                        self.assertEqual(helper.main([helper.APPLY_COMMAND]), 1)
                        apply.assert_not_called()
                        port.close.assert_not_called()

            port = Mock()
            with patch.object(helper.os, "geteuid", return_value=0), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                    patch.object(helper, "protected_fd", return_value=123), \
                    patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                    patch.object(helper.signal, "signal"), patch.object(helper, "ChassisPort", return_value=port), \
                    patch.object(helper, "apply_effect", return_value={"error": "", "ack_count": 5}) as apply_eff, \
                    patch.object(helper.sys, "stdin", io.StringIO(effect_payload)), \
                    patch("builtins.print"):
                self.assertEqual(helper.main([helper.EFFECT_COMMAND]), 0)
                apply_eff.assert_called_once()
                port.close.assert_called_once()

            port = Mock()
            with patch.object(helper.os, "geteuid", return_value=0), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                    patch.object(helper, "protected_fd", return_value=123), \
                    patch.object(helper.fcntl, "flock"), patch.object(helper.os, "close"), \
                    patch.object(helper.signal, "signal"), patch.object(helper, "ChassisPort", return_value=port), \
                    patch.object(helper, "stream_frames", return_value={"error": "", "frame_count": 1}) as stream, \
                    patch("builtins.print"):
                self.assertEqual(helper.main([helper.STREAM_COMMAND]), 0)
                stream.assert_called_once()
                port.close.assert_called_once()

    def test_find_device_retains_model_bios_device_and_descriptor_checks(self):
        import hashlib

        digest = hashlib.sha256(b"reviewed").hexdigest()

        def make_sysfs(root, *, product="Alienware x17 R1\n", bios="1.27.0\n",
                       usb_iface="3-4:1.0", hid_id="0003:0000187C:00000550",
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
            ({"usb_iface": "3-5:1.0"}, "USB interface"),
            ({"descriptor": b"tampered"}, "report descriptor"),
            ({"hid_id": "0003:0000187C:00009999"}, "Exactly one"),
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
            with patch.object(helper, "DESCRIPTOR_HASH", digest), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release="6.14.0-generic")):
                self.assertEqual(helper.find_device(root), node)

    def test_apply_frame_accepts_only_complete_reviewed_regions(self):
        power = ((0, (1, 2, 3)),)
        logo = ((1, (1, 2, 3)),)
        stadium = tuple((zone, (zone, 2, 3)) for zone in range(10, 20))
        self.assertEqual(helper._read_applied_colors(io.StringIO(
            json.dumps({"colors": [[0, 1, 2, 3]]}))), power)
        self.assertEqual(helper._read_applied_colors(io.StringIO(
            json.dumps({"colors": [[1, 1, 2, 3]]}))), logo)
        self.assertEqual(len(helper._read_applied_colors(io.StringIO(
            json.dumps({"colors": [[zone, zone, 2, 3]
                                    for zone in range(10, 20)]})))), 10)
        self.assertEqual(len(helper._read_applied_colors(io.StringIO(
            json.dumps({"colors": [[0, 1, 2, 3], [1, 1, 2, 3],
                                   *[[zone, zone, 2, 3] for zone in range(10, 20)]]})))), 12)
        for invalid in ({"colors": [[2, 1, 2, 3]]}, {"colors": [[1, -1, 2, 3]]}):
            with self.assertRaises(ValueError):
                helper._read_applied_colors(io.StringIO(json.dumps(invalid)))

        port = Mock()
        port.status.return_value = {"status_code": 0}
        port.set_applied_colors.return_value = [{}] * 13
        result = helper.apply_frame(port, stadium, monotonic=Mock(return_value=1))
        port.set_applied_colors.assert_called_once_with(stadium, 6)
        self.assertEqual(result["ack_count"], 13)
        self.assertFalse(result["color_verified"])

    def test_opened_node_wrong_identity_or_competitor_closes_without_write(self):
        with tempfile.TemporaryDirectory() as folder:
            node = Path(folder)/"hidraw2"
            node.mkdir()
            (node/"dev").write_text("240:2")
            meta = SimpleNamespace(st_mode=stat.S_IFCHR|0o600, st_uid=0,
                                   st_rdev=helper.os.makedev(240,2))
            for raw_identity, competitor in (((3,0x0d62,0x1234),False), ((3,0x187c,0x0550),True)):
                def info(fd, request, data, mutate):
                    data[:] = struct.pack("Ihh",*raw_identity)
                with patch.object(helper,"find_device",return_value=node), patch.object(helper.os,"open",return_value=123), patch.object(helper.os,"fstat",return_value=meta), patch.object(helper.os,"close") as close, patch.object(helper.fcntl,"ioctl",side_effect=info), patch.object(helper,"reject_competing_handles",side_effect=RuntimeError("busy") if competitor else None), patch.object(helper.os,"write") as write:
                    with self.assertRaises(RuntimeError):
                        helper.ChassisPort()
                    close.assert_called_once_with(123)
                    write.assert_not_called()

    def test_busy_lock_prevents_device_open(self):
        for kernel, cmd in (("7.0.0-38-generic", [helper.STREAM_COMMAND]),
                            ("7.0.0-44-generic", [helper.APPLY_COMMAND])):
            with patch.object(helper.os, "geteuid", return_value=0), \
                    patch.object(helper.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                    patch.object(helper, "protected_fd", return_value=123), \
                    patch.object(helper.os, "close"), \
                    patch.object(helper.fcntl, "flock", side_effect=BlockingIOError("busy")), \
                    patch.object(helper, "ChassisPort") as port, \
                    patch("builtins.print"):
                self.assertEqual(helper.main(cmd), 1)
                port.assert_not_called()

    def test_control_output_uses_exact_set_report_once(self):
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        report = helper.applied_packet(helper.CYAN, 1)
        with patch.object(helper.fcntl, "ioctl", return_value=34) as ioctl, \
                patch.object(helper.select, "select", return_value=([], [], [])), \
                patch.object(helper.os, "write") as write:
            result = port.send_control_output(report)
            ioctl.assert_called_once_with(123, 0xC022480B, bytearray(report), True)
            write.assert_not_called()
            self.assertEqual(result["host_output_bytes"], 34)
            self.assertFalse(result["color_verified"])

    def test_api4_packets_status_and_deadline_are_bounded(self):
        self.assertEqual(helper.control_packet(4)[:7], bytes((0, 3, 0x21, 0, 4, 0xff, 0xff)))
        self.assertEqual(helper.control_packet(1)[:7], bytes((0, 3, 0x21, 0, 1, 0xff, 0xff)))
        self.assertEqual(helper.control_packet(3)[:7], bytes((0, 3, 0x21, 0, 3, 0xff, 0xff)))
        with self.assertRaises(ValueError):
            helper.control_packet(2)
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        def status(fd, request, value, mutate):
            self.assertEqual(request, 0xC022480A)
            value[2] = 33
            return 34
        with patch.object(helper.fcntl, "ioctl", side_effect=status):
            self.assertEqual(port.status()["status_code"], 33)
        with patch.object(port, "send_control_output") as send, \
                patch.object(helper.time, "monotonic", return_value=5):
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                port.set_applied_colors(((1, helper.CYAN),), 5)
            send.assert_not_called()
        with patch.object(port, "send_control_output", return_value={}) as send, \
                patch.object(helper.time, "monotonic", return_value=1):
            port.set_applied_colors(((1, helper.CYAN),), 2)
            self.assertEqual([call.args[0] for call in send.call_args_list], [
                helper.control_packet(4), helper.control_packet(1),
                helper.applied_packet(helper.CYAN, 1), helper.control_packet(3)])

    def test_invalid_command_and_nonroot_never_open_hardware(self):
        with patch.object(helper, "ChassisPort") as port, \
                patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")):
            for args in ([], ["session"], ["raw"],
                         ["test-lid-cyan-3s-violet-fallback"],
                         [helper.APPLY_COMMAND, "extra"],
                         [helper.EFFECT_COMMAND, "extra"],
                         [helper.STREAM_COMMAND, "extra"]):
                self.assertEqual(helper.main(args), 64)
            port.assert_not_called()
        with patch.object(helper.os, "geteuid", return_value=1000), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")), \
                patch.object(helper, "ChassisPort") as port:
            self.assertEqual(helper.main([helper.APPLY_COMMAND]), 64)
            port.assert_not_called()

        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.fcntl, "flock"), \
                patch.object(helper.os, "close"), \
                patch.object(helper.sys, "stdin", io.StringIO('{"colors":[]}')), \
                patch.object(helper, "ChassisPort") as port, \
                patch("builtins.print"):
            self.assertEqual(helper.main([helper.APPLY_COMMAND]), 1)
            port.assert_not_called()

    def test_check_does_not_write_and_expired_preflight_aborts(self):
        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.os, "close"), \
                patch.object(helper.fcntl, "flock"), \
                patch.object(helper, "ChassisPort") as cls, \
                patch("builtins.print"):
            self.assertEqual(helper.main(["check"]), 0)
            cls.return_value.set_applied_colors.assert_not_called()
            cls.return_value.send_control_output.assert_not_called()
            with patch.object(helper.time, "monotonic", side_effect=[0, 11]):
                self.assertEqual(helper.main([helper.STREAM_COMMAND]), 1)
            cls.return_value.set_applied_colors.assert_not_called()
            cls.return_value.send_control_output.assert_not_called()

        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper.os, "uname", return_value=SimpleNamespace(release="7.0.0-44-generic")), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.os, "close"), \
                patch.object(helper.fcntl, "flock"), \
                patch.object(helper.sys, "stdin", io.StringIO('{"colors":[[1,1,2,3]]}')), \
                patch.object(helper, "ChassisPort") as cls, \
                patch.object(helper.time, "monotonic", side_effect=[0, 11]), \
                patch("builtins.print"):
            self.assertEqual(helper.main([helper.APPLY_COMMAND]), 1)
            cls.return_value.set_applied_colors.assert_not_called()
            cls.return_value.send_control_output.assert_not_called()

    def test_applied_packet_accepts_power_button_and_chassis_zones(self):
        applied = helper.applied_packet((10, 20, 30), zone=0)
        self.assertEqual(applied[:3], bytes((0, 3, 0x27)))
        self.assertEqual(applied[3:6], bytes((10, 20, 30)))
        self.assertEqual(applied[6:9], bytes((0, 1, 0)))
        self.assertEqual(applied[9:], bytes(25))
        for zone in (-1, 2, 9, 20, 255):
            with self.assertRaises(ValueError):
                helper.applied_packet(helper.RED, zone)

    def test_protected_lock_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"lock"
            path.symlink_to(Path(folder)/"other")
            with self.assertRaises(OSError):
                helper.protected_fd(path, helper.os.O_CREAT|helper.os.O_RDWR)

    def test_apply_effect_validates_payload_and_sends_packets(self):
        payload = {"effect": "breathing", "zone": 0, "color": [255, 0, 0], "tempo": 80}
        params = helper._read_applied_effect(io.StringIO(json.dumps(payload)))
        self.assertEqual(params["effect"], "breathing")
        self.assertEqual(params["zone"], 0)
        self.assertEqual(params["color"], (255, 0, 0))

        port = Mock()
        port.status.return_value = {"status_code": 0}
        port.set_effect_packets.return_value = [{}] * 5
        result = helper.apply_effect(port, params, monotonic=Mock(return_value=1))
        port.set_effect_packets.assert_called_once()
        self.assertEqual(result["ack_count"], 5)
        self.assertEqual(result["operation"], "chassis-apply-effect")
        self.assertEqual(result["zone"], 0)

        for invalid in ({"effect": "invalid", "zone": 0}, {"effect": "breathing", "zone": 99}, {"effect": "breathing", "zone": 0, "color": [-1, 0, 0]}):
            with self.assertRaises(ValueError):
                helper._read_applied_effect(io.StringIO(json.dumps(invalid)))

    def test_apply_effect_supports_rainbow_and_stadium_multi_zone(self):
        # Test "stadium" string identifier maps to tuple(range(10, 20))
        payload = {"effect": "rainbow", "zone": "stadium", "tempo": 100}
        params = helper._read_applied_effect(io.StringIO(json.dumps(payload)))
        self.assertEqual(params["effect"], "rainbow")
        self.assertEqual(params["zone"], tuple(range(10, 20)))

        port = Mock()
        port.status.return_value = {"status_code": 0}
        port.set_effect_packets.return_value = [{}] * 23
        result = helper.apply_effect(port, params, monotonic=Mock(return_value=1))
        port.set_effect_packets.assert_called_once()
        self.assertEqual(result["ack_count"], 23)
        self.assertEqual(result["operation"], "chassis-apply-effect")
        self.assertEqual(result["zone"], tuple(range(10, 20)))

    def test_effect_rejects_malformed_stadium_lists(self):
        for zone in ([], [10, 10], list(range(10, 19)), [*range(10, 20), 1], [11, *range(10, 20)]):
            with self.assertRaises(ValueError):
                helper._read_applied_effect(io.StringIO(json.dumps({"effect": "rainbow", "zone": zone})))


    def test_stream_chassis_frames_processes_lines_and_stops_cleanly(self):
        port = Mock()
        port.set_stream_frame.return_value = [{}] * 11
        port.set_applied_colors.return_value = [{}] * 15
        colors_payload = [[0, 10, 20, 30], [1, 40, 50, 60], *[[zone, zone, 10, 20] for zone in range(10, 20)]]
        valid_line = json.dumps({"colors": colors_payload})
        stream_input = io.StringIO(f"{valid_line}\n\ninvalid_json\n{valid_line}\nSTOP\n{valid_line}\n")
        emitted = Mock()
        result = helper.stream_frames(port, stream_input, monotonic=Mock(return_value=5), emit=emitted)
        emitted.assert_called_once_with({"event": "ready", "stream": "chassis"})
        self.assertEqual(result["frame_count"], 2)
        self.assertEqual(port.set_stream_frame.call_count, 2)
        self.assertEqual(result["error"], "")

    def test_stream_chassis_frames_rejects_invalid_regions_and_oversized_lines(self):
        port = Mock()
        invalid = json.dumps({"colors": [[0, 1, 2, 3], [0, 4, 5, 6]]})
        result = helper.stream_frames(port, io.StringIO(f"{invalid}\nSTOP\n"))
        self.assertEqual(result["frame_count"], 0)
        port.set_stream_frame.assert_not_called()
        result = helper.stream_frames(port, io.StringIO("x" * (helper.MAX_STREAM_LINE_BYTES + 1)))
        self.assertIn("too large", result["error"])

    def test_stream_chassis_frames_rejects_oversized_backlog_line_on_pipe(self):
        import os
        r_fd, w_fd = os.pipe()
        try:
            first = json.dumps({"colors": [[1, 1, 2, 3]]}).encode() + b"\n"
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
        result = helper.stream_frames(port, io.StringIO('{"colors":[[1,1,2,3]]}\n'))
        self.assertIn("device failed", result["error"])
        self.assertEqual(result["frame_count"], 0)

    def test_set_applied_colors_sends_all_stadium_and_chassis_zones_without_timeout(self):
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        all_chassis = [(0, (10, 20, 30)), (1, (40, 50, 60))] + [
            (z, (z, 10, 20)) for z in range(10, 20)
        ]
        with patch.object(port, "send_control_output", return_value={"host_output_bytes": 34}) as send, \
             patch.object(helper.time, "monotonic", return_value=1.0):
            acks = port.set_applied_colors(all_chassis, deadline=5.0)
            self.assertEqual(len(acks), 15)  # remove + new + 12 zones + finish
            self.assertEqual(send.call_count, 15)
            # 1st: remove (opcode 4)
            self.assertEqual(send.call_args_list[0].args[0][:7], helper.control_packet(4)[:7])
            # 2nd: new (opcode 1)
            self.assertEqual(send.call_args_list[1].args[0][:7], helper.control_packet(1)[:7])
            # Zones 10 through 19 must all be present
            sent_zones = [call.args[0][8] for call in send.call_args_list[2:14]]
            self.assertEqual(sent_zones, [0, 1, *range(10, 20)])
            # Last: finish/play (opcode 3)
            self.assertEqual(send.call_args_list[14].args[0][:7], helper.control_packet(3)[:7])

    def test_applied_packet_batches_multiple_zones(self):
        stadium_zones = tuple(range(10, 20))
        packet = helper.applied_packet((255, 128, 64), stadium_zones)
        self.assertEqual(len(packet), 34)
        self.assertEqual(packet[:3], bytes((0, 3, 0x27)))
        self.assertEqual(packet[3:6], bytes((255, 128, 64)))
        self.assertEqual(packet[6:8], bytes((0, 10)))  # count = 10
        self.assertEqual(packet[8:18], bytes(range(10, 20)))  # zones 10..19
        self.assertEqual(packet[18:], bytes(16))  # 16-byte zero padding

    def test_set_applied_colors_batches_identical_stadium_zones_into_single_report(self):
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        stadium_same_color = [(z, (255, 128, 64)) for z in range(10, 20)]
        with patch.object(port, "send_control_output", return_value={"host_output_bytes": 34}) as send, \
             patch.object(helper.time, "monotonic", return_value=1.0):
            acks = port.set_applied_colors(stadium_same_color, deadline=5.0)
            self.assertEqual(len(acks), 4)  # remove + new + 1 batch report (10 zones) + finish
            self.assertEqual(send.call_count, 4)
            # 1st: remove
            self.assertEqual(send.call_args_list[0].args[0][:7], helper.control_packet(4)[:7])
            # 2nd: new
            self.assertEqual(send.call_args_list[1].args[0][:7], helper.control_packet(1)[:7])
            # 3rd: batched stadium packet with all 10 zones
            batch_report = send.call_args_list[2].args[0]
            self.assertEqual(batch_report[:3], bytes((0, 3, 0x27)))
            self.assertEqual(batch_report[3:6], bytes((255, 128, 64)))
            self.assertEqual(batch_report[6:8], bytes((0, 10)))
            self.assertEqual(batch_report[8:18], bytes(range(10, 20)))
            # 4th: finish/play
            self.assertEqual(send.call_args_list[3].args[0][:7], helper.control_packet(3)[:7])

    def test_set_stream_frame_sends_color_packets_and_play_without_remove_or_new(self):
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        stadium_distinct = [(z, (z * 10, 50, 100)) for z in range(10, 20)]
        with patch.object(port, "send_control_output", return_value={"host_output_bytes": 34}) as send, \
             patch.object(helper.time, "monotonic", return_value=1.0):
            acks = port.set_stream_frame(stadium_distinct, deadline=5.0)
            self.assertEqual(len(acks), 11)  # 10 color reports + 1 finish/play report (no remove/new)
            self.assertEqual(send.call_count, 11)
            # Ensure none of the reports are remove (opcode 4) or new (opcode 1)
            for call in send.call_args_list[:10]:
                report = call.args[0]
                self.assertEqual(report[:3], bytes((0, 3, 0x27)))  # direct color packet
            # Last report must be finish/play (opcode 3)
            self.assertEqual(send.call_args_list[10].args[0][:7], helper.control_packet(3)[:7])

    def test_composite_effect_preserves_other_zones_in_single_volatile_session(self):
        payload = {
            "effects": [
                {"zone": 0, "effect": "pulse", "color": [0, 255, 128], "tempo": 60},
                {"zone": 1, "effect": "breathing", "color": [255, 0, 64], "tempo": 100},
                {"zone": "stadium", "effect": "rainbow", "tempo": 80},
            ],
            "static_colors": [],
            "effect": "rainbow",
        }
        params = helper._read_applied_effect(io.StringIO(json.dumps(payload)))
        self.assertTrue(params["composite"])
        self.assertEqual(params["zone"], [0, 1, *range(10, 20)])

        port = Mock()
        port.status.return_value = {"status_code": 0}
        port.set_effect_packets.side_effect = lambda pkts, _deadline: [{}] * len(pkts)
        result = helper.apply_effect(port, params, monotonic=Mock(return_value=1))
        self.assertEqual(result["ack_count"], 27)
        self.assertEqual(result["error"], "")

        # Overlapping static and animated zone is rejected before hardware open
        bad = dict(payload, static_colors=[[1, 10, 20, 30]])
        with self.assertRaises(ValueError):
            helper._read_applied_effect(io.StringIO(json.dumps(bad)))
