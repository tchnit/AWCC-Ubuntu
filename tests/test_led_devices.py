from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from awcc_linux.led_devices import inventory


class LedInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "class/hidraw").mkdir(parents=True)

    def device(self, name, identity, descriptor=b"\x06\x00\xff"):
        path = self.root / "class/hidraw" / name / "device"
        path.mkdir(parents=True)
        (path / "uevent").write_text(f"HID_ID={identity}\nHID_NAME=test device\n")
        (path / "report_descriptor").write_bytes(descriptor)
        return path

    def test_known_devices_only_without_opening_hid_or_process(self):
        self.device("hidraw2", "0003:0000187C:00000550")
        self.device("hidraw6", "0003:00000D62:0000BABC")
        self.device("hidraw3", "0003:0000249A:00005C2F")
        self.device("hidraw4", "0005:0000187C:00000550")
        self.device("hidraw5", "malformed")
        with patch("os.open", side_effect=AssertionError("must not open device")), patch(
            "subprocess.Popen", side_effect=AssertionError("must not spawn probe")
        ):
            result = inventory(self.root)
        self.assertEqual([item["usb_id"] for item in result["devices"]], ["187c:0550", "0d62:babc"])
        self.assertEqual(result["errors"], [])
        self.assertFalse(result["hardware_writes"])
        self.assertFalse(result["mapping_verified"])
        self.assertEqual(result["devices"][0]["descriptor_bytes"], 3)
        self.assertEqual(len(result["devices"][0]["descriptor_sha256"]), 64)

    def test_missing_or_oversized_descriptor_preserves_identity_but_reports_error(self):
        path = self.device("hidraw2", "0003:0000187C:00000550")
        (path / "report_descriptor").unlink()
        self.device("hidraw6", "0003:00000D62:0000BABC", b"x" * 4097)
        result = inventory(self.root)
        self.assertEqual(len(result["devices"]), 2)
        self.assertEqual(len(result["errors"]), 2)
        self.assertTrue(all(item["descriptor_bytes"] is None for item in result["devices"]))

    def test_missing_class_and_disappearing_node_are_explicit(self):
        self.assertEqual(len(inventory(self.root / "missing")["errors"]), 1)
        (self.root / "class/hidraw/hidraw2").mkdir()
        result = inventory(self.root)
        self.assertEqual(result["devices"], [])
        self.assertEqual(len(result["errors"]), 1)

    def test_empty_inventory_is_not_a_capability_claim(self):
        result = inventory(self.root)
        self.assertEqual(result["devices"], [])
        self.assertEqual(result["errors"], [])
        self.assertFalse(result["mapping_verified"])
