import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / "research/led_packet_draft.py"
SPEC = importlib.util.spec_from_file_location("led_packet_draft", PATH)
DRAFT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRAFT)


class LedPacketDraftTests(unittest.TestCase):
    def test_golden_direct_packet_matches_both_reference_encoders(self):
        with patch("builtins.open", side_effect=AssertionError("offline only")), patch(
            "os.open", side_effect=AssertionError("no device open")
        ), patch("subprocess.Popen", side_effect=AssertionError("no processes")):
            packet = DRAFT.static_color_packet(10, (0x12, 0x23, 0x34))
        self.assertEqual(packet, bytes.fromhex("00 03 27 12 23 34 00 01 0a") + bytes(25))

    def test_all_candidates_have_one_zone_and_no_control_save_or_reset_opcode(self):
        self.assertEqual(DRAFT.CANDIDATE_ZONES, (1, *range(10, 20)))
        for zone in DRAFT.CANDIDATE_ZONES:
            for rgb in ((0, 0, 0), (255, 255, 255), (255, 0, 1)):
                packet = DRAFT.static_color_packet(zone, rgb)
                self.assertEqual(len(packet), 34)
                self.assertEqual(packet[:3], bytes((0, 3, 0x27)))
                self.assertEqual(packet[3:6], bytes(rgb))
                self.assertEqual(packet[6:9], bytes((0, 1, zone)))
                self.assertEqual(packet[9:], bytes(25))

    def test_rejects_power_touchpad_unknown_and_noninteger_zones(self):
        for zone in (0, *range(2, 10), -1, 20, 255, True, 1.0, "10", None):
            with self.subTest(zone=zone), self.assertRaises(ValueError):
                DRAFT.static_color_packet(zone, (0, 0, 0))

    def test_rejects_invalid_rgb_without_truncation_or_coercion(self):
        for rgb in (None, "red", (), (0, 0), (0, 0, 0, 0), (-1, 0, 0),
                    (256, 0, 0), (True, 0, 0), (1.5, 0, 0), ("1", 0, 0)):
            with self.subTest(rgb=rgb), self.assertRaises(ValueError):
                DRAFT.static_color_packet(1, rgb)

    def test_fixed_volatile_logo_morph_matches_reviewed_api_v4_bytes(self):
        with patch("builtins.open", side_effect=AssertionError("offline only")), patch(
            "os.open", side_effect=AssertionError("no device open")
        ), patch("subprocess.Popen", side_effect=AssertionError("no processes")):
            reports = DRAFT.volatile_logo_morph_packets()

        self.assertEqual(len(reports), 5)
        self.assertTrue(all(len(report) == 34 for report in reports))
        self.assertEqual(reports[0][:7], bytes.fromhex("00 03 21 00 04 ff ff"))
        self.assertEqual(reports[1][:7], bytes.fromhex("00 03 21 00 01 ff ff"))
        self.assertEqual(reports[2][:7], bytes.fromhex("00 03 23 01 00 01 01"))
        self.assertEqual(
            reports[3][:19],
            bytes.fromhex("00 03 24 02 07 cf 00 64 ff 00 00 02 07 cf 00 64 00 00 ff"),
        )
        self.assertEqual(reports[4][:7], bytes.fromhex("00 03 21 00 03 ff ff"))

        control_types = tuple(report[4] for report in reports if report[2] == 0x21)
        self.assertEqual(control_types, (4, 1, 3))
        self.assertTrue({2, 5, 6, 7}.isdisjoint(control_types))

    def test_fixed_volatile_power_morph_matches_reviewed_api_v4_bytes_for_zone_zero(self):
        with patch("builtins.open", side_effect=AssertionError("offline only")), patch(
            "os.open", side_effect=AssertionError("no device open")
        ), patch("subprocess.Popen", side_effect=AssertionError("no processes")):
            reports = DRAFT.volatile_power_morph_packets()

        self.assertEqual(len(reports), 5)
        self.assertTrue(all(len(report) == 34 for report in reports))
        self.assertEqual(reports[0][:7], bytes.fromhex("00 03 21 00 04 ff ff"))
        self.assertEqual(reports[1][:7], bytes.fromhex("00 03 21 00 01 ff ff"))
        self.assertEqual(reports[2][:7], bytes.fromhex("00 03 23 01 00 01 00"))
        self.assertEqual(
            reports[3][:19],
            bytes.fromhex("00 03 24 02 07 cf 00 64 ff 00 00 02 07 cf 00 64 00 00 ff"),
        )
        self.assertEqual(reports[4][:7], bytes.fromhex("00 03 21 00 03 ff ff"))
