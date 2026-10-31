"""Lighting preview has no device transport or persistent side effects."""
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from awcc_linux.led_page import (Adw, BABC_KEY_IDS, DYNAMIC_EFFECTS, EFFECT_DIRECTIONS,
                                 Gdk, Gtk, LedPage, KEYBOARD_GLYPHS,
                                 KEYBOARD_FUNCTIONS, KEYBOARD_ICONS, KEYBOARD_ROWS,
                                 KEYBOARD_SUBLEGENDS, STADIUM_LAYOUT,
                                 HARDWARE_EFFECT_NAMES, HARDWARE_ZONES, HARDWARE_TEMPOS)
from awcc_linux.led_draft import LedDraftStore

Gtk.init_check()


@unittest.skipUnless(Gdk.Display.get_default(), "GTK display unavailable")
class LedPageTests(unittest.TestCase):
    def setUp(self):
        Adw.init()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = LedDraftStore(Path(self.temp.name) / "led-draft.json")
        self.page = LedPage(self.store)

    def test_save_and_explicit_reopen_preserve_per_zone_colors_without_helpers(self):
        self.page.region_buttons["power"].set_active(True)
        self.page.hex_entry.set_text("#FF0000")
        self.page.brightness.set_value(45)
        saved = dict(self.page.colors)
        self.page.draft_name.set_text("Thiết kế mới")
        with patch("subprocess.Popen", side_effect=AssertionError("no hardware helpers")):
            self.page.save_button.emit("clicked")
            reopened = LedPage(self.store)
            self.assertEqual(reopened.colors["power"], ("#8D8BFF", 80))
            reopened.load_button.emit("clicked")
        self.assertEqual(reopened.colors, saved)
        self.assertEqual(reopened.draft_name.get_text(), "Thiết kế mới")
        self.assertIn("Đã mở", reopened.draft_status.get_text())
        reopened.brightness.set_value(20)
        self.assertIn("chưa lưu", reopened.draft_status.get_text())

    def test_load_and_save_errors_leave_draft_and_preview_intact(self):
        self.page._save_draft()
        original = self.store.path.read_bytes()
        colors = dict(self.page.colors)
        with patch.object(self.store, "load", side_effect=ValueError("invalid layout")):
            self.page._load_draft()
        self.assertEqual(self.page.colors, colors)
        self.assertIn("Không mở", self.page.draft_status.get_text())
        with patch.object(self.store, "save", side_effect=OSError("read only")):
            self.page._save_draft()
        self.assertIn("Không lưu", self.page.draft_status.get_text())
        self.assertEqual(self.store.path.read_bytes(), original)
        self.page.hex_entry.set_text("invalid")
        self.page._save_draft()
        self.assertEqual(self.store.path.read_bytes(), original)

    def test_same_swatch_applies_to_new_selection_and_edit_does_not_autosave(self):
        self.page.region_buttons["power"].set_active(True)
        self.page.hex_entry.set_text("#FF0000")
        self.page.region_buttons["lid"].set_active(True)
        self.page._swatch_clicked(None, "#FF0000")
        self.assertEqual(self.page.colors["lid"][0], "#FF0000")
        self.assertFalse(self.store.path.exists())

    def test_photo_referenced_us_keyboard_has_85_keys_and_realistic_geometry(self):
        self.assertEqual(sum(len(row) for row in KEYBOARD_ROWS), 85)
        self.assertTrue(all(sum(width for _, width in row) == 64 for row in KEYBOARD_ROWS))
        self.assertEqual(len(self.page._region_keys()), 85)
        self.assertEqual([row[-1][0] for row in KEYBOARD_ROWS],
                         ["Del", "Mic", "Vol+", "Vol−", "Mute", "→"])
        for row_index, row in enumerate(KEYBOARD_ROWS):
            column = 0
            for index, (label, width) in enumerate(row):
                button = self.page.zone_buttons[f"key-{row_index}-{index}"]
                if label in KEYBOARD_ICONS:
                    self.assertEqual(button.get_child().get_icon_name(), KEYBOARD_ICONS[label])
                elif label in KEYBOARD_FUNCTIONS:
                    self.assertIsInstance(button.get_child(), Gtk.Box)
                    self.assertIn(KEYBOARD_FUNCTIONS[label][2], button.get_tooltip_text())
                elif label in KEYBOARD_SUBLEGENDS:
                    self.assertIsInstance(button.get_child(), Gtk.Box)
                    self.assertIn(KEYBOARD_SUBLEGENDS[label], button.get_tooltip_text())
                else:
                    self.assertEqual(button.get_label(), KEYBOARD_GLYPHS.get(label, label))
                led_id = BABC_KEY_IDS[row_index][index]
                mapping = (f"BABC ID {led_id}" if led_id is not None else
                           "Không có LED độc lập" if label == "Space" else "BABC ID chưa xác minh")
                self.assertIn(mapping, button.get_tooltip_text())
                self.assertEqual(self.page.keyboard_grid.query_child(button), (column, row_index, width, 1))
                column += width
        self.assertGreater(dict(KEYBOARD_ROWS[-1])["Space"], 4 * 4)
        self.assertGreater(dict(KEYBOARD_ROWS[1])["⌫"], 4)
        self.assertEqual(KEYBOARD_ROWS[2][0], ("Tab", 6))
        self.assertEqual(KEYBOARD_ROWS[3][0], ("Caps", 7))
        self.assertEqual(KEYBOARD_ROWS[4][0], ("Shift", 9))
        self.assertEqual(tuple(label for label, _ in KEYBOARD_ROWS[-1][-3:]), ("←", "↓", "→"))
        self.assertEqual(self.page.keyboard_grid.get_size_request()[0], 720)
        self.assertFalse(self.page.keyboard_grid.get_hexpand())
        self.assertEqual({key: badge for key, (_icon, badge, _title) in KEYBOARD_FUNCTIONS.items()
                          if badge}, {"F2": "A", "F3": "B", "F4": "C", "F5": "D", "F6": "E",
                                      "F10": "−", "F11": "+", "F12": "T-PAD"})

    def test_photo_verified_babc_ids_mark_space_without_led(self):
        self.assertEqual(tuple(len(row) for row in BABC_KEY_IDS),
                         tuple(len(row) for row in KEYBOARD_ROWS))
        verified = [led_id for row in BABC_KEY_IDS for led_id in row if led_id is not None]
        self.assertEqual(len(verified), len(set(verified)))
        self.assertEqual(len(verified), 84)
        self.assertTrue(all(0 <= led_id <= 135 for led_id in verified))
        self.assertEqual(BABC_KEY_IDS[0], tuple(range(16)))
        self.assertEqual(BABC_KEY_IDS[1], (*range(20, 33), 34, 19))
        self.assertEqual(BABC_KEY_IDS[2], (40, *range(42, 54), 55, 16))
        self.assertEqual(BABC_KEY_IDS[3], (60, *range(62, 73), 74, 18))
        self.assertEqual(BABC_KEY_IDS[4], (80, *range(83, 93), 94, 114, 17))
        self.assertEqual(BABC_KEY_IDS[5],
                         (100, 101, 103, 104, None, 111, 109, 112, 133, 134, 135))
        self.assertNotIn(102, verified)
        self.assertEqual(sum(led_id is None for row in BABC_KEY_IDS for led_id in row), 1)

    def test_hardware_button_sends_one_current_frame_and_excludes_unmapped_zones(self):
        class FakeClient:
            busy = False
            closed = False

            def unavailable_reason(self, _target):
                return None

            def request(self, target, colors, callback):
                self.requested = (target, colors)
                return True

            def close(self):
                self.closed = True

        client = FakeClient()
        page = LedPage(self.store, client)
        page.colors["key-0-0"] = ("#804020", 50)
        page.hardware_button.emit("clicked")
        target, colors = client.requested
        self.assertEqual(target, "keyboard")
        self.assertEqual(len(colors), 84)
        self.assertEqual(colors[0], [0, 64, 32, 16])
        self.assertNotIn(None, [item[0] for item in colors])

        page.region_buttons["power"].set_active(True)
        self.assertTrue(page.hardware_button.get_sensitive())
        page.hardware_button.emit("clicked")
        self.assertEqual(client.requested[0], "chassis")
        self.assertEqual(client.requested[1][0][0], 0)

        page.region_buttons["lid"].set_active(True)
        page.hardware_button.emit("clicked")
        self.assertEqual(client.requested[0], "chassis")
        self.assertEqual(client.requested[1][0][0], 1)
        page.close()
        self.assertTrue(client.closed)

    def test_regions_and_verified_stadium_order_no_touchpad(self):
        self.assertEqual(set(self.page.region_buttons), {"all", "keyboard", "power", "lid", "stadium"})
        self.assertIsNotNone(self.page.rear_preview.get_parent())
        self.assertFalse(self.page.rear_mark.get_focusable())
        self.assertFalse(self.page.rear_mark.get_can_target())
        self.assertFalse(self.page.rear_ports.get_focusable())
        self.assertFalse(self.page.rear_ports.get_can_target())
        self.assertEqual(self.page.logo_preview.get_size_request(), (36, 36))
        self.assertEqual(self.page.logo_preview.get_paintable().get_width(), 36)
        self.assertEqual(self.page.logo_preview.get_paintable().get_height(), 36)
        self.assertFalse(self.page.logo_preview.get_can_target())
        self.assertEqual(self.page.power_preview.get_size_request(), (22, 22))
        self.assertEqual(self.page.power_preview.get_paintable().get_width(), 22)
        self.assertEqual(self.page.power_preview.get_paintable().get_height(), 22)
        self.assertFalse(self.page.power_preview.get_can_target())
        lid_panel = self.page.rear_preview.get_first_child()
        self.assertEqual(lid_panel.get_size_request(), (720, 150))
        self.assertEqual(self.page.stadium_grid.get_size_request(), (720, 46))
        self.assertEqual(self.page.stadium_grid.get_column_spacing(), 0)
        self.page.region_buttons["stadium"].set_active(True)
        self.assertEqual(self.page.selected, {f"stadium-{zone}" for zone in range(10, 20)})
        self.assertEqual([item[0] for item in STADIUM_LAYOUT], list(range(10, 20)))
        for item in STADIUM_LAYOUT:
            zone, column, row = item[0], item[1], item[2]
            width = item[3] if len(item) > 3 else 1
            height = item[4] if len(item) > 4 else 1
            button = self.page.zone_buttons[f"stadium-{zone}"]
            self.assertEqual(button.get_label(), "")
            self.assertEqual(button.get_tooltip_text(), f"Stadium ID {zone}")
            self.assertEqual(self.page.stadium_grid.query_child(button), (column, row, width, height))
            self.assertTrue(button.has_css_class("led-stadium-segment"))
        self.assertTrue(all(button.get_focusable() for button in self.page.zone_buttons.values()))

    def test_color_brightness_only_change_selected_preview_and_invalid_hex_is_rejected(self):
        self.page.region_buttons["power"].set_active(True)
        with patch("subprocess.Popen", side_effect=AssertionError("preview launched process")), patch(
            "builtins.open", side_effect=AssertionError("preview opened file")
        ):
            self.page.hex_entry.set_text("#FF0000")
            self.page.brightness.set_value(40)
            self.assertEqual(self.page.colors["power"], ("#FF0000", 40))
            self.assertEqual(self.page.colors["lid"], ("#8D8BFF", 80))
            self.page.hex_entry.set_text("invalid")
            self.assertTrue(self.page.hex_entry.has_css_class("error"))
            self.assertEqual(self.page.colors["power"], ("#FF0000", 40))

    def test_multiselect_and_reset(self):
        self.page.region_buttons["stadium"].set_active(True)
        for key in list(self.page.selected)[1:]:
            self.page.zone_buttons[key].set_active(False)
        self.assertEqual(len(self.page.selected), 1)
        self.page.hex_entry.set_text("#00E5D0")
        self.assertEqual(sum(color == "#00E5D0" for color, _ in self.page.colors.values()), 1)
        self.page._reset()
        self.assertTrue(all(value == ("#8D8BFF", 80) for value in self.page.colors.values()))

    def test_dynamic_effects_menu_initial_state_and_models(self):
        self.assertEqual(self.page.effect_combo.get_selected(), 0)
        self.assertEqual(self.page.effect_model.get_n_items(), len(DYNAMIC_EFFECTS))
        for i, name in enumerate(DYNAMIC_EFFECTS):
            self.assertEqual(self.page.effect_model.get_string(i), name)

        self.assertEqual(self.page.speed_scale.get_value(), 1.0)
        self.assertEqual(self.page.direction_combo.get_selected(), 0)
        self.assertEqual(self.page.direction_model.get_n_items(), len(EFFECT_DIRECTIONS))
        for i, name in enumerate(EFFECT_DIRECTIONS):
            self.assertEqual(self.page.direction_model.get_string(i), name)

        self.assertFalse(self.page.anim_switch.get_active())
        self.assertIsNone(self.page._anim_timer_id)
        self.assertIn("20 FPS", self.page.anim_status.get_text())

    def test_dynamic_effects_selection_starts_and_stops_animation(self):
        self.page.effect_combo.set_selected(1)
        self.assertTrue(self.page.anim_switch.get_active())
        self.assertIsNotNone(self.page._anim_timer_id)
        self.assertIn("Rainbow Wave", self.page.anim_status.get_text())

        self.page.speed_scale.set_value(2.5)
        self.assertEqual(self.page._anim_speed, 2.5)

        self.page.direction_combo.set_selected(2)
        self.assertEqual(self.page._anim_direction_idx, 2)

        # Turning off the switch stops animation and returns effect to Static (0)
        self.page.anim_switch.set_active(False)
        self.assertIsNone(self.page._anim_timer_id)
        self.assertEqual(self.page.effect_combo.get_selected(), 0)

        # Turning on the switch when at Static starts effect 1
        self.page.anim_switch.set_active(True)
        self.assertEqual(self.page.effect_combo.get_selected(), 1)
        self.assertIsNotNone(self.page._anim_timer_id)

        # Selecting Static explicitly stops animation
        self.page.effect_combo.set_selected(0)
        self.assertFalse(self.page.anim_switch.get_active())
        self.assertIsNone(self.page._anim_timer_id)

    def test_compute_anim_frame_all_effects_and_space_key_unlit(self):
        import re
        total_zones = len(self.page.zone_buttons)
        self.assertEqual(total_zones, 97)

        for eff_idx in range(len(DYNAMIC_EFFECTS)):
            frame = self.page._compute_anim_frame(
                eff_idx, t=1.23, speed=1.5, direction_idx=1,
                base_colors=self.page.colors, base_hex="#57E389"
            )
            self.assertEqual(len(frame), total_zones)
            self.assertEqual(frame["key-5-4"], ("#000000", 0), "Space key must always be unlit")
            for zone_key, (hex_code, bri) in frame.items():
                self.assertRegex(hex_code, r"^#[0-9A-Fa-f]{6}$")
                self.assertTrue(0 <= bri <= 100)

    def test_reset_restores_static_effect_and_stops_animation(self):
        self.page.effect_combo.set_selected(2)
        self.assertTrue(self.page.anim_switch.get_active())
        self.assertIsNotNone(self.page._anim_timer_id)

        self.page._reset()
        self.assertIsNone(self.page._anim_timer_id)
        self.assertEqual(self.page.effect_combo.get_selected(), 0)
        self.assertFalse(self.page.anim_switch.get_active())
        self.assertEqual(self.page.hex_entry.get_text(), "#8D8BFF")
        self.assertEqual(self.page.brightness.get_value(), 80)

    def test_close_stops_running_animation(self):
        self.page.effect_combo.set_selected(1)
        self.assertIsNotNone(self.page._anim_timer_id)
        self.page.close()
        self.assertIsNone(self.page._anim_timer_id)

    def test_dynamic_effect_resumes_after_visibility_pause(self):
        self.page.effect_combo.set_selected(1)
        self.page._stop_animation()
        self.assertTrue(self.page.anim_switch.get_active())
        self.assertIsNone(self.page._anim_timer_id)

        self.page._resume_animation()
        self.assertIsNotNone(self.page._anim_timer_id)

    def test_load_draft_stops_active_animation_and_restores_saved_effect(self):
        # 1. Test loading static draft while animation is active stops animation
        self.page.effect_combo.set_selected(1)
        self.assertIsNotNone(self.page._anim_timer_id)

        self.store.save("Static Bản Nháp", self.page.colors, effect=0, speed=1.0, direction=0)
        self.page.load_button.emit("clicked")
        self.assertIsNone(self.page._anim_timer_id, "Loading draft must stop running animation")
        self.assertEqual(self.page.effect_combo.get_selected(), 0)
        self.assertFalse(self.page.anim_switch.get_active())

        # 2. Test loading dynamic draft restores saved effect
        self.store.save("Dynamic Wave", self.page.colors, effect=1, speed=2.5, direction=2)
        self.page.load_button.emit("clicked")
        self.assertEqual(self.page.effect_combo.get_selected(), 1)
        self.assertEqual(self.page.speed_scale.get_value(), 2.5)
        self.assertEqual(self.page.direction_combo.get_selected(), 2)
        self.assertTrue(self.page.anim_switch.get_active())
        self.assertIsNotNone(self.page._anim_timer_id)
        self.page.close()

    def test_stealth_dark_mode_blacks_out_all_zones_and_stops_animation(self):
        self.page.effect_combo.set_selected(2)
        self.assertIsNotNone(self.page._anim_timer_id)

        self.page.stealth_button.emit("clicked")
        self.assertIsNone(self.page._anim_timer_id)
        self.assertEqual(self.page.effect_combo.get_selected(), 0)
        self.assertFalse(self.page.anim_switch.get_active())
        self.assertEqual(self.page.hex_entry.get_text(), "#000000")
        self.assertEqual(self.page.brightness.get_value(), 0)
        self.assertTrue(all(c == ("#000000", 0) for c in self.page.colors.values()))

    def test_quick_presets_apply_expected_colors_and_effects(self):
        # Preset 1: Tím Alienware
        self.page.preset_combo.set_selected(1)
        self.assertEqual(self.page.hex_entry.get_text(), "#8D8BFF")
        self.assertEqual(self.page.brightness.get_value(), 80)
        self.assertEqual(self.page.effect_combo.get_selected(), 0)

        # Preset 2: Cyber Cyan
        self.page.preset_combo.set_selected(2)
        self.assertEqual(self.page.hex_entry.get_text(), "#00E5D0")
        self.assertEqual(self.page.brightness.get_value(), 100)

        # Preset 5: Stealth Dark
        self.page.preset_combo.set_selected(5)
        self.assertEqual(self.page.hex_entry.get_text(), "#000000")
        self.assertEqual(self.page.brightness.get_value(), 0)

        # Preset 6: Rainbow Wave
        self.page.preset_combo.set_selected(6)
        self.assertEqual(self.page.effect_combo.get_selected(), 1)
        self.assertTrue(self.page.anim_switch.get_active())
        self.assertIsNotNone(self.page._anim_timer_id)
        self.page.close()

    def test_logo_paintable_cache_avoids_recreation_on_unchanged_colors(self):
        self.page._last_lid_cache = None
        self.page._refresh_alien_logo()
        first_paintable = self.page.logo_preview.get_paintable()
        self.assertIsNotNone(first_paintable)
        self.assertEqual(self.page._last_lid_cache, self.page.colors["lid"])

        # Second call with unchanged color should not recreate paintable
        self.page._refresh_alien_logo()
        second_paintable = self.page.logo_preview.get_paintable()
        self.assertIs(first_paintable, second_paintable)

        # Calling with new color should recreate paintable
        self.page.colors["lid"] = ("#FF0000", 90)
        self.page._refresh_alien_logo()
        third_paintable = self.page.logo_preview.get_paintable()
        self.assertIsNot(first_paintable, third_paintable)

    def test_profile_lighting_sync_applies_corresponding_presets(self):
        # When sync switch is off, calling apply_profile_lighting has no effect
        self.assertFalse(self.page.sync_switch.get_active())
        self.page.colors["lid"] = ("#8D8BFF", 80)
        self.page.apply_profile_lighting("performance")
        self.assertEqual(self.page.colors["lid"], ("#8D8BFF", 80))

        # Enable sync switch
        self.page.sync_switch.set_active(True)
        self.assertIn("Đang bật đồng bộ", self.page.sync_status.get_text())

        # Test quiet mode
        self.page.apply_profile_lighting("quiet")
        self.assertEqual(self.page.hex_entry.get_text(), "#00E5D0")
        self.assertEqual(self.page.brightness.get_value(), 25)
        self.assertEqual(self.page.effect_combo.get_selected(), 2)
        self.assertTrue(self.page.anim_switch.get_active())
        self.assertIn("Yên tĩnh", self.page.sync_status.get_text())

        # Test balanced mode
        self.page.apply_profile_lighting("balanced")
        self.assertEqual(self.page.hex_entry.get_text(), "#8D8BFF")
        self.assertEqual(self.page.brightness.get_value(), 80)
        self.assertEqual(self.page.effect_combo.get_selected(), 0)
        self.assertFalse(self.page.anim_switch.get_active())
        self.assertIn("Cân bằng", self.page.sync_status.get_text())

        # Test performance mode (and gmode alias)
        self.page.apply_profile_lighting("performance")
        self.assertEqual(self.page.hex_entry.get_text(), "#FF0000")
        self.assertEqual(self.page.brightness.get_value(), 100)
        self.assertIn("Hiệu năng", self.page.sync_status.get_text())

        self.page.apply_profile_lighting("gmode")
        self.assertEqual(self.page.hex_entry.get_text(), "#FF0000")

        # Test low_power
        self.page.apply_profile_lighting("low_power")
        self.assertEqual(self.page.hex_entry.get_text(), "#000000")
        self.assertEqual(self.page.brightness.get_value(), 0)

        # Disable sync
        self.page.sync_switch.set_active(False)
        self.assertIn("Chế độ đồng bộ: Tắt", self.page.sync_status.get_text())
        self.page.close()

    def test_all_region_selection_colors_all_zones(self):
        self.page.region_buttons["all"].set_active(True)
        self.assertEqual(len(self.page.selected), len(self.page.zone_buttons))
        self.page.hex_entry.set_text("#00E5D0")
        self.page.brightness.set_value(90)
        self.page._color_changed()
        self.assertEqual(self.page.colors["power"], ("#00E5D0", 90))
        self.assertEqual(self.page.colors["lid"], ("#00E5D0", 90))
        self.assertEqual(self.page.colors["key-0-0"], ("#00E5D0", 90))

    def test_apply_all_and_hardware_effect_buttons_dispatch_requests(self):
        class FakeClient:
            def __init__(self):
                self.busy = False
                self.closed = False
                self.requested_all = None
                self.requested_effect = None

            def unavailable_reason(self, _target):
                return None

            def request(self, target, colors, callback):
                return True

            def request_all(self, kb, ch, callback):
                self.requested_all = (kb, ch)
                return True

            def request_effect(self, zone, eff, c, cb, tempo, callback):
                self.requested_effect = (zone, eff, c, cb, tempo)
                return True

            def close(self):
                self.closed = True

        client = FakeClient()
        page = LedPage(self.store, client)
        page.auto_apply_switch.set_active(False)
        page.apply_all_button.emit("clicked")
        self.assertIsNotNone(client.requested_all)
        kb, ch = client.requested_all
        self.assertEqual(len(kb), 84)
        self.assertEqual(len(ch), 12)
        self.assertEqual(ch[0][0], 0)
        self.assertEqual(ch[1][0], 1)

        page.effect_combo.set_selected(2)  # Breathing
        self.assertTrue(page.effect_button.get_sensitive())
        page.effect_button.emit("clicked")
        self.assertIsNotNone(client.requested_effect)
        zone, eff, color, color_b, tempo = client.requested_effect
        self.assertEqual(eff, "breathing")

        page.close()

    def test_auto_apply_switch_dispatches_hardware_on_swatch_preset_and_dark(self):
        class FakeClient:
            def __init__(self):
                self.busy = False
                self.closed = False
                self.calls = []

            def unavailable_reason(self, _target):
                return None

            def request(self, target, colors, callback):
                self.calls.append(("request", target, colors))
                return True

            def request_all(self, kb, ch, callback):
                self.calls.append(("request_all", kb, ch))
                return True

            def request_effect(self, zone, eff, c, cb, tempo, callback):
                self.calls.append(("request_effect", zone, eff, c, cb, tempo))
                return True

            def close(self):
                self.closed = True

        client = FakeClient()
        page = LedPage(self.store, client)

        self.assertTrue(page.auto_apply_switch.get_active())

        # 1. Clicking swatch dispatches region write
        page.region_buttons["power"].set_active(True)
        page._swatch_clicked(None, "#FF0000")
        self.assertTrue(any(call[0] == "request" and call[1] == "chassis" for call in client.calls))

        # 2. Selecting preset dispatches request_all
        client.calls.clear()
        page.preset_combo.set_selected(2)  # Cyber Cyan
        self.assertTrue(any(call[0] == "request_all" for call in client.calls))

        # 3. Stealth button dispatches request_all
        client.calls.clear()
        page.stealth_button.emit("clicked")
        self.assertTrue(any(call[0] == "request_all" for call in client.calls))

        # 4. When auto-apply is toggled OFF, no auto dispatch occurs
        page.auto_apply_switch.set_active(False)
        client.calls.clear()
        page._swatch_clicked(None, "#00FF00")
        self.assertEqual(len(client.calls), 0)

        page.close()

    def test_hardware_effects_group_models_and_morph_visibility(self):
        self.assertEqual(self.page.hw_effect_combo.get_selected(), 0)
        self.assertEqual(self.page.hw_effect_model.get_n_items(), len(HARDWARE_EFFECT_NAMES))
        for i, name in enumerate(HARDWARE_EFFECT_NAMES):
            self.assertEqual(self.page.hw_effect_model.get_string(i), name)

        self.assertEqual(self.page.hw_zone_model.get_n_items(), len(HARDWARE_ZONES))
        self.assertEqual(self.page.hw_tempo_model.get_n_items(), len(HARDWARE_TEMPOS))

        # Breathing (0) has morph color B row hidden
        self.assertFalse(self.page.hw_color_b_row.get_visible())

        # Selecting Morph (1) makes color B row visible
        self.page.hw_effect_combo.set_selected(1)
        self.assertTrue(self.page.hw_color_b_row.get_visible())

        # Switching back to Breathing (0) hides color B row
        self.page.hw_effect_combo.set_selected(0)
        self.assertFalse(self.page.hw_color_b_row.get_visible())

    def test_hardware_effect_dispatch_parameters(self):
        class FakeClient:
            def __init__(self):
                self.busy = False
                self.closed = False
                self.calls = []

            def unavailable_reason(self, _target):
                return None

            def request_effect(self, zone, eff, c, cb, tempo, callback):
                self.calls.append(("request_effect", zone, eff, c, cb, tempo))
                return True

            def close(self):
                self.closed = True

        client = FakeClient()
        page = LedPage(self.store, client)

        # Configure Morph on Zone 0 (power) with fast tempo (60ms) and custom color B
        page.hw_effect_combo.set_selected(1)  # Morph
        page.hw_zone_combo.set_selected(1)    # Zone 0 (power)
        page.hw_tempo_combo.set_selected(1)   # Nhanh (60ms)
        page.hw_color_b_entry.set_text("#FF00FF")

        page.effect_button.emit("clicked")
        self.assertEqual(len(client.calls), 1)
        action, zone, eff, color, color_b, tempo = client.calls[0]
        self.assertEqual(action, "request_effect")
        self.assertEqual(zone, 0)
        self.assertEqual(eff, "morph")
        self.assertEqual(tempo, 60)
        self.assertEqual(color_b, [round(255 * 80 / 100), 0, round(255 * 80 / 100)])

        page.close()

    def test_stadium_hardware_effect_dispatch_and_sync(self):
        class FakeClient:
            def __init__(self):
                self.busy = False
                self.closed = False
                self.calls = []

            def unavailable_reason(self, _target):
                return None

            def request_effect(self, zone, eff, c, cb, tempo, callback):
                self.calls.append(("request_effect", zone, eff, c, cb, tempo))
                return True

            def close(self):
                self.closed = True

        client = FakeClient()
        page = LedPage(self.store, client)

        # Switching to Stadium region automatically sets hardware zone to Stadium (2)
        page.region_buttons["stadium"].set_active(True)
        self.assertEqual(page.hw_zone_combo.get_selected(), 2)
        self.assertEqual(page.effect_button.get_label(), "Nạp vào Stadium")

        # Select Rainbow Wave (index 4) and tempo fast (60ms)
        page.hw_effect_combo.set_selected(4)  # Rainbow
        page.hw_tempo_combo.set_selected(1)   # Nhanh (60ms)

        page.effect_button.emit("clicked")
        self.assertEqual(len(client.calls), 1)
        action, zone, eff, color, color_b, tempo = client.calls[0]
        self.assertEqual(action, "request_effect")
        self.assertEqual(zone, "stadium")
        self.assertEqual(eff, "rainbow")
        self.assertEqual(tempo, 60)

        page.close()

    def test_software_effects_sync_button_dispatches_all_hardware(self):
        class FakeClient:
            def __init__(self):
                self.busy = False
                self.closed = False
                self.calls = []

            def unavailable_reason(self, _target):
                return None

            def request_all(self, kb, ch, callback):
                self.calls.append(("request_all", kb, ch))
                return True

            def close(self):
                self.closed = True

        client = FakeClient()
        page = LedPage(self.store, client)

        self.assertTrue(page.anim_sync_button.get_sensitive())
        page.anim_sync_button.emit("clicked")
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(client.calls[0][0], "request_all")

        page.close()

    def test_stadium_arc_hitbox_filter_and_precise_geometry(self):
        btn12 = self.page.zone_buttons["stadium-12"]
        btn17 = self.page.zone_buttons["stadium-17"]

        self.assertEqual(btn12.get_size_request(), (61, 46))
        self.assertEqual(btn17.get_size_request(), (61, 46))

        # Check named capture click controllers are attached
        ctrls12 = [btn12.observe_controllers().get_item(i) for i in range(btn12.observe_controllers().get_n_items())]
        self.assertTrue(any(c.get_name() == "stadium_arc_hitbox" for c in ctrls12))

        ctrls17 = [btn17.observe_controllers().get_item(i) for i in range(btn17.observe_controllers().get_n_items())]
        self.assertTrue(any(c.get_name() == "stadium_arc_hitbox" for c in ctrls17))

    def test_keyboard_hardware_zone_selection_and_flash_dispatch(self):
        class FakeClient:
            def __init__(self):
                self.busy = False
                self.closed = False
                self.calls = []

            def unavailable_reason(self, _target):
                return None

            def request(self, target, colors, callback):
                self.calls.append(("request", target, colors))
                return True

            def request_effect(self, zone, eff, c, cb, tempo, callback):
                self.calls.append(("request_effect", zone, eff, c, cb, tempo))
                return True

            def close(self):
                self.closed = True

        client = FakeClient()
        page = LedPage(self.store, client)

        # 4 zones in hardware zone model
        self.assertEqual(page.hw_zone_model.get_n_items(), 4)
        self.assertIn("Bàn phím", page.hw_zone_model.get_string(3))

        # Switching to keyboard region sets hw_zone_combo to 3
        page.region_buttons["keyboard"].set_active(True)
        self.assertEqual(page.hw_zone_combo.get_selected(), 3)
        self.assertEqual(page.effect_button.get_label(), "Nạp vào Bàn phím")

        # Emitting click on effect_button dispatches request to keyboard with 84 keys
        page.effect_button.emit("clicked")
        self.assertEqual(len(client.calls), 1)
        action, zone, eff, color, color_b, tempo = client.calls[0]
        self.assertEqual(action, "request_effect")
        self.assertEqual(zone, "keyboard")

        # In English, model has English label
        page.set_language("en")
        self.assertEqual(page.hw_zone_model.get_n_items(), 4)
        self.assertIn("Keyboard", page.hw_zone_model.get_string(3))
        self.assertEqual(page.effect_button.get_label(), "Flash to Keyboard")

        page.close()
