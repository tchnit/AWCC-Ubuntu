import json
import unittest

from awcc_linux.led_control import LedControlClient
from awcc_linux.keyboard_led_helper import VERIFIED_IDS


class LedControlClientTests(unittest.TestCase):
    def test_parse_result_requires_exact_transport_and_ack_count(self):
        keyboard = json.dumps({
            "operation": "babc-keyboard-apply-frame", "zones": list(VERIFIED_IDS),
            "ack_count": 12, "color_verified": False, "error": "",
            "transport": "api5-feature-report",
        })
        self.assertTrue(LedControlClient.parse_result("keyboard", 0, keyboard, "").ok)
        wrong = json.loads(keyboard)
        wrong["ack_count"] = 11
        self.assertFalse(LedControlClient.parse_result(
            "keyboard", 0, json.dumps(wrong), "").ok)

        chassis = json.dumps({
            "operation": "chassis-apply-frame", "zones": list(range(10, 20)),
            "ack_count": 13, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, chassis, "").ok)
        chassis_batched = json.dumps({
            "operation": "chassis-apply-frame", "zones": list(range(10, 20)),
            "ack_count": 4, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, chassis_batched, "").ok)

        power = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0],
            "ack_count": 4, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, power, "").ok)

        all_chassis = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0, 1, *range(10, 20)],
            "ack_count": 15, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, all_chassis, "").ok)
        all_chassis_batched = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0, 1, *range(10, 20)],
            "ack_count": 6, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, all_chassis_batched, "").ok)

        effect = json.dumps({
            "operation": "chassis-apply-effect", "zone": 0, "effect": "breathing",
            "ack_count": 5, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, effect, "").ok)
        wrong_eff = json.loads(effect)
        wrong_eff["ack_count"] = 4
        self.assertFalse(LedControlClient.parse_result("chassis", 0, json.dumps(wrong_eff), "").ok)

    def test_keyboard_stream_session_lifecycle(self):
        from unittest.mock import Mock, patch
        from awcc_linux.led_control import KeyboardStreamSession

        session = KeyboardStreamSession(helper_path="/fake/helper")
        self.assertFalse(session.is_active())

        fake_proc = Mock()
        fake_proc.poll.return_value = None
        fake_proc.stdin = Mock()

        with patch("subprocess.Popen", return_value=fake_proc) as mock_popen:
            self.assertTrue(session.start())
            mock_popen.assert_called_once_with(
                ["pkexec", "/fake/helper", "stream-babc-frames"],
                stdin=-1, stdout=-1, stderr=-1, text=True, bufsize=1, start_new_session=True,
            )
            self.assertTrue(session.is_active())

            # Send valid frame
            self.assertTrue(session.send_frame([[0, 255, 0, 0]]))
            fake_proc.stdin.write.assert_called_once()
            fake_proc.stdin.flush.assert_called_once()

            # Stop session
            session.stop()
            self.assertFalse(session.is_active())

    def test_chassis_stream_session_lifecycle(self):
        from unittest.mock import Mock, patch
        from awcc_linux.led_control import ChassisStreamSession

        session = ChassisStreamSession(helper_path="/fake/helper")
        self.assertFalse(session.is_active())

        fake_proc = Mock()
        fake_proc.poll.return_value = None
        fake_proc.stdin = Mock()

        with patch("subprocess.Popen", return_value=fake_proc) as mock_popen:
            self.assertTrue(session.start())
            mock_popen.assert_called_once_with(
                ["pkexec", "/fake/helper", "stream-chassis-frames"],
                stdin=-1, stdout=-1, stderr=-1, text=True, bufsize=1, start_new_session=True,
            )
            self.assertTrue(session.is_active())

            # Send valid frame
            self.assertTrue(session.send_frame([[1, 255, 0, 0]]))
            fake_proc.stdin.write.assert_called_once()
            fake_proc.stdin.flush.assert_called_once()

            # Stop session
            session.stop()
            self.assertFalse(session.is_active())

    def test_request_effect_supports_keyboard_via_frame_dispatch(self):
        from unittest.mock import Mock, patch
        client = LedControlClient()
        client.request = Mock(return_value=True)

        # Calling request_effect with zone="keyboard" routes to client.request("keyboard", colors)
        res = client.request_effect("keyboard", "breathing", (128, 0, 255))
        self.assertTrue(res)
        client.request.assert_called_once()
        target, colors, _cb = client.request.call_args[0]
        self.assertEqual(target, "keyboard")
        self.assertEqual(len(colors), len(VERIFIED_IDS))
        self.assertEqual(colors[0], [VERIFIED_IDS[0], 128, 0, 255])


if __name__ == "__main__":
    unittest.main()
