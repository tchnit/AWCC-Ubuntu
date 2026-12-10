import unittest
from unittest.mock import Mock, patch

from awcc_linux import tray as tray_mod


class TrayIndicatorTests(unittest.TestCase):
    def _make_tray(self):
        callbacks = {
            "toggle": Mock(),
            "profile": Mock(),
            "boost": Mock(),
            "stealth": Mock(),
            "quit": Mock(),
        }
        indicator = tray_mod.TrayIndicator(
            on_toggle_window=callbacks["toggle"],
            on_select_profile=callbacks["profile"],
            on_boost=callbacks["boost"],
            on_stealth_led=callbacks["stealth"],
            on_quit=callbacks["quit"],
        )
        return indicator, callbacks

    def test_menu_items_reflect_active_profile_and_language(self):
        indicator, _ = self._make_tray()
        indicator.update(summary="CPU 55°C · GPU 48°C · 2400 RPM", profile="performance", lang="en")
        items = dict(indicator._menu_items())
        self.assertEqual(items[tray_mod._ITEM_PERFORMANCE]["toggle-state"].unpack(), 1)
        self.assertEqual(items[tray_mod._ITEM_BALANCED]["toggle-state"].unpack(), 0)
        self.assertEqual(items[tray_mod._ITEM_QUIT]["label"].unpack(), "Quit")

    def test_menu_actions_dispatch_callbacks(self):
        indicator, callbacks = self._make_tray()
        with patch.object(tray_mod.GLib, "idle_add", side_effect=lambda fn, *a: fn(*a)):
            indicator._dispatch_action(tray_mod._ITEM_TOGGLE)
            indicator._dispatch_action(tray_mod._ITEM_QUIET)
            indicator._dispatch_action(tray_mod._ITEM_BOOST)
            indicator._dispatch_action(tray_mod._ITEM_STEALTH_LED)
            indicator._dispatch_action(tray_mod._ITEM_QUIT)
        callbacks["toggle"].assert_called_once()
        callbacks["profile"].assert_called_once_with("quiet")
        callbacks["boost"].assert_called_once()
        callbacks["stealth"].assert_called_once()
        callbacks["quit"].assert_called_once()

    def test_start_degrades_cleanly_when_watcher_missing(self):
        indicator, _ = self._make_tray()
        fake_bus = Mock()
        fake_bus.call_sync.return_value = Mock(unpack=Mock(return_value=(False,)))
        with patch.object(tray_mod.Gio, "bus_get_sync", return_value=fake_bus):
            self.assertFalse(indicator.start())
            self.assertFalse(indicator.active)

    def test_start_unregisters_dbus_objects_when_watcher_registration_fails(self):
        indicator, _ = self._make_tray()
        fake_bus = Mock()
        fake_bus.register_object.side_effect = [101, 202]
        fake_bus.call_sync.side_effect = [
            Mock(unpack=Mock(return_value=(True,))),
            tray_mod.GLib.Error("watcher failed"),
        ]
        with patch.object(tray_mod.Gio, "bus_get_sync", return_value=fake_bus):
            self.assertFalse(indicator.start())
        self.assertFalse(indicator.active)
        self.assertIsNone(indicator._bus)
        fake_bus.unregister_object.assert_any_call(101)
        fake_bus.unregister_object.assert_any_call(202)

    def test_top_bar_label_exposes_xayatana_property_and_signal(self):
        indicator, _ = self._make_tray()
        fake_bus = Mock()
        indicator._bus = fake_bus
        indicator.active = True
        indicator.update(label="CPU 24% 58°C | GPU 12% 46°C", summary="CPU 24% 58°C · 2400 RPM")
        self.assertEqual(
            indicator._handle_sni_prop(None, None, None, None, "XAyatanaLabel").unpack(),
            "CPU 24% 58°C | GPU 12% 46°C",
        )
        self.assertTrue(indicator._handle_sni_prop(None, None, None, None, "XAyatanaLabelGuide").unpack())
        signal_names = [call.args[3] for call in fake_bus.emit_signal.call_args_list]
        self.assertIn("XAyatanaNewLabel", signal_names)
        self.assertIn("NewToolTip", signal_names)


if __name__ == "__main__":
    unittest.main()
