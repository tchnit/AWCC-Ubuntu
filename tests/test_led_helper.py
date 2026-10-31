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
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock",side_effect=BlockingIOError("busy")), patch.object(helper,"ChassisPort") as port, patch("builtins.print"):
            self.assertEqual(helper.main([helper.COMMAND]),1)
            port.assert_not_called()

    def test_trial_exact_two_colors_and_no_claim_of_restoration(self):
        port, sleep = Mock(), Mock()
        port.set_color.return_value = {"host_write_bytes":34}
        result = helper.trial(port, sleep)
        self.assertEqual([c.args[0] for c in port.set_color.call_args_list], [helper.CYAN, helper.VIOLET])
        sleep.assert_called_once_with(3)
        self.assertTrue(result["fallback_sent"])
        self.assertFalse(result["original_state_restored"])
        self.assertFalse(result["color_verified"])

    def test_control_output_trial_uses_only_fixed_colors_and_fallback(self):
        port, sleep = Mock(), Mock()
        port.set_color_control_output.return_value = {"host_output_bytes":34}
        result = helper.trial(port, sleep, set_color=port.set_color_control_output)
        self.assertEqual([c.args[0] for c in port.set_color_control_output.call_args_list],
                         [helper.CYAN, helper.VIOLET])
        port.set_color.assert_not_called()
        sleep.assert_called_once_with(3)
        self.assertTrue(result["fallback_sent"])
        self.assertFalse(result["color_verified"])

    def test_control_output_uses_exact_set_report_once(self):
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        with patch.object(helper.fcntl,"ioctl",return_value=34) as ioctl, patch.object(helper.select,"select",return_value=([],[],[])), patch.object(helper.os,"write") as write:
            result = port.set_color_control_output(helper.CYAN)
            ioctl.assert_called_once_with(123,0xC022480B,bytearray(helper.packet(helper.CYAN)),True)
            write.assert_not_called()
            self.assertEqual(result["host_output_bytes"],34)
            self.assertFalse(result["color_verified"])
        with self.assertRaises(ValueError):
            port.set_color_control_output((255,0,0))

    def test_api4_session_uses_status_and_exact_upstream_sequence_twice(self):
        port, sleep = Mock(), Mock()
        port.status.return_value = {"status_code": 33}
        port.set_session_color.return_value = [{"host_output_bytes": 34}] * 4
        result = helper.api4_session_trial(port, sleep, monotonic=Mock(side_effect=[1, 2]))
        port.status.assert_called_once_with()
        self.assertEqual([call.args[0] for call in port.set_session_color.call_args_list],
                         [helper.CYAN, helper.VIOLET])
        self.assertEqual([call.args[1] for call in port.set_session_color.call_args_list], [4, 5])
        sleep.assert_called_once_with(3)
        self.assertTrue(result["fallback_sent"])
        self.assertFalse(result["color_verified"])
        self.assertFalse(result["original_state_restored"])

    def test_api4_packets_status_and_deadline_are_bounded(self):
        self.assertEqual(helper.control_packet(4)[:7], bytes((0,3,0x21,0,4,0xff,0xff)))
        self.assertEqual(helper.control_packet(1)[:7], bytes((0,3,0x21,0,1,0xff,0xff)))
        self.assertEqual(helper.control_packet(3)[:7], bytes((0,3,0x21,0,3,0xff,0xff)))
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
        with patch.object(port, "send_control_output") as send, patch.object(helper.time, "monotonic", return_value=5):
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                port.set_session_color(helper.CYAN, 5)
            send.assert_not_called()
        with patch.object(port, "send_control_output", return_value={}) as send, patch.object(helper.time, "monotonic", return_value=1):
            port.set_session_color(helper.CYAN, 2)
            self.assertEqual([call.args[0] for call in send.call_args_list], [
                helper.control_packet(4), helper.control_packet(1),
                helper.packet(helper.CYAN), helper.control_packet(3)])

    def test_fixed_logo_morph_packets_are_volatile_and_exact(self):
        reports = helper.logo_morph_packets()
        self.assertEqual(len(reports), 5)
        self.assertTrue(all(len(report) == 34 for report in reports))
        self.assertEqual(reports[2][:7], bytes.fromhex("00 03 23 01 00 01 01"))
        self.assertEqual(
            reports[3][:19],
            bytes.fromhex("00 03 24 02 07 cf 00 64 ff 00 00 02 07 cf 00 64 00 00 ff"),
        )
        controls = tuple(report[4] for report in reports if report[2] == 0x21)
        self.assertEqual(controls, (4, 1, 3))
        self.assertTrue({2, 5, 6, 7}.isdisjoint(controls))

    def test_fixed_power_morph_packets_are_volatile_and_exact_for_zone_zero(self):
        reports = helper.power_morph_packets()
        self.assertEqual(len(reports), 5)
        self.assertTrue(all(len(report) == 34 for report in reports))
        self.assertEqual(reports[2][:7], bytes.fromhex("00 03 23 01 00 01 00"))
        self.assertEqual(
            reports[3][:19],
            bytes.fromhex("00 03 24 02 07 cf 00 64 ff 00 00 02 07 cf 00 64 00 00 ff"),
        )
        controls = tuple(report[4] for report in reports if report[2] == 0x21)
        self.assertEqual(controls, (4, 1, 3))
        self.assertTrue({2, 5, 6, 7}.isdisjoint(controls))

    def test_fixed_logo_red_green_morph_packets_are_volatile_and_exact(self):
        reports = helper.logo_red_green_morph_packets()
        self.assertEqual(len(reports), 5)
        self.assertTrue(all(len(report) == 34 for report in reports))
        self.assertEqual(reports[2][:7], bytes.fromhex("00 03 23 01 00 01 01"))
        self.assertEqual(
            reports[3][:19],
            bytes.fromhex("00 03 24 02 07 cf 00 64 ff 00 00 02 07 cf 00 64 00 ff 00"),
        )
        controls = tuple(report[4] for report in reports if report[2] == 0x21)
        self.assertEqual(controls, (4, 1, 3))
        self.assertTrue({2, 5, 6, 7}.isdisjoint(controls))

    def test_fixed_power_red_green_morph_packets_are_volatile_and_exact(self):
        reports = helper.power_red_green_morph_packets()
        self.assertEqual(len(reports), 5)
        self.assertTrue(all(len(report) == 34 for report in reports))
        self.assertEqual(reports[2][:7], bytes.fromhex("00 03 23 01 00 01 00"))
        self.assertEqual(
            reports[3][:19],
            bytes.fromhex("00 03 24 02 07 cf 00 64 ff 00 00 02 07 cf 00 64 00 ff 00"),
        )
        controls = tuple(report[4] for report in reports if report[2] == 0x21)
        self.assertEqual(controls, (4, 1, 3))
        self.assertTrue({2, 5, 6, 7}.isdisjoint(controls))

    def test_logo_morph_trial_sends_five_reports_once_without_recovery(self):
        port = Mock()
        port.status.return_value = {"status_code": 33}
        port.set_logo_morph.return_value = [{}] * 5
        result = helper.api4_logo_morph_trial(port, monotonic=Mock(return_value=1))
        port.set_logo_morph.assert_called_once_with(6)
        self.assertEqual(result["ack_count"], 5)
        self.assertFalse(result["effect_verified"])
        self.assertFalse(result["recovery_requested"])
        self.assertFalse(result["persistence_requested"])

        port.reset_mock()
        port.status.return_value = {"status_code": 34}
        result = helper.api4_logo_morph_trial(port)
        self.assertIn("busy", result["error"])
        port.set_logo_morph.assert_not_called()

    def test_power_morph_trial_sends_five_reports_once_without_recovery(self):
        port = Mock()
        port.status.return_value = {"status_code": 33}
        port.set_power_morph.return_value = [{}] * 5
        result = helper.api4_power_morph_trial(port, monotonic=Mock(return_value=1))
        port.set_power_morph.assert_called_once_with(6)
        self.assertEqual(result["operation"], "led-api4-power-red-blue-morph")
        self.assertEqual(result["target"], 0)
        self.assertEqual(result["ack_count"], 5)
        self.assertFalse(result["effect_verified"])
        self.assertFalse(result["recovery_requested"])
        self.assertFalse(result["persistence_requested"])

        port.reset_mock()
        port.status.return_value = {"status_code": 34}
        result = helper.api4_power_morph_trial(port)
        self.assertIn("busy", result["error"])
        port.set_power_morph.assert_not_called()

    def test_logo_red_green_morph_trial_sends_five_reports_once_without_recovery(self):
        port = Mock()
        port.status.return_value = {"status_code": 33}
        port.set_logo_red_green_morph.return_value = [{}] * 5
        result = helper.api4_logo_red_green_morph_trial(port, monotonic=Mock(return_value=1))
        port.set_logo_red_green_morph.assert_called_once_with(6)
        self.assertEqual(result["operation"], "led-api4-logo-red-green-morph")
        self.assertEqual(result["target"], 1)
        self.assertEqual(result["ack_count"], 5)
        self.assertFalse(result["effect_verified"])
        self.assertFalse(result["recovery_requested"])
        self.assertFalse(result["persistence_requested"])

        port.reset_mock()
        port.status.return_value = {"status_code": 34}
        result = helper.api4_logo_red_green_morph_trial(port)
        self.assertIn("busy", result["error"])
        port.set_logo_red_green_morph.assert_not_called()

    def test_power_red_green_morph_trial_sends_five_reports_once_without_recovery(self):
        port = Mock()
        port.status.return_value = {"status_code": 33}
        port.set_power_red_green_morph.return_value = [{}] * 5
        result = helper.api4_power_red_green_morph_trial(port, monotonic=Mock(return_value=1))
        port.set_power_red_green_morph.assert_called_once_with(6)
        self.assertEqual(result["operation"], "led-api4-power-red-green-morph")
        self.assertEqual(result["target"], 0)
        self.assertEqual(result["ack_count"], 5)
        self.assertFalse(result["effect_verified"])
        self.assertFalse(result["recovery_requested"])
        self.assertFalse(result["persistence_requested"])

        port.reset_mock()
        port.status.return_value = {"status_code": 34}
        result = helper.api4_power_red_green_morph_trial(port)
        self.assertIn("busy", result["error"])
        port.set_power_red_green_morph.assert_not_called()

    def test_api4_busy_status_never_writes_and_failure_still_falls_back(self):
        port = Mock()
        port.status.return_value = {"status_code": 34}
        result = helper.api4_session_trial(port)
        self.assertIn("busy", result["error"])
        port.set_session_color.assert_not_called()
        port.status.return_value = {"status_code": 33}
        port.set_session_color.side_effect = [OSError("cyan failed"), []]
        result = helper.api4_session_trial(port, Mock(), monotonic=Mock(side_effect=[1, 2]))
        self.assertTrue(result["fallback_sent"])
        self.assertEqual(port.set_session_color.call_count, 2)

    def test_api4_rgb_trial_is_fixed_order_and_always_finishes_with_violet(self):
        port, sleep = Mock(), Mock()
        port.status.return_value = {"status_code": 33}
        port.set_session_color.return_value = [{"host_output_bytes": 34}] * 4
        result = helper.api4_rgb_trial(port, sleep, monotonic=Mock(side_effect=[1, 2, 3, 4]))
        self.assertEqual([call.args[0] for call in port.set_session_color.call_args_list],
                         [helper.RED, helper.GREEN, helper.BLUE, helper.VIOLET])
        self.assertEqual(sleep.call_args_list, [unittest.mock.call(2)] * 3)
        self.assertEqual([phase["name"] for phase in result["phases"]],
                         ["red", "green", "blue"])
        self.assertTrue(result["fallback_sent"])
        self.assertFalse(result["color_verified"])

    def test_api4_rgb_failure_stops_next_color_but_preserves_fallback(self):
        port = Mock()
        port.status.return_value = {"status_code": 33}
        port.set_session_color.side_effect = [[], OSError("green failed"), []]
        result = helper.api4_rgb_trial(port, Mock(), monotonic=Mock(side_effect=[1, 2, 3]))
        self.assertEqual([call.args[0] for call in port.set_session_color.call_args_list],
                         [helper.RED, helper.GREEN, helper.VIOLET])
        self.assertTrue(result["fallback_sent"])
        self.assertIn("green failed", result["error"])

    def test_api4_stadium_sweep_is_exactly_zones_10_through_19_then_logo_fallback(self):
        port, sleep = Mock(), Mock()
        port.status.return_value = {"status_code": 33}
        port.set_session_color.return_value = [{"host_output_bytes": 34}] * 4
        result = helper.api4_stadium_trial(
            port, sleep, monotonic=Mock(side_effect=range(1, 12)))
        self.assertEqual(
            [(call.args[0], call.args[2]) for call in port.set_session_color.call_args_list],
            [(helper.RED, zone) for zone in range(10, 20)] + [(helper.VIOLET, 1)])
        self.assertEqual(sleep.call_args_list, [unittest.mock.call(2)] * 10)
        self.assertEqual([phase["zone"] for phase in result["phases"]], list(range(10, 20)))
        self.assertTrue(result["fallback_sent"])

    def test_packet_rejects_unreviewed_zone(self):
        self.assertEqual(helper.packet(helper.RED, 0)[8], 0)
        self.assertEqual(helper.packet(helper.RED, 10)[8], 10)
        self.assertEqual(helper.packet(helper.RED, 19)[8], 19)
        for zone in (-1, 2, 9, 20, 255):
            with self.assertRaises(ValueError):
                helper.packet(helper.RED, zone)

    def test_stadium_palette_is_fixed_and_sent_in_one_session(self):
        port = Mock()
        port.status.return_value = {"status_code": 33}
        port.set_session_colors.return_value = [{}] * 13
        result = helper.api4_stadium_palette_trial(port, monotonic=Mock(return_value=1))
        port.set_session_colors.assert_called_once_with(helper.STADIUM_PALETTE, 6)
        port.set_session_color.assert_not_called()
        self.assertTrue(result["palette_sent"])
        self.assertFalse(result["fallback_sent"])
        self.assertEqual([item[0] for item in helper.STADIUM_PALETTE], list(range(10, 20)))
        self.assertEqual(len(set(item[1] for item in helper.STADIUM_PALETTE)), 10)

    def test_stadium_palette_failure_uses_logo_fallback(self):
        port = Mock()
        port.status.return_value = {"status_code": 33}
        port.set_session_colors.side_effect = OSError("palette failed")
        port.set_session_color.return_value = []
        result = helper.api4_stadium_palette_trial(
            port, monotonic=Mock(side_effect=[1, 2]))
        port.set_session_color.assert_called_once_with(helper.VIOLET, 5, 1)
        self.assertFalse(result["palette_sent"])
        self.assertTrue(result["fallback_sent"])
        self.assertIn("palette failed", result["error"])

    def test_multi_color_session_has_one_lifecycle_and_ten_color_packets(self):
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        with patch.object(port, "send_control_output", return_value={}) as send, patch.object(helper.time, "monotonic", return_value=1):
            port.set_session_colors(helper.STADIUM_PALETTE, 2)
        self.assertEqual([call.args[0] for call in send.call_args_list],
                         [helper.control_packet(4), helper.control_packet(1)] +
                         [helper.packet(rgb, zone) for zone, rgb in helper.STADIUM_PALETTE] +
                         [helper.control_packet(3)])

    def test_control_output_command_dispatch_preserves_preflight(self):
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort") as cls, patch.object(helper,"trial",return_value={"error":""}) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.CONTROL_OUTPUT_COMMAND]),0)
            self.assertEqual(trial.call_args.kwargs["set_color"],cls.return_value.set_color_control_output)
            cls.return_value.set_color.assert_not_called()
            self.assertEqual(helper.main(["check"]),0)
            self.assertEqual(trial.call_count,1)

    def test_api4_command_dispatches_only_fixed_session_trial(self):
        result = {"error": ""}
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort"), patch.object(helper,"api4_session_trial",return_value=result) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.SESSION_COMMAND]), 0)
            trial.assert_called_once()
            self.assertEqual(result["transport"], "api4-control-session")

    def test_stadium_command_dispatches_only_fixed_sweep(self):
        result = {"error": ""}
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort"), patch.object(helper,"api4_stadium_trial",return_value=result) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.STADIUM_COMMAND]), 0)
            trial.assert_called_once()
            self.assertEqual(result["transport"], "api4-control-session")

    def test_palette_command_dispatches_only_fixed_palette(self):
        result = {"error": ""}
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort"), patch.object(helper,"api4_stadium_palette_trial",return_value=result) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.STADIUM_PALETTE_COMMAND]), 0)
            trial.assert_called_once()
            self.assertEqual(result["transport"], "api4-control-session")

    def test_logo_morph_command_dispatches_only_fixed_trial(self):
        result = {"error": ""}
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort"), patch.object(helper,"api4_logo_morph_trial",return_value=result) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.LOGO_MORPH_COMMAND]), 0)
            trial.assert_called_once()
            self.assertEqual(result["transport"], "api4-control-session")

    def test_power_morph_command_dispatches_only_fixed_trial(self):
        result = {"error": ""}
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort"), patch.object(helper,"api4_power_morph_trial",return_value=result) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.POWER_MORPH_COMMAND]), 0)
            trial.assert_called_once()
            self.assertEqual(result["transport"], "api4-control-session")

    def test_logo_red_green_morph_command_dispatches_only_fixed_trial(self):
        result = {"error": ""}
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort"), patch.object(helper,"api4_logo_red_green_morph_trial",return_value=result) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.LOGO_RED_GREEN_MORPH_COMMAND]), 0)
            trial.assert_called_once()
            self.assertEqual(result["transport"], "api4-control-session")

    def test_power_red_green_morph_command_dispatches_only_fixed_trial(self):
        result = {"error": ""}
        with patch.object(helper.os,"geteuid",return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort"), patch.object(helper,"api4_power_red_green_morph_trial",return_value=result) as trial, patch.object(helper.signal,"signal"), patch("builtins.print"):
            self.assertEqual(helper.main([helper.POWER_RED_GREEN_MORPH_COMMAND]), 0)
            trial.assert_called_once()
            self.assertEqual(result["transport"], "api4-control-session")

    def test_initial_failure_interrupt_and_broken_log_still_attempt_fallback(self):
        for failure in (OSError("write failed"), KeyboardInterrupt()):
            port = Mock()
            port.set_color.side_effect = [failure, {}]
            result = helper.trial(port, Mock(), Mock(side_effect=BrokenPipeError()))
            self.assertTrue(result["fallback_sent"])
            self.assertEqual(port.set_color.call_count, 2)
        port = Mock()
        result = helper.trial(port, Mock(side_effect=RuntimeError("signal")))
        self.assertTrue(result["fallback_sent"])

    def test_fallback_failure_is_reported_not_retried(self):
        port = Mock()
        port.set_color.side_effect = [{}, OSError("disconnected")]
        result = helper.trial(port, Mock())
        self.assertFalse(result["fallback_sent"])
        self.assertIn("Fallback failed", result["error"])
        self.assertEqual(port.set_color.call_count, 2)

    def test_invalid_command_and_nonroot_never_open_hardware(self):
        with patch.object(helper, "ChassisPort") as port, patch.object(helper.os, "geteuid", return_value=0):
            for args in ([], ["session"], ["raw"], [helper.COMMAND,"extra"],
                         [helper.CONTROL_OUTPUT_COMMAND,"extra"], [helper.SESSION_COMMAND,"extra"],
                         [helper.POWER_COMMAND,"extra"],
                         [helper.RGB_COMMAND,"extra"], [helper.STADIUM_COMMAND,"extra"],
                         [helper.STADIUM_PALETTE_COMMAND,"extra"],
                         [helper.LOGO_MORPH_COMMAND,"extra"],
                         [helper.POWER_MORPH_COMMAND,"extra"],
                         [helper.LOGO_RED_GREEN_MORPH_COMMAND,"extra"],
                         [helper.POWER_RED_GREEN_MORPH_COMMAND,"extra"],
                         [helper.EFFECT_COMMAND,"extra"],
                         [helper.STREAM_COMMAND,"extra"]):
                self.assertEqual(helper.main(args), 64)
            port.assert_not_called()
        with patch.object(helper.os, "geteuid", return_value=1000), patch.object(helper, "ChassisPort") as port:
            self.assertEqual(helper.main([helper.COMMAND]), 64)
            port.assert_not_called()

        with patch.object(helper.os, "geteuid", return_value=0), \
                patch.object(helper, "protected_fd", return_value=123), \
                patch.object(helper.fcntl, "flock"), \
                patch.object(helper.os, "close"), \
                patch.object(helper.sys, "stdin", io.StringIO('{"colors":[]}')), \
                patch.object(helper, "ChassisPort") as port, \
                patch("builtins.print"):
            self.assertEqual(helper.main([helper.APPLY_COMMAND]), 1)
            port.assert_not_called()

    def test_check_does_not_write_and_expired_preflight_aborts(self):
        with patch.object(helper.os, "geteuid", return_value=0), patch.object(helper,"protected_fd",return_value=123), patch.object(helper.os,"close"), patch.object(helper.fcntl,"flock"), patch.object(helper,"ChassisPort") as cls, patch("builtins.print"):
            self.assertEqual(helper.main(["check"]), 0)
            cls.return_value.set_color.assert_not_called()
            with patch.object(helper.time,"monotonic",side_effect=[0,11]):
                self.assertEqual(helper.main([helper.COMMAND]),1)
            cls.return_value.set_color.assert_not_called()

    def test_exact_packet_and_no_arbitrary_colors(self):
        for color in (helper.CYAN, helper.VIOLET):
            value = helper.packet(color)
            self.assertEqual(value[:3], bytes((0,3,0x27)))
            self.assertEqual(value[6:9], bytes((0,1,1)))
            self.assertEqual(value[9:], bytes(25))
        with self.assertRaises(ValueError):
            helper.packet((255,0,0))

    def test_packet_accepts_power_button_zone_0(self):
        packet = helper.packet(helper.CYAN, zone=0)
        self.assertEqual(packet[:3], bytes((0, 3, 0x27)))
        self.assertEqual(packet[3:6], bytes(helper.CYAN))
        self.assertEqual(packet[6:9], bytes((0, 1, 0)))
        self.assertEqual(packet[9:], bytes(25))

        applied = helper.applied_packet((10, 20, 30), zone=0)
        self.assertEqual(applied[:3], bytes((0, 3, 0x27)))
        self.assertEqual(applied[3:6], bytes((10, 20, 30)))
        self.assertEqual(applied[6:9], bytes((0, 1, 0)))
        self.assertEqual(applied[9:], bytes(25))

    def test_api4_power_trial_sends_cyan_and_attempts_violet_fallback(self):
        port = Mock()
        port.status.return_value = {"status_code": 0}
        port.set_session_color.side_effect = [[{}], [{}]]
        sleep = Mock()
        events = []
        result = helper.api4_power_trial(port, sleep=sleep, emit=events.append)
        self.assertEqual(result["operation"], "led-api4-power-button-trial")
        self.assertEqual(result["target_candidate"], 0)
        self.assertFalse(result["color_verified"])
        self.assertTrue(result["fallback_sent"])
        self.assertEqual(port.set_session_color.call_count, 2)
        # First call is cyan for zone 0
        self.assertEqual(port.set_session_color.call_args_list[0].args[0], helper.CYAN)
        self.assertEqual(port.set_session_color.call_args_list[0].kwargs["zone"], 0)
        sleep.assert_called_once_with(3)
        # Second call is violet fallback for zone 0
        self.assertEqual(port.set_session_color.call_args_list[1].args[0], helper.VIOLET)
        self.assertEqual(port.set_session_color.call_args_list[1].kwargs["zone"], 0)
        self.assertEqual([e["event"] for e in events],
                         ["cyan-power-session-attempt", "violet-power-fallback-attempt"])

    def test_write_short_does_not_retry(self):
        port = object.__new__(helper.ChassisPort)
        port.fd = 123
        with patch.object(helper.os,"write",return_value=10) as write:
            with self.assertRaises(RuntimeError):
                port.set_color(helper.CYAN)
            write.assert_called_once()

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


    def test_stream_chassis_frames_processes_lines_and_stops_cleanly(self):
        port = Mock()
        port.set_stream_frame.return_value = [{}] * 11
        port.set_applied_colors.return_value = [{}] * 15
        colors_payload = [[0, 10, 20, 30], [1, 40, 50, 60], *[[zone, zone, 10, 20] for zone in range(10, 20)]]
        valid_line = json.dumps({"colors": colors_payload})
        stream_input = io.StringIO(f"{valid_line}\n\ninvalid_json\n{valid_line}\nSTOP\n{valid_line}\n")
        result = helper.stream_frames(port, stream_input, monotonic=Mock(return_value=5))
        self.assertEqual(result["frame_count"], 2)
        self.assertEqual(port.set_stream_frame.call_count, 2)
        self.assertEqual(result["error"], "")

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
