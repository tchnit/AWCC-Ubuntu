from __future__ import annotations

import json
from dataclasses import asdict
import tempfile
import unittest
from pathlib import Path

from awcc_linux.power_automation import AC_PROFILE_OPTIONS, BATTERY_PROFILE_OPTIONS
from awcc_linux.presets import PRESETS, PRESETS_BY_KEY
from awcc_linux.settings import AppSettings, SettingsStore


class SettingsStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.path = Path(self.tempdir.name) / "config" / "settings.json"
        self.store = SettingsStore(self.path)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_missing_file_uses_safe_defaults(self) -> None:
        self.assertEqual(self.store.load(), AppSettings())

    def test_wrong_json_structure_uses_safe_defaults(self):
        self.path.parent.mkdir(parents=True)
        for content in ('[]', 'null', 'true', '42', '"text"', '{"refresh_seconds": Infinity}'):
            with self.subTest(content=content):
                self.path.write_text(content, encoding="utf-8")
                self.assertEqual(self.store.load(), AppSettings())

    def test_round_trip(self) -> None:
        expected = AppSettings("performance", 5)
        self.store.save(expected)
        self.assertEqual(self.store.load(), expected)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_subsecond_refresh_and_display_preferences_round_trip(self):
        for seconds in (.25, .5):
            expected = AppSettings("quiet", seconds, "green", "dark", False, 300)
            self.store.save(expected)
            self.assertEqual(self.store.load(), expected)
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_sub_minute_history_options_round_trip(self):
        for seconds in (15, 30):
            expected = AppSettings(history_seconds=seconds)
            self.store.save(expected)
            self.assertEqual(self.store.load(), expected)
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_sync_profile_lighting_round_trip(self):
        for flag in (True, False):
            expected = AppSettings(sync_profile_lighting=flag)
            self.store.save(expected)
            self.assertEqual(self.store.load(), expected)
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_language_round_trip(self):
        for lang in ("vi", "en"):
            expected = AppSettings(language=lang)
            self.store.save(expected)
            self.assertEqual(self.store.load(), expected)
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_invalid_language_falls_back_to_vi(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"language": "fr"}))
        self.assertEqual(self.store.load(), AppSettings(language="vi"))
        self.path.write_text(json.dumps({"language": 123}))
        self.assertEqual(self.store.load(), AppSettings(language="vi"))

    def test_invalid_preference_types_fall_back_without_losing_valid_fields(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"preferred_preset": [], "refresh_seconds": True,
            "accent_color": {}, "theme": [], "animate_fans": "false", "history_seconds": 60.0}))
        self.assertEqual(self.store.load(), AppSettings())
        self.path.write_text(json.dumps({"preferred_preset": "quiet", "refresh_seconds": .5,
            "theme": "invalid", "history_seconds": 999}))
        self.assertEqual(self.store.load(), AppSettings("quiet", .5))

    def test_invalid_values_are_normalized(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text(
            '{"preferred_preset": "gaming", "refresh_seconds": 99, '
            '"selected_fan_mode": "invalid"}',
            encoding="utf-8",
        )
        self.assertEqual(self.store.load(), AppSettings())

    def test_legacy_fan_mode_and_curve_settings_are_ignored(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text(
            '{"preferred_preset": "balanced", "refresh_seconds": 5, '
            '"selected_fan_mode": "gaming", "custom_curve_duties": [20, 40, 60]}',
            encoding="utf-8",
        )
        self.assertEqual(self.store.load(), AppSettings("balanced", 5))

    def test_save_removes_legacy_fan_mode_and_curve_settings(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text(
            '{"preferred_preset": "balanced", "refresh_seconds": 5, '
            '"selected_fan_mode": "gaming", "custom_curve_duties": [20, 40, 60]}',
            encoding="utf-8",
        )

        self.store.save(self.store.load())

        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload, asdict(AppSettings("balanced", 5)))


class PresetTests(unittest.TestCase):
    def test_only_verified_profile_targets_are_exposed(self) -> None:
        self.assertEqual(
            tuple(preset.key for preset in PRESETS),
            ("low-power", "quiet", "balanced", "performance", "auto"),
        )
        self.assertEqual(
            set(PRESETS_BY_KEY),
            {"auto", "low-power", "quiet", "balanced", "performance"},
        )
        self.assertEqual(PRESETS_BY_KEY["low-power"].profile, "low-power")
        self.assertEqual(PRESETS_BY_KEY["quiet"].profile, "quiet")
        self.assertEqual(PRESETS_BY_KEY["balanced"].profile, "balanced")
        self.assertEqual(PRESETS_BY_KEY["performance"].profile, "performance")
        self.assertIsNone(PRESETS_BY_KEY["auto"].profile)
        self.assertEqual(AC_PROFILE_OPTIONS, ("quiet", "balanced", "performance"))
        self.assertEqual(BATTERY_PROFILE_OPTIONS, ("low-power", "quiet", "balanced"))


if __name__ == "__main__":
    unittest.main()
