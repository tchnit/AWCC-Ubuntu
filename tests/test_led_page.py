"""Lighting preview has no device transport or persistent side effects."""
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from awcc_linux.led_page import (Adw, Gdk, Gtk, LedPage, KEYBOARD_GLYPHS,
                                 KEYBOARD_FUNCTIONS, KEYBOARD_ICONS, KEYBOARD_ROWS,
                                 STADIUM_LAYOUT)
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
        self.assertEqual([row[-1][0] for row in KEYBOARD_ROWS], ["Del", "Vol+", "Vol−", "Mute", "Mic", "→"])
        for row_index, row in enumerate(KEYBOARD_ROWS):
            column = 0
            for index, (label, width) in enumerate(row):
                button = self.page.zone_buttons[f"key-{row_index}-{index}"]
                if label in KEYBOARD_ICONS:
                    self.assertEqual(button.get_child().get_icon_name(), KEYBOARD_ICONS[label])
                elif label in KEYBOARD_FUNCTIONS:
                    self.assertIsInstance(button.get_child(), Gtk.Box)
                    self.assertIn(KEYBOARD_FUNCTIONS[label][2], button.get_tooltip_text())
                else:
                    self.assertEqual(button.get_label(), KEYBOARD_GLYPHS.get(label, label))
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
                                      "F10": "−", "F11": "+"})

    def test_regions_and_verified_stadium_order_no_touchpad(self):
        self.assertEqual(set(self.page.region_buttons), {"keyboard", "power", "lid", "stadium"})
        self.assertIsNotNone(self.page.rear_preview.get_parent())
        self.assertFalse(self.page.rear_mark.get_focusable())
        self.assertFalse(self.page.rear_mark.get_can_target())
        self.assertFalse(self.page.rear_ports.get_focusable())
        self.assertFalse(self.page.rear_ports.get_can_target())
        self.assertEqual(self.page.logo_preview.get_size_request(), (36, 36))
        self.assertEqual(self.page.logo_preview.get_paintable().get_width(), 36)
        self.assertEqual(self.page.logo_preview.get_paintable().get_height(), 36)
        self.assertFalse(self.page.logo_preview.get_can_target())
        self.page.region_buttons["stadium"].set_active(True)
        self.assertEqual(self.page.selected, {f"stadium-{zone}" for zone in range(10, 20)})
        self.assertEqual([item[0] for item in STADIUM_LAYOUT], list(range(10, 20)))
        for zone, column, row in STADIUM_LAYOUT:
            button = self.page.zone_buttons[f"stadium-{zone}"]
            self.assertEqual(button.get_label(), str(zone))
            self.assertEqual(self.page.stadium_grid.query_child(button), (column, row, 1, 1))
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
