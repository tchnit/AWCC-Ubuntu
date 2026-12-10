import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from awcc_linux.led_control import LedControlClient
from awcc_linux.led_draft import (
    APPLIED_REGIONS,
    BABC_KEY_IDS,
    LedAppliedStore,
    LedDraftStore,
    LAYOUT,
    MAX_BYTES,
    frames_from_saved_zones,
    validate_applied_state,
    validate_draft,
)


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

        for effect in (6, 7, 8):
            with self.subTest(effect=effect):
                self.store.save("Hiệu ứng mới", self.colors, effect=effect, speed=1.5, direction=1)
                loaded = self.store.load(self.colors)
                self.assertEqual(loaded.effect, effect)

    def test_rejects_invalid_effect_speed_and_direction(self):
        for bad_effect in (-1, 9, "1", 1.5):
            with self.subTest(bad_effect=bad_effect), self.assertRaises(ValueError):
                validate_draft({**self.payload(), "effect": bad_effect}, self.colors)
        for bad_speed in (0.4, 3.1, "1.0", True):
            with self.subTest(bad_speed=bad_speed), self.assertRaises(ValueError):
                validate_draft({**self.payload(), "speed": bad_speed}, self.colors)
        for bad_dir in (-1, 4, "0", 1.0):
            with self.subTest(bad_dir=bad_dir), self.assertRaises(ValueError):
                validate_draft({**self.payload(), "direction": bad_dir}, self.colors)


class LedAppliedStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "config/led-applied.json"
        self.store = LedAppliedStore(self.path)
        self.zones = {
            "power": ("#ff0000", 80),
            "lid": ("#00ff00", 50),
            **{f"stadium-{z}": ("#0000ff", 100) for z in range(10, 20)},
            **{
                f"key-{r}-{c}": ("#112233", 75)
                for r, ids in enumerate(BABC_KEY_IDS)
                for c, _ in enumerate(ids)
            },
        }

    def test_pending_write_serializes_clients_and_blocks_restore_until_committed(self):
        other = LedAppliedStore(self.path)
        self.store.save(self.zones, restore_on_boot=True)
        self.store.begin_write()
        try:
            self.assertTrue(other.restore_blocked())
            with self.assertRaises(BlockingIOError):
                other.begin_write()
            self.store.save(self.zones, restore_on_boot=True, applied_regions=["keyboard"])
            self.store.finish_write()
        finally:
            self.store.release_write()
        self.assertFalse(other.restore_blocked())
        other.begin_write()
        other.release_write()

    def test_missing_returns_none_and_roundtrip_normalizes(self):
        self.assertIsNone(self.store.load())
        hw_cfg = {
            "lid": {"effect": 1, "tempo": 2, "color_b": "#aa00ff"},
            "power": {"effect": 0, "tempo": 0, "color_b": "#00e5d0"},
            "stadium": {"effect": 4, "tempo": 1, "color_b": "#00e5d0"},
        }
        effects = {
            "stadium": {
                "zone": "stadium",
                "effect": "rainbow",
                "color": [255, 0, 0],
                "color_b": [0, 229, 208],
                "tempo": 60,
            }
        }
        self.store.save(self.zones, hw_cfg, effects, restore_on_boot=True)
        loaded = self.store.load(self.zones.keys())
        self.assertIsNotNone(loaded)
        self.assertTrue(loaded["restore_on_boot"])
        self.assertEqual(loaded["zones"]["power"], ("#FF0000", 80))
        self.assertEqual(loaded["hw_zone_configs"]["lid"]["color_b"], "#AA00FF")
        self.assertEqual(loaded["chassis_effects"]["stadium"]["effect"], "rainbow")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

        kb, ch = frames_from_saved_zones(loaded["zones"])
        self.assertEqual(len(kb), 84)
        self.assertEqual(len(ch), 12)
        self.assertEqual(ch[0], [0, 204, 0, 0])

    def test_set_restore_on_boot_preserves_saved_zones_and_effects(self):
        effects = {
            "lid": {
                "zone": 1,
                "effect": "breathing",
                "color": [0, 128, 0],
                "color_b": [0, 229, 208],
                "tempo": 100,
            }
        }
        self.store.save(self.zones, chassis_effects=effects, restore_on_boot=True)
        self.store.set_restore_on_boot(False)
        loaded = self.store.load()
        self.assertFalse(loaded["restore_on_boot"])
        self.assertEqual(loaded["chassis_effects"], effects)
        self.store.set_restore_on_boot(True)
        self.assertTrue(self.store.load()["restore_on_boot"])

    def test_first_disable_is_persisted_without_any_applied_regions(self):
        self.store.set_restore_on_boot(False, fallback_zones=self.zones)
        saved = LedAppliedStore(self.path).load()
        self.assertFalse(saved["restore_on_boot"])
        self.assertEqual(saved["applied_regions"], [])

    def test_corrupt_state_does_not_silently_accept_disable(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{")
        with self.assertRaises(ValueError):
            self.store.set_restore_on_boot(False, fallback_zones=self.zones)

    def test_rejects_invalid_applied_payload_and_missing_frame_zone(self):
        base = {
            "version": 1,
            "layout": LAYOUT,
            "restore_on_boot": True,
            "zones": {"power": ["#FF0000", 80]},
        }
        for bad in (
            {**base, "restore_on_boot": "yes"},
            {**base, "hw_zone_configs": {"unknown": {}}},
            {**base, "hw_zone_configs": {"lid": {"effect": 9}}},
            {**base, "chassis_effects": {"lid": {"effect": "unknown", "color": [1, 2, 3]}}},
            {**base, "chassis_effects": {"lid": {"effect": "breathing", "color": [300, 0, 0]}}},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_applied_state(bad)
        with self.assertRaises(ValueError):
            frames_from_saved_zones({"power": ("#FF0000", 100)})

    def test_v2_file_stores_applied_regions_and_rejects_legacy_v1_validator(self):
        def legacy_v1_validate(payload):
            if not isinstance(payload, dict) or type(payload.get("version")) is not int or payload["version"] != 1:
                raise ValueError("Chỉ chấp nhận định dạng version 1.")
            return payload

        self.store.save(self.zones, restore_on_boot=True, applied_regions=["power", "lid"])
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(raw["version"], 2)
        self.assertEqual(raw["applied_regions"], ["power", "lid"])
        with self.assertRaises(ValueError):
            legacy_v1_validate(raw)
        self.assertEqual(validate_applied_state(raw)["applied_regions"], ["power", "lid"])

        self.store.save(self.zones, restore_on_boot=True)
        raw_all = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(raw_all["version"], 2)
        self.assertEqual(raw_all["applied_regions"], list(APPLIED_REGIONS))
        with self.assertRaises(ValueError):
            legacy_v1_validate(raw_all)

    def test_v1_file_without_applied_regions_loads_empty_and_skips_unknown_restore(self):
        v1_payload = {
            "version": 1,
            "layout": LAYOUT,
            "restore_on_boot": True,
            "zones": {key: [color, brightness] for key, (color, brightness) in self.zones.items()},
            "chassis_effects": {
                "lid": {
                    "zone": 1,
                    "effect": "breathing",
                    "color": [0, 128, 0],
                    "color_b": [0, 229, 208],
                    "tempo": 100,
                }
            },
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(v1_payload), encoding="utf-8")

        loaded = self.store.load(self.zones.keys())
        self.assertIsNotNone(loaded)
        self.assertTrue(loaded["restore_on_boot"])
        self.assertEqual(loaded["applied_regions"], [])

        calls = []
        client = LedControlClient()
        with patch.object(client, "unavailable_reason", return_value=None):
            ok, _message = client.restore_saved(loaded, run=lambda *args, **kwargs: calls.append((args, kwargs)))
        self.assertTrue(ok)
        self.assertEqual(calls, [])

    def test_v2_missing_or_invalid_applied_regions_is_rejected(self):
        base_v2 = {
            "version": 2,
            "layout": LAYOUT,
            "restore_on_boot": True,
            "zones": {"power": ["#FF0000", 80]},
        }
        with self.assertRaises(ValueError):
            validate_applied_state(base_v2)

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(base_v2), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load()

        for bad in (
            {**base_v2, "applied_regions": None},
            {**base_v2, "applied_regions": "power"},
            {**base_v2, "applied_regions": ["unknown"]},
            {**base_v2, "applied_regions": ["power", "power"]},
            {**base_v2, "applied_regions": [1]},
            {**base_v2, "version": 0, "applied_regions": []},
            {**base_v2, "version": 3, "applied_regions": []},
            {**base_v2, "version": True, "applied_regions": []},
            {**base_v2, "version": "2", "applied_regions": []},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_applied_state(bad)

    def test_preferences_saved_before_first_apply_keep_applied_regions_empty(self):
        self.store.set_restore_on_boot(False, fallback_zones=self.zones)
        raw_disabled = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(raw_disabled["version"], 2)
        self.assertFalse(raw_disabled["restore_on_boot"])
        self.assertEqual(raw_disabled["applied_regions"], [])

        self.store.set_restore_on_boot(True, fallback_zones=self.zones)
        raw_enabled = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(raw_enabled["version"], 2)
        self.assertTrue(raw_enabled["restore_on_boot"])
        self.assertEqual(raw_enabled["applied_regions"], [])
        self.assertEqual(self.store.load()["applied_regions"], [])

        fresh_path = Path(self.temp.name) / "config/fresh-led-applied.json"
        fresh_store = LedAppliedStore(fresh_path)
        fresh_store.set_restore_on_boot(True, fallback_zones=self.zones)
        raw_fresh = json.loads(fresh_path.read_text(encoding="utf-8"))
        self.assertEqual(raw_fresh["version"], 2)
        self.assertTrue(raw_fresh["restore_on_boot"])
        self.assertEqual(raw_fresh["applied_regions"], [])

        loaded = fresh_store.load(self.zones.keys())
        calls = []
        client = LedControlClient()
        with patch.object(client, "unavailable_reason", return_value=None):
            ok, _message = client.restore_saved(loaded, run=lambda *args, **kwargs: calls.append((args, kwargs)))
        self.assertTrue(ok)
        self.assertEqual(calls, [])
