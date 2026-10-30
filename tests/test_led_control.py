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

        power = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0],
            "ack_count": 4, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, power, "").ok)


if __name__ == "__main__":
    unittest.main()
