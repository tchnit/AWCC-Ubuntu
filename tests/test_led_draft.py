import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from awcc_linux.led_draft import LedDraftStore, LAYOUT, MAX_BYTES, validate_draft


class LedDraftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "config/led-draft.json"
        self.store = LedDraftStore(self.path)
        self.colors = {"power": ("#ff0000", 25), "lid": ("#00FF00", 0)}

    def payload(self):
        return dict(version=1, layout=LAYOUT, name="Test", zones=self.colors)

    def test_roundtrip_normalizes_and_file_is_private(self):
        self.store.save("  Thiết kế  ", self.colors)
        name, colors = self.store.load(self.colors)
        self.assertEqual(name, "Thiết kế")
        self.assertEqual(colors, {"power": ("#FF0000", 25), "lid": ("#00FF00", 0)})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)

    def test_rejects_wrong_layout_version_name_and_zone_set(self):
        for changes in ({"layout":"unknown"}, {"layout":"x17r1-us85-preview-v1"},
                        {"version":True}, {"version":2},
                        {"name":" "}, {"name":"a"*49}, {"name":"x\ny"},
                        {"zones":{}}, {"zones":[]}, {"zones":{"unexpected":["#FFFFFF",50]}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_draft({**self.payload(), **changes}, self.colors)

    def test_rejects_bad_color_brightness_and_structure(self):
        for value in (["red", 20], ["#FFFFFF", True], ["#FFFFFF", 1.5],
                      ["#FFFFFF", -1], ["#FFFFFF", 101], [None, 50], [], {}, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_draft({**self.payload(), "zones":{**self.colors,"power":value}}, self.colors)

    def test_invalid_save_and_failed_replace_preserve_old_file_and_clean_temp(self):
        self.store.save("old", self.colors)
        original = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.store.save("", self.colors)
        with patch("awcc_linux.led_draft.os.replace", side_effect=OSError("disk error")):
            with self.assertRaises(OSError):
                self.store.save("new", self.colors)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_missing_malformed_and_oversized_files_do_not_load(self):
        with self.assertRaises(FileNotFoundError):
            self.store.load(self.colors)
        self.store.save("test", self.colors)
        for content in (b"{", b"\xff", b" " * (MAX_BYTES+1), b"[]", b"["*2000+b"]"*2000):
            with patch.object(Path, "open", unittest.mock.mock_open(read_data=content)):
                with self.assertRaises((ValueError, UnicodeError)):
                    self.store.load(self.colors)

    def test_name_is_never_used_as_a_file_path(self):
        self.store.save("../../not-a-path", self.colors)
        self.assertEqual(json.loads(self.path.read_text())["name"], "../../not-a-path")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_roundtrip_preserves_dynamic_effects_and_record_properties(self):
        self.store.save("Hiệu ứng động", self.colors, effect=1, speed=2.5, direction=2)
        record = self.store.load(self.colors)
        self.assertEqual(record.name, "Hiệu ứng động")
        self.assertEqual(record.colors, {"power": ("#FF0000", 25), "lid": ("#00FF00", 0)})
        self.assertEqual(record.effect, 1)
        self.assertEqual(record.speed, 2.5)
        self.assertEqual(record.direction, 2)
        # Tuple unpacking compatibility
        name, colors = record
        self.assertEqual(name, "Hiệu ứng động")
        self.assertEqual(colors, record.colors)

    def test_rejects_invalid_effect_speed_and_direction(self):
        for bad_effect in (-1, 6, "1", 1.5):
            with self.subTest(bad_effect=bad_effect), self.assertRaises(ValueError):
                validate_draft({**self.payload(), "effect": bad_effect}, self.colors)
        for bad_speed in (0.4, 3.1, "1.0", True):
            with self.subTest(bad_speed=bad_speed), self.assertRaises(ValueError):
                validate_draft({**self.payload(), "speed": bad_speed}, self.colors)
        for bad_dir in (-1, 4, "0", 1.0):
            with self.subTest(bad_dir=bad_dir), self.assertRaises(ValueError):
                validate_draft({**self.payload(), "direction": bad_dir}, self.colors)
