"""GTK integration: fake transports, read-only backend, temporary settings.

Skipped if no display is available. Never invoke a real profile client write.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import threading
import time
import subprocess
import unittest
from unittest.mock import Mock, patch

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gsk", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gsk, Gtk

from awcc_linux.backend import HardwareBackend
from awcc_linux.models import AwccFan, Fan, Temperature
from awcc_linux.resource_telemetry import DashboardSnapshot, ResourceMetrics
from awcc_linux.power_profiles import PowerProfilesState
from awcc_linux.presets import PRESETS_BY_KEY
from awcc_linux.settings import ACCENT_OPTIONS, HISTORY_OPTIONS, REFRESH_OPTIONS, AppSettings, SettingsStore
from awcc_linux.ui import CSS, Dashboard, FanRow, MainWindow, scroll_restore_target
from awcc_linux.fan_client import FanClientState
from awcc_linux.telemetry_history import HISTORY_CLOCK
from awcc_linux.history_chart import TEMPERATURE_COLORS

Gtk.init_check()


class ScrollRestoreTargetTests(unittest.TestCase):
    def test_middle_position_is_preserved_and_clamped(self) -> None:
        self.assertEqual(scroll_restore_target(240, 1000, 300, False), 240)
        self.assertEqual(scroll_restore_target(900, 1000, 300, False), 700)

    def test_bottom_position_stays_at_new_bottom(self) -> None:
        self.assertEqual(scroll_restore_target(700, 1200, 300, True), 900)


def descendants(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from descendants(child)
        child = child.get_next_sibling()


def cards(box):
    return [child.get_child() for child in descendants(box) if isinstance(child, Gtk.FlowBoxChild)]


@unittest.skipUnless(Gdk.Display.get_default() is not None, "GTK display unavailable")
class DashboardControlTests(unittest.TestCase):
    def setUp(self) -> None:
        Adw.init()
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        display = Gdk.Display.get_default()
        Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.addCleanup(Gtk.StyleContext.remove_provider_for_display, display, provider)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = Mock(available=True, busy=False)
        self.power = Mock(busy=False)
        self.power.state = PowerProfilesState(
            True, "balanced", ("power-saver", "balanced", "performance")
        )
        self.power.refresh.return_value = self.power.state
        state = HardwareBackend().snapshot()
        self.state = replace(
            state, model="Alienware x17 R1", bios_version="1.27.0",
            profile=replace(state.profile, current="balanced", choices=(
                "low-power", "quiet", "balanced", "balanced-performance", "performance", "custom"
            )),
        )
        self.backend = Mock()
        self.backend.snapshot.return_value = self.state
        self.notify = Mock()
        self.max_speed = Mock(busy=False, unavailable_reason=None)
        self.resources = Mock()
        self.resources.read.return_value = ResourceMetrics(2500, 15, 1200, 35, 8 * 1024 ** 3, 16 * 1024 ** 3, 5000, 2400, 12)
        class InlinePoller:
            def __init__(poller, reader, dispatch):
                poller.reader = reader
            def request(poller, success, failure):
                success(poller.reader())
                return True
            def close(poller):
                pass
        with patch("awcc_linux.ui.ProfileClient", return_value=self.profile), patch(
            "awcc_linux.ui.PowerProfilesClient", return_value=self.power
        ), patch("awcc_linux.ui.MaxSpeedClient", return_value=self.max_speed), patch("awcc_linux.ui.SnapshotPoller", InlinePoller):
            self.dashboard = Dashboard(
                self.backend, self.notify, SettingsStore(Path(self.temp.name) / "settings.json"), self.resources
            )
        self.addCleanup(self.dashboard.close)

    def test_led_tab_and_five_tab_navigation_fit_narrow_window_without_writes(self):
        self.dashboard.sections.set_visible_child_name("led")
        window = Gtk.Window()
        window.set_default_size(480, 780)
        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        shell.append(self.dashboard.navigation)
        shell.append(self.dashboard)
        window.set_child(shell)
        window.present()
        self.addCleanup(window.destroy)
        for _ in range(30):
            while GLib.MainContext.default().pending():
                GLib.MainContext.default().iteration(False)
            time.sleep(.005)
        self.assertEqual(window.get_width(), 480)
        self.assertLessEqual(self.dashboard.navigation.get_width(), 480)
        self.assertLessEqual(self.dashboard.led_page.get_width(), 480)
        self.dashboard.led_page.hex_entry.set_text("#00E5D0")
        self.profile.set_profile.assert_not_called()
        self.power.set_platform_profile.assert_not_called()
        self.max_speed.request.assert_not_called()

    def test_led_profile_lighting_sync_round_trip_and_render(self):
        self.assertFalse(self.dashboard.settings.sync_profile_lighting)
        self.assertFalse(self.dashboard.led_page.sync_switch.get_active())

        # Toggle sync switch in LED page
        self.dashboard.led_page.sync_switch.set_active(True)
        self.assertTrue(self.dashboard.settings.sync_profile_lighting)
        saved = self.dashboard.settings_store.load()
        self.assertTrue(saved.sync_profile_lighting)

        # Rendering a performance state updates LED colors to Red
        state = replace(self.state, profile=replace(self.state.profile, current="performance"))
        self.dashboard._render(state)
        self.assertEqual(self.dashboard.led_page.hex_entry.get_text(), "#FF0000")

        # Rendering a quiet state updates LED colors to Cyan
        state_quiet = replace(self.state, profile=replace(self.state.profile, current="quiet"))
        self.dashboard._render(state_quiet)
        self.assertEqual(self.dashboard.led_page.hex_entry.get_text(), "#00E5D0")

        # Disabling sync switch stops updates
        self.dashboard.led_page.sync_switch.set_active(False)
        self.assertFalse(self.dashboard.settings.sync_profile_lighting)
        self.assert_no_hardware_requests()

    def test_max_speed_is_explicit_one_shot_and_does_not_request_custom_or_extra_reads(self):
        self.dashboard.max_speed_client = Mock(busy=False, unavailable_reason=None)
        state = replace(self.state, fans=tuple(Fan(i, "fan", 3000, pwm_enable=2) for i in range(1, 5)))
        self.dashboard.last_snapshot = state
        self.dashboard._render(state)
        self.dashboard.max_speed_client.request.assert_not_called()
        self.backend.reset_mock()
        self.assertTrue(self.dashboard.max_speed_button.get_sensitive())
        self.assertTrue(self.dashboard.max_speed_button.is_ancestor(self.dashboard.sections.get_child_by_name("fans")))
        self.dashboard.max_speed_button.emit("clicked")
        self.dashboard.max_speed_client.request.assert_called_once()
        self.backend.snapshot.assert_not_called()
        self.profile.set_profile.assert_not_called()
        self.power.set_platform_profile.assert_not_called()
        from awcc_linux.privileged import ClientResult
        self.dashboard._max_speed_finished(ClientResult(True, "Đã gửi, không hậu kiểm"))
        self.backend.snapshot.assert_not_called()

    def test_max_speed_busy_unavailable_and_stale_block_without_touching_profile(self):
        self.dashboard.max_speed_client = Mock(busy=False, unavailable_reason="helper missing")
        self.dashboard._render(self.state)
        self.assertFalse(self.dashboard.max_speed_button.get_sensitive())
        self.dashboard.max_speed_button.emit("clicked")
        self.dashboard.max_speed_client.request.assert_not_called()
        self.dashboard.max_speed_client.unavailable_reason = None
        self.dashboard.max_speed_client.busy = True
        self.assertTrue(self.dashboard._profile_change_busy())
        self.assertFalse(self.dashboard._set_profile("quiet", Mock()))
        self.profile.set_profile.assert_not_called()
        self.dashboard.max_speed_client.busy = False
        self.dashboard.snapshot_deadline = 0
        self.dashboard.max_speed_button.emit("clicked")
        self.dashboard.max_speed_client.request.assert_not_called()

    def test_nitro_boost_is_centered_round_and_directly_below_four_fan_gauges(self):
        self.assertIs(self.dashboard.fan_gauges.get_next_sibling(), self.dashboard.max_speed_panel)
        self.assertIs(self.dashboard.max_speed_panel.get_next_sibling(), self.dashboard.fan_history_chart)
        self.assertEqual(self.dashboard.max_speed_frame.get_halign(), Gtk.Align.CENTER)
        self.assertTrue(self.dashboard.max_speed_button.has_css_class("nitro-boost"))
        self.dashboard.sections.set_visible_child_name("fans")
        window = Gtk.Window()
        self.addCleanup(window.destroy)
        window.set_default_size(480, 900)
        window.set_child(self.dashboard)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(200, lambda: loop.quit() or False)
        loop.run()
        button = self.dashboard.max_speed_button
        self.assertEqual(button.get_width(), button.get_height())
        self.assertGreaterEqual(button.get_width(), 140)
        self.assertLess(button.get_width(), 440)
        button.grab_focus()
        self.assertIs(window.get_focus(), button)
        self.assert_no_hardware_requests()

    def test_nitro_motion_respects_user_system_and_busy_state_without_requests(self):
        system = Gtk.Settings.get_default()
        previous = system.get_property("gtk-enable-animations")
        self.addCleanup(system.set_property, "gtk-enable-animations", previous)
        self.dashboard.max_speed_client = Mock(busy=False, unavailable_reason=None)
        self.dashboard.max_speed_button.set_sensitive(True)
        system.set_property("gtk-enable-animations", True)
        self.dashboard.settings = replace(self.dashboard.settings, animate_fans=True)
        self.dashboard._sync_max_speed_motion()
        self.assertTrue(self.dashboard.max_speed_button.has_css_class("nitro-motion"))
        for user_motion, system_motion, busy in ((False, True, False), (True, False, False), (True, True, True)):
            self.dashboard.settings = replace(self.dashboard.settings, animate_fans=user_motion)
            system.set_property("gtk-enable-animations", system_motion)
            self.dashboard.max_speed_client.busy = busy
            self.dashboard._sync_max_speed_motion()
            self.assertFalse(self.dashboard.max_speed_button.has_css_class("nitro-motion"))
        self.dashboard.max_speed_client.request.assert_not_called()
        self.assert_no_hardware_requests()

    def test_nitro_uses_selected_accent_in_both_themes_without_hardware_requests(self):
        self.backend.snapshot.reset_mock()
        self.resources.read.reset_mock()
        for theme, color_index in ((2, 3), (1, 2)):
            self.dashboard.theme_row.set_selected(theme)
            for index, palette in enumerate(ACCENT_OPTIONS):
                self.dashboard.color_row.set_selected(index)
                found, actual = self.dashboard.max_speed_button.get_style_context().lookup_color("accent_color")
                self.assertTrue(found)
                expected = Gdk.RGBA()
                expected.parse(palette[color_index])
                for channel in ("red", "green", "blue"):
                    self.assertAlmostEqual(getattr(actual, channel), getattr(expected, channel), places=5)
        nitro_css = CSS.split(b".nitro-panel", 1)[1].split(b".metric-card", 1)[0]
        self.assertNotIn(b"#", nitro_css)
        self.assertIn(b"@accent_bg_color", nitro_css)
        self.backend.snapshot.assert_not_called()
        self.resources.read.assert_not_called()
        self.assert_no_hardware_requests()

    def test_nitro_has_no_visible_notes_but_preserves_disabled_reason_tooltip(self):
        self.assertIs(self.dashboard.max_speed_panel.get_first_child(), self.dashboard.max_speed_frame)
        self.assertIsNone(self.dashboard.max_speed_frame.get_next_sibling())
        self.dashboard.max_speed_client = Mock(busy=False, unavailable_reason="Helper cần cập nhật")
        self.dashboard._render_max_speed(self.state)
        self.assertFalse(self.dashboard.max_speed_button.get_sensitive())
        self.assertEqual(self.dashboard.max_speed_button.get_tooltip_text(), "Helper cần cập nhật")
        self.dashboard.max_speed_client.request.assert_not_called()

    def test_nitro_css_parses_without_errors(self):
        errors = []
        provider = Gtk.CssProvider()
        provider.connect("parsing-error", lambda *args: errors.append(args[-1]))
        provider.load_from_data(CSS)
        self.assertEqual(errors, [])

    def test_fan_displays_belong_only_to_fans_page_and_keep_shared_history(self):
        overview = self.dashboard.sections.get_child_by_name("overview")
        fans = self.dashboard.sections.get_child_by_name("fans")
        self.assertEqual(set(self.dashboard.monitor_gauges.gauges),
                         {("usage", name) for name in ("CPU", "iGPU", "GPU", "RAM")})
        self.assertNotIn("fans", self.dashboard.history_chart.charts)
        self.assertTrue(self.dashboard.monitor_gauges.is_ancestor(overview))
        for widget in (self.dashboard.fan_gauges, self.dashboard.fan_history_chart,
                       self.dashboard.fans_card, self.dashboard.fan_list):
            self.assertTrue(widget.is_ancestor(fans))
            self.assertFalse(widget.is_ancestor(overview))
        self.assertIs(self.dashboard.fan_history_chart.history, self.dashboard.history_chart.history)
        count = len(self.dashboard.history_chart.history.samples)
        self.dashboard.fan_history_chart.refresh(False)
        self.assertEqual(len(self.dashboard.history_chart.history.samples), count)
        self.assert_no_hardware_requests()

    def test_fan_animation_follows_rpm_freshness_and_system_motion_preference(self):
        settings = Gtk.Settings.get_default()
        old = settings.get_property("gtk-enable-animations")
        self.addCleanup(settings.set_property, "gtk-enable-animations", old)
        settings.set_property("gtk-enable-animations", True)
        panel = self.dashboard.fan_gauges
        state = replace(self.state, awcc_fans=(AwccFan(1, "CPU Fan", 2000, None, None, 0),))
        panel.refresh(state, False)
        gauge = panel.gauges[("AWCC", 1)]
        self.assertTrue(gauge.ring.running)
        self.assertEqual(gauge.ring.tick_id, 0)
        self.assertIsNone(gauge.ring.fraction)
        tick = gauge.ring.tick_id
        panel.refresh(state, False)
        self.assertEqual(gauge.ring.tick_id, tick)
        panel.refresh(state, True)
        self.assertFalse(gauge.ring.running)
        self.assertEqual(gauge.ring.tick_id, 0)
        self.assertEqual(gauge.value_label.get_text(), "—")
        for value in (0, None, float("nan")):
            gauge.update(value, 5000, "fixture", False)
            self.assertFalse(gauge.ring.running)
            self.assertEqual(gauge.ring.tick_id, 0)
        settings.set_property("gtk-enable-animations", False)
        gauge.update(2000, 5000, "fixture", False)
        self.assertTrue(gauge.ring.running)
        self.assertEqual(gauge.ring.tick_id, 0)
        self.assertEqual(gauge.ring.angle, 0)
        self.assertEqual(gauge.value_label.get_text(), "2000")
        settings.set_property("gtk-enable-animations", True)
        gauge.update(2000, 5000, "fixture", False)
        self.assertEqual(gauge.ring.tick_id, 0)
        for temperature in self.dashboard.monitor_gauges.gauges.values():
            self.assertFalse(temperature.ring.running)
            self.assertEqual(temperature.ring.tick_id, 0)
        self.assert_no_hardware_requests()

    def test_ring_speed_scales_with_rpm_without_moving_value_or_drawing_fan_icon(self):
        settings = Gtk.Settings.get_default()
        old = settings.get_property("gtk-enable-animations")
        self.addCleanup(settings.set_property, "gtk-enable-animations", old)
        settings.set_property("gtk-enable-animations", True)
        state = replace(self.state, awcc_fans=(AwccFan(1, "CPU Fan", 2000, None, 5000, 0),))
        self.dashboard.fan_gauges.refresh(state, False)
        gauge = self.dashboard.fan_gauges.gauges[("AWCC", 1)]
        ring = gauge.ring
        frame = Mock()
        frame.get_frame_time.return_value = 0
        ring._animate(ring, frame)
        frame.get_frame_time.return_value = 100000
        ring._animate(ring, frame)
        slow = ring.angle
        ring.rpm = 4000
        frame.get_frame_time.return_value = 200000
        ring._animate(ring, frame)
        self.assertAlmostEqual(ring.angle - slow, 2 * slow)
        self.assertEqual(gauge.value_label.get_text(), "2000")
        self.assertGreater(slow, 0)
        ring.angle = 0
        surface = ring.render(128)
        scale = ring.get_scale_factor()
        self.assertEqual(memoryview(surface.get_data()).cast("B")[97 * scale * surface.get_stride() + 64 * scale * 4 + 3], 0)
        pixels = bytes(surface.get_data())
        ring.angle = .4
        self.assertNotEqual(bytes(ring.render(128).get_data()), pixels)
        self.assert_no_hardware_requests()

    def test_fan_dashes_cover_all_360_degrees_with_only_uniform_small_gaps(self):
        import math
        state = replace(self.state, awcc_fans=(AwccFan(1, "CPU Fan", 5000, None, 5000, 0),))
        self.dashboard.fan_gauges.refresh(state, False)
        ring = self.dashboard.fan_gauges.gauges[("AWCC", 1)].ring
        scale = ring.get_scale_factor()
        for fraction in (None, 0, .5, 1):
            ring.fraction = fraction
            ring.angle = 0
            surface = ring.render(256)
            data = memoryview(surface.get_data()).cast("B")
            for index in range(40):
                for offset, filled in ((.36, True), (.86, False)):
                    radians = math.radians(120) + (index + offset) * math.tau / 40
                    x = round((128 + 119 * math.cos(radians)) * scale)
                    y = round((128 + 119 * math.sin(radians)) * scale)
                    alpha = data[y * surface.get_stride() + x * 4 + 3]
                    if filled:
                        self.assertGreater(alpha, 0)
                    else:
                        self.assertEqual(alpha, 0)
        first = bytes(surface.get_data())
        ring.angle = .4
        self.assertNotEqual(bytes(ring.render(256).get_data()), first)
        self.assert_no_hardware_requests()

    def test_fan_ring_rotates_only_on_visible_fans_page(self):
        settings = Gtk.Settings.get_default()
        old = settings.get_property("gtk-enable-animations")
        self.addCleanup(settings.set_property, "gtk-enable-animations", old)
        settings.set_property("gtk-enable-animations", True)
        state = replace(self.state, awcc_fans=(AwccFan(1, "CPU Fan", 2000, None, 5000, 0),))
        self.backend.snapshot.return_value = state
        self.dashboard.refresh()
        self.dashboard.sections.set_visible_child_name("fans")
        window = Gtk.Window()
        self.addCleanup(window.destroy)
        window.set_child(self.dashboard)
        window.present()
        ring = self.dashboard.fan_gauges.gauges[("AWCC", 1)].ring
        def frames():
            loop = GLib.MainLoop()
            GLib.timeout_add(180, lambda: loop.quit() or False)
            loop.run()
        frames()
        self.assertNotEqual(ring.tick_id, 0)
        tick = ring.tick_id
        self.dashboard.fan_gauges.refresh(state, False)
        self.assertEqual(ring.tick_id, tick)
        first = ring.angle
        pixels = bytes(ring.render(128).get_data())
        frames()
        self.assertNotEqual(ring.angle, first)
        self.assertNotEqual(bytes(ring.render(128).get_data()), pixels)
        self.dashboard.sections.set_visible_child_name("overview")
        frames()
        hidden = ring.angle
        frames()
        self.assertEqual(ring.angle, hidden)
        self.assertFalse(ring.get_mapped())
        self.assertEqual(ring.tick_id, 0)
        self.dashboard.sections.set_visible_child_name("fans")
        frames()
        self.assertNotEqual(ring.angle, hidden)
        settings.set_property("gtk-enable-animations", False)
        frames()
        self.assertEqual(ring.tick_id, 0)
        self.assertEqual(ring.angle, 0)
        self.assert_no_hardware_requests()

    def test_gauges_show_resource_percentages_and_actual_fan_rpm_without_writes(self):
        state = replace(self.state, temperatures=(Temperature(1, "CPU", 69), Temperature(2, "GPU", 57)),
                        awcc_fans=(AwccFan(1, "CPU Fan", 2300, None, 5000, 46),))
        self.backend.snapshot.return_value = state
        self.dashboard.refresh()
        monitor, fans = self.dashboard.monitor_gauges, self.dashboard.fan_gauges
        for label, value in (("CPU", 15), ("iGPU", 12), ("GPU", 35), ("RAM", 50)):
            gauge = monitor.gauges[("usage", label)]
            self.assertEqual(gauge.value_label.get_text(), str(value))
            self.assertEqual(gauge.unit, "%")
            self.assertAlmostEqual(gauge.ring.fraction, value / 100)
            self.assertFalse(gauge.ring.segmented)
            self.assertEqual(gauge.ring.tick_id, 0)
        self.assertEqual(set(monitor.gauges), {("usage", name) for name in ("CPU", "iGPU", "GPU", "RAM")})
        gauge = fans.gauges[("AWCC", 1)]
        self.assertEqual(gauge.value_label.get_text(), "2300")
        self.assertEqual(gauge.unit, "RPM")
        self.assertAlmostEqual(gauge.ring.fraction, .46)
        self.assertIn("46% mốc tham chiếu", gauge.detail_label.get_text())
        self.assertEqual(gauge.get_accessible_role(), Gtk.AccessibleRole.IMG)
        self.assert_no_hardware_requests()

    def test_missing_stale_and_invalid_gauge_values_do_not_fabricate_percent(self):
        state = replace(self.state, temperatures=(), awcc_fans=(
            AwccFan(1, "CPU Fan", 0, None, None, 0),
            AwccFan(2, "GPU Fan", None, None, 5000, 0),
            AwccFan(3, "CPU Fan", 6000, None, 5000, 0),))
        self.dashboard.monitor_gauges.refresh(state, False)
        self.assertEqual(self.dashboard.monitor_gauges.gauges[("usage", "CPU")].value_label.get_text(), "—")
        panel = self.dashboard.fan_gauges
        panel.refresh(state, False)
        self.assertEqual(panel.gauges[("AWCC", 1)].value_label.get_text(), "0")
        self.assertIsNone(panel.gauges[("AWCC", 1)].ring.fraction)
        self.assertNotIn("%", panel.gauges[("AWCC", 1)].detail_label.get_text())
        self.assertEqual(panel.gauges[("AWCC", 2)].value_label.get_text(), "—")
        self.assertAlmostEqual(panel.gauges[("AWCC", 3)].ring.fraction, 1.2)
        for value in (float("nan"), float("inf"), -1):
            gauge = panel.gauges[("AWCC", 1)]
            gauge.update(value, 5000, "fixture", False)
            self.assertEqual(gauge.value_label.get_text(), "—")
            self.assertIsNone(gauge.ring.fraction)
        panel.refresh(state, True)
        for gauge in panel.gauges.values():
            self.assertEqual(gauge.value_label.get_text(), "—")
            self.assertEqual(gauge.detail_label.get_text(), "Dữ liệu cũ")
            self.assertIsNone(gauge.ring.fraction)
        self.assert_no_hardware_requests()

    def test_resource_dials_preserve_zero_reject_invalid_values_and_keep_widgets(self):
        panel = self.dashboard.monitor_gauges
        gauge = panel.gauges[("usage", "CPU")]
        resources = ResourceMetrics(cpu_percent=0, igpu_percent=100, gpu_percent=0,
                                   ram_used_bytes=0, ram_total_bytes=100)
        panel.refresh(self.state, False, resources)
        self.assertIs(panel.gauges[("usage", "CPU")], gauge)
        for name, value in (("CPU", "0"), ("iGPU", "100"), ("GPU", "0"), ("RAM", "0")):
            self.assertEqual(panel.gauges[("usage", name)].value_label.get_text(), value)
        panel.refresh(self.state, False, replace(resources, cpu_percent=float("nan"),
                      igpu_percent=101, gpu_percent=-1, ram_total_bytes=0))
        for dial in panel.gauges.values():
            self.assertEqual(dial.value_label.get_text(), "—")
            self.assertIsNone(dial.ring.fraction)
        panel.refresh(self.state, True, resources)
        for dial in panel.gauges.values():
            self.assertEqual(dial.value_label.get_text(), "—")
            self.assertEqual(dial.detail_label.get_text(), "Dữ liệu cũ")
        self.dashboard.color_row.set_selected(2)
        self.assertEqual(gauge.value_label.get_text(), "15")
        self.assert_no_hardware_requests()

    def test_gauge_widgets_are_reused_and_provider_changes_remove_old_channels(self):
        panel = self.dashboard.fan_gauges
        state = replace(self.state, awcc_fans=(AwccFan(1, "CPU Fan", 2300, None, 5000, 0),))
        panel.refresh(state, False)
        gauge = panel.gauges[("AWCC", 1)]
        panel.refresh(state, False)
        self.assertIs(panel.gauges[("AWCC", 1)], gauge)
        panel.refresh(replace(state, awcc_fans=(), fans=(Fan(1, "CPU Fan", 2000),)), False)
        self.assertEqual(set(panel.gauges), {("dell_smm", 1)})
        self.assertEqual(panel.gauges[("dell_smm", 1)].value_label.get_text(), "2000")
        self.assertIsNone(panel.gauges[("dell_smm", 1)].ring.fraction)
        panel.refresh(replace(state, awcc_fans=(), fans=()), False)
        self.assertFalse(panel.gauges)
        self.assert_no_hardware_requests()

    def test_gauge_rings_render_at_narrow_large_text_size_without_gi_cairo(self):
        panel = self.dashboard.monitor_gauges
        panel.refresh(replace(self.state, temperatures=(Temperature(1, "CPU", 69),),
                      awcc_fans=(AwccFan(1, "CPU Fan", 2300, None, 5000, 0),)), False)
        window = Gtk.Window()
        self.addCleanup(window.destroy)
        old_dpi = Gtk.Settings.get_default().get_property("gtk-xft-dpi")
        self.addCleanup(Gtk.Settings.get_default().set_property, "gtk-xft-dpi", old_dpi)
        Gtk.Settings.get_default().set_property("gtk-xft-dpi", 144 * 1024)
        window.set_default_size(480, 520)
        window.set_child(self.dashboard)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        self.assertEqual(window.get_width(), 480)
        for gauge in panel.gauges.values():
            self.assertLessEqual(gauge.get_width(), 480)
            for fraction in (None, 0, .5, 1.2):
                gauge.ring.fraction = fraction
                surface = gauge.ring.render(148)
                self.assertTrue(any(memoryview(surface.get_data()).cast("B")))
        snapshot = Gtk.Snapshot()
        panel.gauges[("usage", "CPU")].ring.do_snapshot(snapshot)
        self.assertIsNotNone(snapshot.to_node())
        self.assert_no_hardware_requests()

    def test_refresh_preserves_control_and_sensor_widgets(self):
        card = self.profile_card("Cân bằng")
        sensor_card = next(iter(self.dashboard.sensor_cards.values()))
        self.dashboard.refresh()
        self.assertIs(self.profile_card("Cân bằng"), card)
        self.assertIs(next(iter(self.dashboard.sensor_cards.values())), sensor_card)

    def test_resource_charts_share_history_without_extra_reads_or_writes(self):
        monitor = self.dashboard.history_chart
        count = len(monitor.history.samples)
        self.backend.snapshot.reset_mock()
        self.resources.read.reset_mock()
        self.assertEqual(list(monitor.charts), ["cpu", "memory", "gpu", "temperature"])
        for name, chart in monitor.charts.items():
            self.assertTrue(chart.get_visible())
            self.assertIs(chart.history, monitor.history)
            self.assertEqual(chart.plot.group, name)
        monitor.refresh(False)
        self.assertEqual(len(monitor.history.samples), count)
        self.backend.snapshot.assert_not_called()
        self.resources.read.assert_not_called()
        self.assert_no_hardware_requests()

    def test_cpu_gpu_resource_charts_distinguish_load_from_frequency(self):
        monitor = self.dashboard.history_chart
        monitor.history.samples.clear()
        now = time.clock_gettime(HISTORY_CLOCK)
        monitor.history.append(DashboardSnapshot(self.state, ResourceMetrics(
            cpu_mhz=2500, cpu_max_mhz=5000, cpu_percent=15,
            gpu_mhz=1200, gpu_max_mhz=2400, gpu_percent=35)), now)
        monitor.refresh(False)
        self.assertEqual(monitor.charts["cpu"].plot.latest(), {"Tải CPU": 15, "Xung CPU": 50})
        self.assertEqual(monitor.charts["gpu"].plot.latest(), {"Tải GPU": 35, "Xung GPU": 50})
        monitor.refresh(True)
        for chart in monitor.charts.values():
            for label in chart.legend_labels.values():
                self.assertIn("—", label.get_text())
        self.assert_no_hardware_requests()

    def test_cached_render_and_menu_changes_do_not_append_chart_samples(self):
        chart = self.dashboard.history_chart
        count = len(chart.history.samples)
        self.dashboard.poller = Mock()
        for name in ("modes", "overview", "fans", "settings"):
            self.dashboard.sections.set_visible_child_name(name)
            self.dashboard.refresh()
        self.assertEqual(len(chart.history.samples), count)
        self.assert_no_hardware_requests()

    def test_chart_records_fresh_values_but_delayed_and_failed_samples_make_gaps(self):
        chart = self.dashboard.history_chart
        chart.history.samples.clear()
        snapshot = DashboardSnapshot(replace(self.state, captured_at=datetime.now().astimezone()),
                                     ResourceMetrics(cpu_mhz=3000, gpu_mhz=None, cpu_max_mhz=5000))
        self.dashboard._snapshot_ready(snapshot)
        self.assertEqual(chart.history.samples[-1][1]["frequency"], {"CPU": 60, "GPU": None})
        self.assertIn("—", chart.charts["gpu"].legend_labels["Xung GPU"].get_text())
        delayed = replace(snapshot, hardware=replace(snapshot.hardware,
                          captured_at=snapshot.hardware.captured_at - timedelta(minutes=5)))
        self.dashboard._snapshot_ready(delayed)
        self.assertEqual(chart.history.samples[-1][1], {})
        self.assertTrue(chart.stale)
        self.assertIn("Dữ liệu cũ", chart.status_label.get_text())
        self.dashboard._snapshot_failed("fixture reader failure")
        self.assertEqual(chart.history.samples[-1][1], {})
        self.assert_no_hardware_requests()

    def test_temperature_colors_are_distinct_stable_and_curves_render_solid(self):
        chart = self.dashboard.history_chart.charts["temperature"]
        state = replace(self.state, temperatures=(Temperature(1, "CPU", 25),
            Temperature(2, "GPU", 40), Temperature(3, "SODIMM", 55), Temperature(4, "Other", 70)))
        history = self.dashboard.history_chart.history
        history.samples.clear()
        now = time.clock_gettime(HISTORY_CLOCK)
        for index in range(13):
            history.append(DashboardSnapshot(state, self.resources.read()), now - 60 + index * 5)
        chart.refresh(False)
        expected = dict(zip(("CPU", "GPU", "SODIMM", "Other"), TEMPERATURE_COLORS))
        for index, (label, color) in enumerate(expected.items()):
            self.assertEqual(chart.plot.series_color(label, index), color)
            self.assertIn(color, chart.legend_labels[label].get_label())
            self.assertTrue(chart.legend_labels[label].get_text().startswith("━━"))
        pixels = bytes(chart.plot.render(900, 150, now).get_data())
        from collections import Counter
        opaque = Counter(pixels[index:index + 3] for index in range(0, len(pixels), 4)
                         if pixels[index + 3] == 255)
        for color in TEMPERATURE_COLORS:
            bgr = bytes.fromhex(color[5:7] + color[3:5] + color[1:3])
            # Other traces' translucent fills slightly tint earlier strokes.
            self.assertGreater(sum(count for pixel, count in opaque.items()
                if max(abs(a - b) for a, b in zip(pixel, bgr)) <= 35), 700)
        self.dashboard.color_row.set_selected(2)
        self.assertEqual(chart.plot.colors, TEMPERATURE_COLORS)
        self.assertEqual(chart.plot.series_color("SODIMM", 0), expected["SODIMM"])
        for section in self.dashboard.history_chart.charts.values():
            for label in section.legend_labels.values():
                self.assertTrue(label.get_text().startswith("━━"))
        self.assert_no_hardware_requests()

    def test_chart_renders_all_groups_without_gi_cairo_bridge(self):
        chart = self.dashboard.history_chart
        now = time.clock_gettime(HISTORY_CLOCK)
        chart.history.samples.clear()
        chart.history.append(DashboardSnapshot(self.state, self.resources.read()), now - 5)
        chart.history.append(DashboardSnapshot(self.state, ResourceMetrics(cpu_mhz=0, cpu_max_mhz=5000)), now)
        for section in chart.charts.values():
            surface = section.plot.render(280, 150, now)
            self.assertEqual((surface.get_width(), surface.get_height()), (280, 150))
            self.assertTrue(any(memoryview(surface.get_data()).cast("B")))
            self.assertEqual(section.plot.get_accessible_role(), Gtk.AccessibleRole.IMG)
        chart.history.samples.clear()
        chart.refresh(False)
        self.assertIn("Đang thu thập mẫu", chart.status_label.get_text())

    def test_chart_clock_includes_suspend_without_changing_control_deadlines(self):
        chart = self.dashboard.history_chart
        chart.history.samples.clear()
        snapshot = DashboardSnapshot(replace(self.state, captured_at=datetime.now().astimezone()), self.resources.read())
        with patch("awcc_linux.ui.time.monotonic", return_value=1000), patch(
            "awcc_linux.ui.time.clock_gettime", return_value=1000000
        ) as clock:
            self.dashboard._snapshot_ready(snapshot)
            clock.assert_called_with(HISTORY_CLOCK)
            self.assertGreater(chart.history.samples[-1][0], 999999)
            self.assertFalse(self.dashboard.snapshot_stale)
            self.assertLess(self.dashboard.snapshot_deadline, 1011)

    def test_resource_charts_are_accessible_and_snapshot_is_renderable_at_narrow_width(self):
        window = Gtk.Window()
        window.set_default_size(480, 520)
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        chart = self.dashboard.history_chart
        for section in chart.charts.values():
            self.assertLessEqual(section.get_width(), 480)
            self.assertEqual(section.plot.get_accessible_role(), Gtk.AccessibleRole.IMG)
        snapshot = Gtk.Snapshot()
        chart.charts["cpu"].plot.do_snapshot(snapshot)
        self.assertIsNotNone(snapshot.to_node())
        self.assert_no_hardware_requests()

    def test_chart_reuses_scroll_texture_and_invalidates_for_data_and_style(self):
        window = Gtk.Window()
        window.set_default_size(480, 520)
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        chart = self.dashboard.history_chart.charts["cpu"]
        chart.refresh(False)
        with patch.object(chart.plot, "render", wraps=chart.plot.render) as render:
            for _ in range(20):
                chart.plot.do_snapshot(Gtk.Snapshot())
            self.assertEqual(render.call_count, 1)
            chart.refresh(False)
            chart.plot.do_snapshot(Gtk.Snapshot())
            self.assertEqual(render.call_count, 2)
            chart.plot.colors = ("#ffffff",)
            chart.plot.do_snapshot(Gtk.Snapshot())
            self.assertEqual(render.call_count, 3)
            settings = Gtk.Settings.get_default()
            dpi = settings.get_property("gtk-xft-dpi")
            self.addCleanup(settings.set_property, "gtk-xft-dpi", dpi)
            settings.set_property("gtk-xft-dpi", 144 * 1024)
            chart.plot.do_snapshot(Gtk.Snapshot())
            self.assertEqual(render.call_count, 4)
        self.assert_no_hardware_requests()

    def test_poll_tick_renders_once_but_updates_expired_controls_before_reader_returns(self):
        with patch.object(self.dashboard, "_render") as render:
            self.dashboard._tick()
            self.assertEqual(render.call_count, 1)
            render.reset_mock()
            self.dashboard.snapshot_deadline = 0
            with patch.object(self.dashboard.poller, "request") as request:
                self.dashboard._tick()
                render.assert_called_once_with(self.dashboard.last_snapshot)
                request.assert_called_once()
        self.assert_no_hardware_requests()

    def test_telemetry_scroll_restore_respects_motion_and_only_adjusts_changed_layout(self):
        for moved, resized, expected in ((False, False, 900), (True, False, 700),
                                         (True, True, 700), (False, True, 1100)):
            with self.subTest(moved=moved, resized=resized):
                adjustment = Gtk.Adjustment(value=900, lower=0, upper=1000, page_size=100)
                with patch.object(self.dashboard, "get_vadjustment", return_value=adjustment):
                    self.dashboard._restore_scroll_anchor(900, True)
                    if moved:
                        adjustment.set_value(700)
                    if resized:
                        adjustment.set_upper(1200)
                    with patch.object(adjustment, "set_value", wraps=adjustment.set_value) as set_value:
                        while self.dashboard.scroll_restore_source_id is not None:
                            GLib.MainContext.default().iteration(False)
                        self.assertEqual(adjustment.get_value(), expected)
                        self.assertEqual(set_value.call_count, int(resized and not moved))
        self.assert_no_hardware_requests()

    def fake_fan_client(self, experimental=False, **state_values):
        client = Mock(available=True, unavailable_reason=None, experimental=experimental)
        client.state = FanClientState(**state_values)
        self.dashboard.fan_client = client
        return client

    def test_experimental_opt_in_is_explicit_not_persisted_and_shows_gate_reason(self):
        from awcc_linux import fan_client
        client = self.dashboard.fan_client
        self.assertFalse(client.experimental)
        self.assertFalse(self.dashboard.fan_experimental_toggle.get_active())
        with patch.object(fan_client, "fan_experimental_reason", return_value="Needs separate root opt-in"), \
             patch.object(fan_client.threading, "Thread") as launch:
            self.dashboard.fan_controls_toggle.set_active(True)
            self.dashboard.fan_experimental_toggle.set_active(True)
            self.assertTrue(client.experimental)
            self.assertFalse(self.dashboard.fan_start.get_sensitive())
            self.assertIn("Needs separate root opt-in", self.dashboard.fan_session_label.get_text())
            self.assertIn("THỬ NGHIỆM", self.dashboard.fan_session_label.get_text())
            self.dashboard.fan_experimental_toggle.set_active(False)
            self.assertFalse(client.experimental)
            launch.assert_not_called()
        self.assert_no_hardware_requests()

    def test_experimental_selectors_snap_only_to_sampled_points_and_never_write_on_selection(self):
        from awcc_linux.fan_experimental import allowed_raw
        client = self.fake_fan_client(experimental=True, running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="custom"))
        self.dashboard.refresh()
        for channel, slider in self.dashboard.fan_sliders.items():
            adjustment = slider.get_adjustment()
            self.assertEqual(adjustment.get_lower(), allowed_raw(channel)[0])
            self.assertEqual(adjustment.get_step_increment(), 10)
            for value in (0, 1, 64, 254, 255):
                slider.set_value(value)
                self.assertIn(self.dashboard.fan_desired[channel], allowed_raw(channel))
            self.assertEqual(self.dashboard.fan_desired[channel], 255)
        client.set_boost.assert_not_called()
        self.dashboard.fan_desired[3] = 0
        self.dashboard._apply_fan(Gtk.Button(), 3)
        client.set_boost.assert_not_called()
        self.dashboard.fan_sliders[3].set_value(10)
        self.dashboard._apply_fan(Gtk.Button(), 3)
        client.set_boost.assert_called_once_with(3, 10)
        self.assertFalse(self.dashboard.fan_experimental_toggle.get_sensitive())
        self.assert_no_hardware_requests()

    def test_experimental_start_uses_recoverable_baseline_and_explicit_confirmation(self):
        client = self.fake_fan_client(experimental=True)
        client.start.return_value = True
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="performance"))
        self.dashboard.refresh()
        self.assertTrue(self.dashboard.fan_start.get_sensitive())
        window = Gtk.Window(); window.set_child(self.dashboard)
        self.addCleanup(window.destroy); window.present()
        self.dashboard.fan_start.emit("clicked")
        client.start.assert_not_called()
        self.assertIn("THỬ NGHIỆM", self.dashboard.fan_confirmation.get_heading())
        self.assertIn("khựng", self.dashboard.fan_confirmation.get_body())
        self.dashboard.fan_confirmation.emit("response", "cancel")
        client.start.assert_not_called()
        self.dashboard.fan_start.emit("clicked")
        self.dashboard.fan_confirmation.emit("response", "start")
        client.start.assert_called_once()
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="custom"))
        self.dashboard.refresh()
        self.assertFalse(self.dashboard.fan_start.get_sensitive())
        self.assert_no_hardware_requests()

    def test_experimental_narrow_large_text_keyboard_and_recovery_stay_accessible(self):
        self.dashboard.sections.set_visible_child_name("fans")
        client = self.fake_fan_client(experimental=True, running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="custom"))
        self.dashboard.refresh()
        settings = Gtk.Settings.get_default(); dpi = settings.get_property("gtk-xft-dpi")
        self.addCleanup(settings.set_property, "gtk-xft-dpi", dpi)
        settings.set_property("gtk-xft-dpi", 144 * 1024)
        window = Gtk.Window(); window.set_default_size(480, 520); window.set_child(self.dashboard)
        self.addCleanup(window.destroy); window.present()
        loop = GLib.MainLoop(); GLib.timeout_add(250, lambda: loop.quit() or False); loop.run()
        self.assertEqual(window.get_width(), 480)
        self.assertLessEqual(self.dashboard.session_panel.get_width(), 480)
        window.set_focus(None)
        while GLib.MainContext.default().iteration(False):
            pass
        for widget in [*self.dashboard.fan_sliders.values(), self.dashboard.fan_stop]:
            self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
            self.assertIs(
                window.get_focus(),
                widget,
                f"Expected {widget}, got {window.get_focus()} (label={getattr(window.get_focus(), 'get_label', lambda: None)()}, tooltip={getattr(window.get_focus(), 'get_tooltip_text', lambda: None)()})",
            )
        self.dashboard.fan_stop.emit("clicked")
        client.stop.assert_called_once()
        self.assert_no_hardware_requests()

    def test_fan_sliders_are_present_but_disabled_without_custom_lease(self):
        self.assertEqual(set(self.dashboard.fan_sliders), {1,2,3,4})
        for channel, slider in self.dashboard.fan_sliders.items():
            self.assertFalse(slider.get_sensitive())
            self.assertFalse(self.dashboard.fan_apply[channel].get_sensitive())
        self.assertFalse(self.dashboard.fan_start.get_sensitive())
        self.assertIn("raw 0–255", self.dashboard.fan_session_label.get_text())
        self.assert_no_hardware_requests()

    def test_fan_slider_only_selects_apply_explicitly_sends_during_custom(self):
        client = self.fake_fan_client(running=True,ready=True)
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        slider = self.dashboard.fan_sliders[3]
        self.assertTrue(slider.get_sensitive())
        slider.set_value(70)
        self.assertEqual(slider.get_value(),70)
        client.set_boost.assert_not_called()
        self.dashboard.fan_apply[3].emit("clicked")
        client.set_boost.assert_called_once_with(3,70)
        self.assert_no_hardware_requests()

    def test_fan_slider_spans_full_raw_range_with_integer_step(self):
        client = self.fake_fan_client(running=True,ready=True)
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        for channel,slider in self.dashboard.fan_sliders.items():
            adjustment = slider.get_adjustment()
            self.assertEqual((adjustment.get_lower(),adjustment.get_upper(),adjustment.get_step_increment()),(0,255,1))
            for value in (0,1,70,128,254,255):
                slider.set_value(value)
                self.assertEqual(self.dashboard.fan_desired[channel],value)
        client.set_boost.assert_not_called()

    def test_fan_callbacks_cannot_bypass_custom_or_deployment_gate(self):
        client = self.fake_fan_client(running=True,ready=True)
        self.dashboard._apply_fan(Gtk.Button(),1)
        client.set_boost.assert_not_called()
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        client.available = False
        client.unavailable_reason = "chưa kiểm chứng helper"
        self.dashboard._apply_fan(Gtk.Button(),1)
        client.set_boost.assert_not_called()

    def test_active_fan_session_blocks_all_profile_mutations(self):
        self.fake_fan_client(running=True,ready=True)
        self.dashboard.refresh()
        self.assertFalse(self.button(self.profile_card("Hiệu năng")).get_sensitive())
        self.dashboard._request_profile(Gtk.Button(),"performance")
        self.assertFalse(self.dashboard._set_profile("performance",Mock()))
        self.assert_no_hardware_requests()

    def test_telemetry_refresh_keeps_slider_object_and_pending_selection(self):
        self.fake_fan_client(running=True,ready=True)
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        slider = self.dashboard.fan_sliders[4]
        slider.set_value(64)
        self.dashboard.refresh()
        self.assertIs(self.dashboard.fan_sliders[4],slider)
        self.assertEqual(slider.get_value(),64)

    def test_start_button_requires_custom_and_no_pending_profile(self):
        client = self.fake_fan_client()
        client.start.return_value = True
        self.dashboard._start_fans(Gtk.Button())
        client.start.assert_not_called()
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        self.assertTrue(self.dashboard.fan_start.get_sensitive())
        window = Gtk.Window()
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        self.dashboard.fan_start.emit("clicked")
        client.start.assert_not_called()
        dialog = self.dashboard.fan_confirmation
        self.assertIsNotNone(dialog)
        self.dashboard.fan_start.emit("clicked")
        self.assertIs(self.dashboard.fan_confirmation, dialog)
        dialog.emit("response", "cancel")
        client.start.assert_not_called()
        self.dashboard.fan_start.emit("clicked")
        self.dashboard.fan_confirmation.emit("response", "start")
        client.start.assert_called_once()

    def test_fan_start_rechecks_guard_after_confirmation(self):
        client = self.fake_fan_client()
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        window = Gtk.Window()
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        self.dashboard.fan_start.emit("clicked")
        dialog = self.dashboard.fan_confirmation
        self.assertIsNotNone(dialog)
        client.available = False
        dialog.emit("response", "start")
        client.start.assert_not_called()

    def test_fan_row_separates_current_reading_and_unsubmitted_request(self):
        client = self.fake_fan_client(running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        row = self.dashboard.fan_rows[("awcc", 3)][0]
        self.assertIn("Boost raw", row.subtitle_label.get_text())
        self.dashboard.fan_sliders[3].set_value(64)
        self.assertIn("raw 64 · chưa gửi", self.dashboard.fan_desired_labels[3].get_text())
        client.set_boost.assert_not_called()
        client.state = replace(client.state, levels=(100, 100, 64, 100))
        self.dashboard._fan_changed()
        self.assertIn("raw 64 · đã xác nhận", self.dashboard.fan_desired_labels[3].get_text())

    def test_data_failure_is_visibly_stale_until_next_snapshot(self):
        self.assertIn("Cập nhật", self.dashboard.data_status_label.get_text())
        self.dashboard._snapshot_failed("reader timeout")
        self.assertIn("có thể đã cũ", self.dashboard.data_status_label.get_text())
        self.assertIn("Không đọc được dữ liệu mới", self.dashboard.banner.get_title())
        self.assertFalse(self.button(self.profile_card("Yên tĩnh")).get_sensitive())
        self.assertIn("đã cũ", self.button(self.profile_card("Yên tĩnh")).get_tooltip_text())
        self.dashboard.refresh()
        self.assertIn("Cập nhật", self.dashboard.data_status_label.get_text())
        self.assertNotIn("Không đọc được dữ liệu mới", self.dashboard.banner.get_title())
        self.assertTrue(self.button(self.profile_card("Yên tĩnh")).get_sensitive())

    def test_blocked_reader_expires_data_and_profile_callbacks_without_an_error(self):
        self.dashboard.poller = Mock()
        self.dashboard.poller.request.return_value = False
        with patch("awcc_linux.ui.time.monotonic", return_value=self.dashboard.snapshot_deadline + 1):
            self.dashboard._request_profile(None, "quiet")
            self.dashboard._request_preset(None, PRESETS_BY_KEY["performance"])
            self.assertTrue(self.dashboard.snapshot_stale)
            self.assertIn("có thể đã cũ", self.dashboard.data_status_label.get_text())
            self.assertFalse(self.button(self.profile_card("Yên tĩnh")).get_sensitive())
        self.assert_no_hardware_requests()
        self.dashboard.poller.request.assert_called()

    def test_delayed_snapshot_arrival_is_not_fresh_and_next_sample_recovers(self):
        old = replace(self.state, captured_at=self.state.captured_at - timedelta(minutes=5))
        self.dashboard._snapshot_ready(DashboardSnapshot(old, self.resources.read()))
        self.assertTrue(self.dashboard.snapshot_stale)
        self.assertIn("có thể đã cũ", self.dashboard.data_status_label.get_text())
        self.assertFalse(self.button(self.profile_card("Yên tĩnh")).get_sensitive())
        self.dashboard.refresh()
        self.assertFalse(self.dashboard.snapshot_stale)
        self.assertTrue(self.button(self.profile_card("Yên tĩnh")).get_sensitive())
        self.assert_no_hardware_requests()

    def test_expired_data_blocks_fan_callbacks_and_keeps_stop_available(self):
        client = self.fake_fan_client(running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="custom"))
        self.dashboard.refresh()
        with patch("awcc_linux.ui.time.monotonic", return_value=self.dashboard.snapshot_deadline + 1):
            self.dashboard._start_fans(None)
            self.dashboard._fan_start_confirmed(None, "start")
            self.dashboard._apply_fan(None, 1)
            self.dashboard._fan_changed()
            self.assertFalse(self.dashboard.fan_sliders[1].get_sensitive())
            self.assertTrue(self.dashboard.fan_stop.get_sensitive())
            self.dashboard.fan_stop.emit("clicked")
        client.start.assert_not_called()
        client.set_boost.assert_not_called()
        client.stop.assert_called_once()

    def test_subsecond_refresh_uses_millisecond_timer_without_extra_reads(self):
        self.backend.snapshot.reset_mock()
        self.resources.read.reset_mock()
        for seconds in (.25, .5):
            with patch("awcc_linux.ui.GLib.timeout_add", wraps=GLib.timeout_add) as timer:
                self.dashboard.refresh_row.set_selected(REFRESH_OPTIONS.index(seconds))
                self.assertEqual(timer.call_args.args[0], round(seconds * 1000))
            self.assertEqual(self.dashboard.settings_store.load().refresh_seconds, seconds)
        self.backend.snapshot.assert_not_called()
        self.resources.read.assert_not_called()
        self.assert_no_hardware_requests()

    def test_gaming_surfaces_keep_light_dark_contrast_and_follow_selected_accent(self):
        self.backend.snapshot.reset_mock()
        self.resources.read.reset_mock()
        self.assertTrue(self.dashboard.hero.has_css_class("dashboard-hero"))
        self.assertTrue(self.dashboard.navigation.has_css_class("gaming-navigation"))
        emblem = self.dashboard.hero.get_first_child()
        self.assertEqual(emblem.get_accessible_role(), Gtk.AccessibleRole.PRESENTATION)
        for selected, background, foreground in ((2, "#0b0f18", "#e9edf7"), (1, "#eef1f7", "#172136")):
            self.dashboard.theme_row.set_selected(selected)
            for name, expected in (("window_bg_color", background), ("window_fg_color", foreground)):
                found, actual = self.dashboard.get_style_context().lookup_color(name)
                self.assertTrue(found)
                rgba = Gdk.RGBA()
                rgba.parse(expected)
                for channel in ("red", "green", "blue"):
                    self.assertAlmostEqual(getattr(actual, channel), getattr(rgba, channel), places=5)
        self.dashboard.color_row.set_selected(2)
        self.assertEqual(self.dashboard.history_chart.charts["cpu"].plot.colors[0], ACCENT_OPTIONS[2][2])
        self.assertEqual(self.dashboard.history_chart.charts["temperature"].plot.colors, TEMPERATURE_COLORS)
        self.backend.snapshot.assert_not_called()
        self.resources.read.assert_not_called()
        self.assert_no_hardware_requests()

    def test_display_preferences_apply_immediately_without_reads_and_persist(self):
        self.backend.snapshot.reset_mock()
        self.resources.read.reset_mock()
        count = len(self.dashboard.history_chart.history.samples)
        self.dashboard.color_row.set_selected(2)
        self.dashboard.theme_row.set_selected(2)
        self.dashboard.history_row.set_selected(HISTORY_OPTIONS.index(300))
        self.dashboard.animation_row.set_active(False)
        expected = AppSettings("auto", 2, "green", "dark", False, 300)
        self.assertEqual(self.dashboard.settings_store.load(), expected)
        self.assertEqual(self.dashboard.style_manager.get_color_scheme(), Adw.ColorScheme.FORCE_DARK)
        self.assertEqual(self.dashboard.history_chart.history.seconds, 300)
        self.assertEqual(len(self.dashboard.history_chart.history.samples), count)
        for chart in (*self.dashboard.history_chart.charts.values(), self.dashboard.fan_history_chart):
            if chart.plot.group == "temperature":
                self.assertEqual(chart.plot.colors, TEMPERATURE_COLORS)
            else:
                self.assertEqual(chart.plot.colors[0], ACCENT_OPTIONS[2][3])
        for panel in (self.dashboard.monitor_gauges, self.dashboard.fan_gauges):
            self.assertFalse(panel.animations_enabled)
            for gauge in panel.gauges.values():
                self.assertEqual(gauge.ring.tick_id, 0)
                self.assertFalse(gauge.ring.animations_enabled)
        self.backend.snapshot.assert_not_called()
        self.resources.read.assert_not_called()
        self.assert_no_hardware_requests()

    def test_startup_restores_saved_display_and_subsecond_preferences(self):
        saved = AppSettings("auto", .25, "orange", "dark", False, 300)
        self.dashboard.settings_store.save(saved)
        with patch("awcc_linux.ui.ProfileClient", return_value=self.profile), patch(
            "awcc_linux.ui.PowerProfilesClient", return_value=self.power
        ), patch("awcc_linux.ui.SnapshotPoller"):
            restored = Dashboard(self.backend, self.notify, self.dashboard.settings_store, self.resources)
        try:
            self.assertEqual(restored.settings, saved)
            self.assertEqual(restored.refresh_row.get_selected(), REFRESH_OPTIONS.index(.25))
            self.assertEqual(restored.color_row.get_selected(), 3)
            self.assertEqual(restored.theme_row.get_selected(), 2)
            self.assertEqual(restored.history_row.get_selected(), HISTORY_OPTIONS.index(300))
            self.assertFalse(restored.animation_row.get_active())
            self.assertEqual(restored.history_chart.history.seconds, 300)
            self.assertEqual(restored.fan_history_chart.plot.colors[0], ACCENT_OPTIONS[3][3])
        finally:
            restored.close()
        self.assert_no_hardware_requests()

    def test_failed_display_settings_save_rolls_back_all_controls_and_effects(self):
        before = self.dashboard.settings
        with patch.object(self.dashboard.settings_store, "save", side_effect=OSError("disk full")):
            self.dashboard.color_row.set_selected(1)
            self.dashboard.theme_row.set_selected(2)
            self.dashboard.history_row.set_selected(HISTORY_OPTIONS.index(300))
            self.dashboard.animation_row.set_active(False)
        self.assertEqual(self.dashboard.settings, before)
        self.assertEqual(self.dashboard.color_row.get_selected(), 0)
        self.assertEqual(self.dashboard.theme_row.get_selected(), 0)
        self.assertEqual(self.dashboard.history_row.get_selected(), HISTORY_OPTIONS.index(60))
        self.assertTrue(self.dashboard.animation_row.get_active())
        self.assertEqual(self.dashboard.history_chart.history.seconds, 60)
        self.assertIn("Không lưu được", self.notify.call_args.args[0])
        self.assert_no_hardware_requests()

    def test_record_only_preset_preserves_display_and_subsecond_preferences(self):
        self.dashboard.color_row.set_selected(1)
        self.dashboard.history_row.set_selected(HISTORY_OPTIONS.index(120))
        self.dashboard.refresh_row.set_selected(REFRESH_OPTIONS.index(.5))
        self.dashboard._request_preset(None, PRESETS_BY_KEY["balanced"])
        saved = self.dashboard.settings_store.load()
        self.assertEqual(saved.preferred_preset, "balanced")
        self.assertEqual(saved.accent_color, "blue")
        self.assertEqual(saved.history_seconds, 120)
        self.assertEqual(saved.refresh_seconds, .5)
        self.assert_no_hardware_requests()

    def test_sub_minute_history_options_render_and_persist(self):
        model = self.dashboard.history_row.get_model()
        labels = [model.get_string(i) for i in range(model.get_n_items())]
        self.assertEqual(labels, ["15 giây", "30 giây", "1 phút", "2 phút", "5 phút"])
        for seconds in (15, 30):
            self.dashboard.history_row.set_selected(HISTORY_OPTIONS.index(seconds))
            self.assertEqual(self.dashboard.settings.history_seconds, seconds)
            self.assertEqual(self.dashboard.history_chart.history.seconds, seconds)
            self.assertEqual(self.dashboard.settings_store.load().history_seconds, seconds)

    def test_settings_controls_remain_keyboard_reachable_at_narrow_large_text(self):
        self.dashboard.sections.set_visible_child_name("settings")
        dpi = Gtk.Settings.get_default().get_property("gtk-xft-dpi")
        self.addCleanup(Gtk.Settings.get_default().set_property, "gtk-xft-dpi", dpi)
        Gtk.Settings.get_default().set_property("gtk-xft-dpi", 144 * 1024)
        window = Gtk.Window()
        self.addCleanup(window.destroy)
        window.set_default_size(480, 520)
        window.set_child(self.dashboard)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(200, lambda: loop.quit() or False)
        loop.run()
        while GLib.MainContext.default().iteration(False):
            pass
        self.assertEqual(window.get_width(), 480)
        window.set_focus(None)
        while GLib.MainContext.default().iteration(False):
            pass
        for row in (self.dashboard.refresh_row, self.dashboard.color_row,
                    self.dashboard.theme_row, self.dashboard.history_row):
            self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
            self.assertTrue(window.get_focus() is row or row.is_ancestor(window.get_focus()))
            self.assertLessEqual(row.get_width(), 480)
        self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
        self.assertTrue(self.dashboard.animation_row.get_focus_child() is not None
                        or window.get_focus() is self.dashboard.animation_row)
        self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
        self.assertTrue(window.get_focus() is self.dashboard.language_row
                        or self.dashboard.language_row.is_ancestor(window.get_focus()))
        self.assertLessEqual(self.dashboard.language_row.get_width(), 480)
        self.assert_no_hardware_requests()

    def test_language_switch_updates_all_ui_texts_and_persists(self):
        self.assertEqual(self.dashboard.language_row.get_selected(), 0)
        self.assertEqual(self.dashboard.sections.get_page(self.dashboard.section_pages["overview"]).get_title(), "Tổng quan")
        self.assertEqual(self.dashboard.sections.get_page(self.dashboard.section_pages["settings"]).get_title(), "Cài đặt")
        self.assertEqual(self.dashboard.language_row.get_title(), "Ngôn ngữ")

        # Switch to English (index 1)
        self.dashboard.language_row.set_selected(1)
        self.assertEqual(self.dashboard.settings.language, "en")
        self.assertEqual(self.dashboard.settings_store.load().language, "en")

        self.assertEqual(self.dashboard.sections.get_page(self.dashboard.section_pages["overview"]).get_title(), "Overview")
        self.assertEqual(self.dashboard.sections.get_page(self.dashboard.section_pages["settings"]).get_title(), "Settings")
        self.assertEqual(self.dashboard.language_row.get_title(), "Language")
        self.assertEqual(self.dashboard.refresh_row.get_title(), "Refresh Interval")
        self.assertEqual(self.dashboard.color_row.get_title(), "Accent Color")
        self.assertEqual(self.dashboard.theme_row.get_title(), "Theme")
        self.assertEqual(self.dashboard.history_row.get_title(), "Chart Duration")
        self.assertEqual(self.dashboard.animation_row.get_title(), "Fan Ring Animation")
        self.assertTrue(self.dashboard.power_row.get_title().startswith("Power Profile"))
        self.assertEqual(self.dashboard.fans_card.title_label.get_text(), "Active Fans")
        self.assertEqual(self.dashboard.profile_card.title_label.get_text(), "Active Profile")

        # Switch back to Vietnamese (index 0)
        self.dashboard.language_row.set_selected(0)
        self.assertEqual(self.dashboard.settings.language, "vi")
        self.assertEqual(self.dashboard.settings_store.load().language, "vi")
        self.assertEqual(self.dashboard.sections.get_page(self.dashboard.section_pages["overview"]).get_title(), "Tổng quan")
        self.assertEqual(self.dashboard.sections.get_page(self.dashboard.section_pages["settings"]).get_title(), "Cài đặt")
        self.assertEqual(self.dashboard.language_row.get_title(), "Ngôn ngữ")
        self.assertEqual(self.dashboard.refresh_row.get_title(), "Chu kỳ làm mới")
        self.assertEqual(self.dashboard.color_row.get_title(), "Màu nhấn")
        self.assertTrue(self.dashboard.power_row.get_title().startswith("Chế độ nguồn"))

    def test_refresh_selection_rolls_back_when_settings_save_fails(self):
        source = self.dashboard.refresh_source_id
        with patch.object(self.dashboard.settings_store, "save", side_effect=OSError("disk full")) as save:
            self.dashboard.refresh_row.set_selected(REFRESH_OPTIONS.index(5))
        save.assert_called_once()
        self.assertEqual(self.dashboard.settings.refresh_seconds, 2)
        self.assertEqual(self.dashboard.refresh_row.get_selected(), REFRESH_OPTIONS.index(2))
        self.assertIn("Không lưu được cài đặt", self.notify.call_args.args[0])
        self.dashboard.refresh_row.set_selected(REFRESH_OPTIONS.index(5))
        self.assertEqual(self.dashboard.settings.refresh_seconds, 5)
        self.assertEqual(self.dashboard.settings_store.load().refresh_seconds, 5)
        self.assertNotEqual(source, self.dashboard.refresh_source_id)
        self.assert_no_hardware_requests()

    def test_tab_skips_read_only_cards_and_keeps_button_focus_after_refresh(self):
        self.dashboard.sections.set_visible_child_name("modes")
        self.dashboard.profile_toggle.set_active(True)
        window = Gtk.Window()
        window.set_default_size(1080, 800)
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        window.set_focus(None)
        expected = [self.button(card) for card in self.dashboard.preset_cards.values()]
        expected += [self.dashboard.profile_toggle]
        expected += [self.button(card) for card in self.dashboard.profile_cards.values()]
        for button in expected:
            self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
            self.assertIs(window.get_focus(), button)
            self.dashboard.refresh()
            self.assertIs(window.get_focus(), button)
        for button in reversed(expected[:-1]):
            self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_BACKWARD))
            self.assertIs(window.get_focus(), button)
        self.backend.snapshot.return_value = replace(self.state, bios_version="1.28.0")
        self.dashboard.refresh()
        window.set_focus(None)
        for button in expected:
            if button.get_sensitive():
                self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
                self.assertIs(window.get_focus(), button)
        self.assert_no_hardware_requests()

    def test_refresh_preserves_keyboard_focus_and_preview_on_fan_slider(self):
        self.dashboard.sections.set_visible_child_name("fans")
        client = self.fake_fan_client(running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="custom"))
        self.dashboard.refresh()
        window = Gtk.Window()
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        slider = self.dashboard.fan_sliders[1]
        self.assertTrue(slider.grab_focus())
        slider.set_value(64)
        self.dashboard.refresh()
        self.assertIs(window.get_focus(), slider)
        self.assertEqual(slider.get_value(), 64)
        client.set_boost.assert_not_called()

    def test_fan_keyboard_controls_and_settings_remain_reachable_when_busy(self):
        self.dashboard.sections.set_visible_child_name("fans")
        self.fake_fan_client(running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="custom"))
        self.dashboard.refresh()
        window = Gtk.Window()
        window.set_default_size(480, 520)
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        window.set_focus(None)
        expected = [*self.dashboard.fan_sliders.values(), self.dashboard.fan_stop]
        for widget in expected:
            self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
            self.assertIs(window.get_focus(), widget)
        for widget in reversed(expected[:-1]):
            self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_BACKWARD))
            self.assertIs(window.get_focus(), widget)
        self.dashboard.sections.set_visible_child_name("settings")
        window.set_focus(None)
        self.assertTrue(window.child_focus(Gtk.DirectionType.TAB_FORWARD))
        self.assertIs(window.get_focus(), self.dashboard.refresh_row)
        self.assert_no_hardware_requests()

    def test_minimum_window_fits_large_text_in_all_sections(self):
        self.dashboard.profile_toggle.set_active(True)
        self.dashboard.fan_controls_toggle.set_active(True)
        settings = Gtk.Settings.get_default()
        dpi = settings.get_property("gtk-xft-dpi")
        self.addCleanup(settings.set_property, "gtk-xft-dpi", dpi)
        settings.set_property("gtk-xft-dpi", 144 * 1024)
        window = Gtk.Window()
        window.set_default_size(480, 520)
        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        shell.append(self.dashboard.navigation)
        shell.append(self.dashboard)
        window.set_child(shell)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        for name in ("overview", "modes", "fans", "settings"):
            self.dashboard.sections.set_visible_child_name(name)
            GLib.timeout_add(250, lambda: loop.quit() or False)
            loop.run()
            self.assertEqual(window.get_width(), 480)
            for widget in descendants(shell):
                if widget.get_mapped() and isinstance(widget, (Gtk.FlowBoxChild, Gtk.Button, FanRow)):
                    found, bounds = widget.compute_bounds(shell)
                    self.assertTrue(found)
                    self.assertGreaterEqual(bounds.get_x(), 0)
                    self.assertLessEqual(bounds.get_x() + bounds.get_width(), 480)
        self.assert_no_hardware_requests()

    def test_stale_data_blocks_new_fan_writes_but_keeps_recovery_available(self):
        client = self.fake_fan_client(running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state,profile=replace(self.state.profile,current="custom"))
        self.dashboard.refresh()
        self.dashboard._snapshot_failed("reader timeout")
        self.assertFalse(self.dashboard.fan_sliders[1].get_sensitive())
        self.assertFalse(self.dashboard.fan_apply[1].get_sensitive())
        self.assertTrue(self.dashboard.fan_stop.get_sensitive())
        self.dashboard._start_fans(Gtk.Button())
        self.notify.assert_any_call("Dữ liệu phần cứng đã cũ; làm mới thành công trước khi bắt đầu phiên quạt.")
        self.dashboard._apply_fan(Gtk.Button(), 1)
        client.set_boost.assert_not_called()

    def test_compact_window_wraps_metrics_without_horizontal_overflow(self):
        window = Gtk.Window()
        window.set_default_size(500, 700)
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        children = [widget for widget in descendants(self.dashboard.metrics)
                    if isinstance(widget, Gtk.FlowBoxChild)]
        bounds = [child.compute_bounds(self.dashboard.metrics)[1] for child in children[:3]]
        self.assertLess(bounds[0].get_x(), bounds[1].get_x())
        self.assertEqual(bounds[0].get_y(), bounds[1].get_y())
        self.assertEqual(bounds[0].get_x(), bounds[2].get_x())
        self.assertLessEqual(bounds[1].get_x() + bounds[1].get_width(), self.dashboard.metrics.get_width())

    def test_narrow_layout_and_empty_states_keep_controls_explained(self):
        self.assertEqual(self.dashboard.metrics.get_min_children_per_line(), 1)
        self.assertEqual(self.dashboard.profile_box.get_min_children_per_line(), 1)
        self.backend.snapshot.return_value = replace(
            self.state, awcc_fans=(), fans=(),
            profile=replace(self.state.profile, choices=()),
        )
        self.dashboard.refresh()
        self.assertTrue(self.dashboard.profile_empty.get_visible())
        self.assertIsNone(self.dashboard.fan_list.get_row_at_index(0))
        self.assertTrue(self.dashboard.fan_empty.get_visible())
        self.assert_no_hardware_requests()

    def test_closing_dashboard_requests_fan_recovery_without_waiting_on_gtk(self):
        client = self.fake_fan_client(running=True,ready=True)
        self.dashboard.close()
        client.close.assert_called_once()

    def test_all_sensors_are_metric_cards_without_channel_list(self):
        sensors = (
            Temperature(1, "CPU", 45, "AWCC WMI"),
            Temperature(1, "GPU", 39, "NVIDIA NVML"),
            Temperature(3, "SODIMM", 37, "dell_smm"),
            Temperature(6, "Other", 36, "dell_smm"),
        )
        self.backend.snapshot.return_value = replace(self.state, temperatures=sensors)
        self.dashboard.refresh()
        self.assertFalse(hasattr(self.dashboard, "temp_list"))
        self.assertEqual(set(self.dashboard.sensor_cards), {"cpu", "gpu", "sodimm", "other"})
        self.assertEqual(cards(self.dashboard.metrics)[:4], [self.dashboard.sensor_cards[key] for key in ("cpu", "gpu", "sodimm", "other")])
        for sensor in sensors:
            card = self.dashboard.sensor_cards[sensor.label.casefold()]
            self.assertEqual(card.value_label.get_text(), f"{sensor.celsius:.0f} °C")
            self.assertIn(sensor.source, card.subtitle_label.get_text())
            self.assertNotIn("temp", card.subtitle_label.get_text())
        self.assert_no_hardware_requests()

    def test_sensor_topology_and_values_update_without_rebuilding_existing_cards(self):
        self.backend.snapshot.return_value = replace(self.state, temperatures=(Temperature(1,"CPU",45,"AWCC WMI"),Temperature(1,"GPU",39,"NVIDIA NVML")))
        self.dashboard.refresh()
        cpu = self.dashboard.sensor_cards["cpu"]
        self.backend.snapshot.return_value = replace(self.state, temperatures=(Temperature(1,"CPU",48,"AWCC WMI"),Temperature(3,"SODIMM",37,"dell_smm")))
        self.dashboard.refresh()
        self.assertIs(self.dashboard.sensor_cards["cpu"], cpu)
        self.assertEqual(cpu.value_label.get_text(), "48 °C")
        self.assertEqual(self.dashboard.sensor_cards["gpu"].value_label.get_text(), "—")
        self.assertIn("Không có dữ liệu", self.dashboard.sensor_cards["gpu"].subtitle_label.get_text())
        self.backend.snapshot.return_value = replace(self.state, temperatures=(Temperature(1,"CPU",48,"AWCC WMI"),))
        self.dashboard.refresh()
        self.assertNotIn("sodimm", self.dashboard.sensor_cards)
        self.assertEqual(cards(self.dashboard.metrics)[-1:], [self.dashboard.ram_card])
        self.assertNotIn(self.dashboard.fans_card, cards(self.dashboard.metrics))
        self.assert_no_hardware_requests()

    def test_refresh_does_not_read_hardware_on_gtk_thread(self):
        self.dashboard.poller = Mock()
        self.backend.snapshot.reset_mock()
        self.resources.read.reset_mock()
        self.dashboard.refresh()
        self.backend.snapshot.assert_not_called()
        self.resources.read.assert_not_called()
        self.dashboard.poller.request.assert_called_once()

    def test_three_resource_cards_display_clock_usage_and_ram(self):
        self.assertEqual(self.dashboard.cpu_usage_card.value_label.get_text(), "2.50 GHz / 15 %")
        self.assertEqual(self.dashboard.gpu_usage_card.value_label.get_text(), "1200 MHz / 35 %")
        self.assertEqual(self.dashboard.ram_card.value_label.get_text(), "8.0 / 16.0 GiB")
        self.assertIn("50 %", self.dashboard.ram_card.subtitle_label.get_text())
        self.assertIn("cache", self.dashboard.ram_card.subtitle_label.get_text())
        self.assert_no_hardware_requests()

    def test_resource_refresh_keeps_cards_and_missing_data_is_not_zero(self):
        card = self.dashboard.cpu_usage_card
        self.resources.read.return_value = ResourceMetrics(cpu_mhz=2800)
        self.dashboard.refresh()
        self.assertIs(self.dashboard.cpu_usage_card, card)
        self.assertEqual(card.value_label.get_text(), "2.80 GHz / —")
        self.assertEqual(self.dashboard.gpu_usage_card.value_label.get_text(), "— / —")
        self.assertEqual(self.dashboard.ram_card.value_label.get_text(), "— / —")
        self.assert_no_hardware_requests()

    def test_real_poller_keeps_gtk_responsive_while_reader_blocks(self):
        started, release = threading.Event(), threading.Event()
        def reader():
            started.set()
            release.wait(2)
            return self.state
        self.backend.snapshot.side_effect = reader
        with patch("awcc_linux.ui.ProfileClient", return_value=self.profile), patch("awcc_linux.ui.PowerProfilesClient", return_value=self.power):
            dashboard = Dashboard(self.backend, self.notify, SettingsStore(Path(self.temp.name) / "async-settings.json"), self.resources)
        try:
            self.assertTrue(started.wait(2))
            self.assertIsNone(dashboard.last_snapshot)
            idle_ran = []
            GLib.idle_add(lambda: idle_ran.append(True) and False)
            context = GLib.MainContext.default()
            for _ in range(50):
                if not context.pending():
                    break
                context.iteration(False)
            self.assertTrue(idle_ran)
        finally:
            dashboard.close()
            release.set()

    def profile_card(self, title):
        for card in cards(self.dashboard.profile_box):
            labels = [w.get_label() for w in descendants(card) if isinstance(w, Gtk.Label)]
            if title in labels:
                return card
        self.fail(f"No profile card {title}")

    def preset_card(self, title):
        for card in cards(self.dashboard.preset_box):
            labels = [w.get_label() for w in descendants(card) if isinstance(w, Gtk.Label)]
            if title in labels:
                return card
        self.fail(f"No preset card {title}")

    @staticmethod
    def button(card):
        return next(w for w in descendants(card) if isinstance(w, Gtk.ToggleButton))

    def assert_no_hardware_requests(self):
        self.profile.set_profile.assert_not_called()
        self.power.set_platform_profile.assert_not_called()

    def test_current_profile_is_highlighted_and_clickable_without_write(self) -> None:
        card = self.profile_card("Cân bằng")
        button = self.button(card)
        self.assertTrue(card.has_css_class("control-selected"))
        self.assertTrue(button.get_sensitive())
        self.assertTrue(button.get_active())
        button.emit("clicked")
        self.assert_no_hardware_requests()
        self.assertTrue(self.button(self.profile_card("Cân bằng")).get_active())

    def test_failed_profile_shows_readable_reason_outside_disabled_button(self) -> None:
        self.backend.snapshot.return_value = replace(self.state,bios_version="1.28.0")
        self.dashboard.refresh()
        card = self.profile_card("Custom (thermal)")
        self.assertTrue(card.get_sensitive())
        self.assertFalse(self.button(card).get_sensitive())
        labels = [w.get_label() for w in descendants(card) if isinstance(w, Gtk.Label)]
        self.assertIn("Bị khóa", labels)
        self.assertTrue(any("chưa được kiểm chứng" in text for text in labels))

    def test_verified_balanced_performance_uses_helper(self) -> None:
        card = self.profile_card("Cân bằng+")
        self.assertTrue(self.button(card).get_sensitive())
        self.button(card).emit("clicked")
        self.assertEqual(self.profile.set_profile.call_args.args[0],"balanced-performance")
        self.power.set_platform_profile.assert_not_called()

    def test_low_power_is_enabled_and_uses_ppd(self):
        card=self.profile_card("Tiết kiệm")
        self.assertTrue(self.button(card).get_sensitive())
        self.button(card).emit("clicked")
        self.assertEqual(self.power.set_platform_profile.call_args.args[0],"low-power")

    def test_ppd_transport_requires_the_current_privileged_payload(self):
        self.power.available = False
        self.power.unavailable_reason = "Helper cần cập nhật"
        status = self.dashboard._profile_status(self.state, "performance", False)
        self.assertFalse(status.enabled)
        self.assertIn("Helper cần cập nhật", status.detail)
        self.dashboard._request_profile(None, "performance")
        self.assert_no_hardware_requests()
        self.profile.set_profile.assert_not_called()

    def test_custom_is_enabled_as_thermal_not_manual_fan(self):
        card=self.profile_card("Custom (thermal)")
        self.assertTrue(self.button(card).get_sensitive())
        self.assertIn("không phải fan curve", self.button(card).get_tooltip_text())
        self.button(card).emit("clicked")
        self.assertEqual(self.profile.set_profile.call_args.args[0],"custom")

    def test_daemon_managed_performance_uses_ppd(self) -> None:
        card = self.profile_card("Hiệu năng")
        button = self.button(card)
        self.assertTrue(button.get_sensitive())
        self.assertIn("power-profiles-daemon", button.get_tooltip_text())
        button.emit("clicked")
        self.assertEqual(self.power.set_platform_profile.call_args.args[0], "performance")
        self.profile.set_profile.assert_not_called()

    def test_daemon_unmanaged_profile_uses_helper(self) -> None:
        card = self.profile_card("Yên tĩnh")
        self.assertTrue(self.button(card).get_sensitive())
        self.assertIn("privileged helper", self.button(card).get_tooltip_text())
        self.button(card).emit("clicked")
        self.profile.set_profile.assert_called_once()
        self.power.set_platform_profile.assert_not_called()

    def test_quiet_preset_is_a_visible_hardware_profile_action(self) -> None:
        card = self.preset_card("Yên tĩnh")
        button = self.button(card)
        self.assertTrue(button.get_sensitive())
        self.assertIn("helper", button.get_tooltip_text())
        button.emit("clicked")
        self.assertEqual(self.profile.set_profile.call_args.args[0], "quiet")
        self.power.set_platform_profile.assert_not_called()

    def test_daemon_unmanaged_profile_without_helper_is_unavailable(self) -> None:
        self.profile.available = False
        self.dashboard.refresh()
        card = self.profile_card("Cân bằng+")
        self.assertFalse(self.button(card).get_sensitive())
        self.assertIn("helper", self.button(card).get_tooltip_text())

    def test_external_awccd_blocks_new_profile_writes(self) -> None:
        self.backend.snapshot.return_value = replace(
            self.state,
            capabilities=replace(
                self.state.capabilities, external_awccd_controller=True
            ),
        )
        self.dashboard.refresh()

        card = self.profile_card("Yên tĩnh")
        self.assertFalse(self.button(card).get_sensitive())
        labels = [w.get_label() for w in descendants(card) if isinstance(w, Gtk.Label)]
        self.assertTrue(any("awccd" in text for text in labels))
        self.assertIn("Xung đột controller", self.dashboard.banner.get_title())

    def test_direct_callback_cannot_bypass_hardware_policy(self) -> None:
        self.dashboard._request_profile(Gtk.Button(), "invalid-profile")
        self.assert_no_hardware_requests()

    def test_phase_5b_fan_preview_is_not_rendered(self) -> None:
        labels = [
            widget.get_label()
            for widget in descendants(self.dashboard)
            if isinstance(widget, Gtk.Label)
        ]
        self.assertNotIn("Fan modes · Giai đoạn 5B", labels)
        self.assertNotIn("Custom curve", labels)
        self.assertFalse(hasattr(self.dashboard, "mode_box"))

    def test_each_section_has_its_own_content(self) -> None:
        for name, widget in (
            ("overview", self.dashboard.metrics), ("modes", self.dashboard.preset_box),
            ("fans", self.dashboard.fan_list), ("settings", self.dashboard.settings_group),
        ):
            self.dashboard.sections.set_visible_child_name(name)
            self.assertTrue(widget.is_ancestor(self.dashboard.sections.get_visible_child()))
        self.assert_no_hardware_requests()

    def test_navigation_tabs_select_sections_without_hardware_requests(self):
        client = self.fake_fan_client()
        window = Gtk.Window()
        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        shell.append(self.dashboard.navigation)
        shell.append(self.dashboard)
        window.set_child(shell)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        buttons = [w for w in descendants(self.dashboard.navigation) if isinstance(w, Gtk.ToggleButton)]
        self.assertEqual(len(buttons), 5)
        for button, name in zip(buttons, ("overview", "modes", "fans", "led", "settings")):
            self.assertEqual(button.get_accessible_role(), Gtk.AccessibleRole.TAB)
            self.assertTrue(button.grab_focus())
            button.emit("clicked")
            self.assertEqual(self.dashboard.sections.get_visible_child_name(), name)
            self.assertTrue(button.get_active())
        client.start.assert_not_called()
        client.stop.assert_not_called()
        client.set_boost.assert_not_called()
        self.assert_no_hardware_requests()

    def test_page_changes_preserve_pending_fan_selection_and_refresh_keeps_page(self):
        client = self.fake_fan_client(running=True, ready=True)
        self.backend.snapshot.return_value = replace(self.state, profile=replace(self.state.profile, current="custom"))
        self.dashboard.refresh()
        slider = self.dashboard.fan_sliders[1]
        slider.set_value(64)
        self.dashboard.profile_toggle.set_active(True)
        for name in ("modes", "overview", "settings", "fans"):
            self.dashboard.sections.set_visible_child_name(name)
            self.dashboard.refresh()
            self.assertEqual(self.dashboard.sections.get_visible_child_name(), name)
            self.assertIs(self.dashboard.fan_sliders[1], slider)
            self.assertEqual(slider.get_value(), 64)
            self.assertTrue(self.dashboard.profile_toggle.get_active())
        client.set_boost.assert_not_called()
        self.assert_no_hardware_requests()

    def test_recovery_and_fan_attention_are_available_from_every_page(self):
        client = self.fake_fan_client(running=True, ready=True)
        self.dashboard._fan_changed()
        fan_page = self.dashboard.sections.get_page(self.dashboard.fan_list.get_parent())
        for name in ("overview", "modes", "fans", "settings"):
            self.dashboard.sections.set_visible_child_name(name)
            self.assertTrue(self.dashboard.recovery_button.get_visible())
            self.assertTrue(self.dashboard.recovery_button.get_sensitive())
            self.assertTrue(fan_page.get_needs_attention())
        self.dashboard.recovery_button.emit("clicked")
        client.stop.assert_called_once()
        client.state = replace(client.state, running=False, ready=False)
        self.dashboard._fan_changed()
        self.assertFalse(self.dashboard.recovery_button.get_visible())
        self.assertFalse(fan_page.get_needs_attention())

    def test_navigation_stays_pinned_and_switch_cancels_old_scroll_restore(self):
        self.dashboard.sections.set_visible_child_name("modes")
        self.dashboard.profile_toggle.set_active(True)
        window = Gtk.Window()
        window.set_default_size(480, 520)
        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        shell.append(self.dashboard.navigation)
        shell.append(self.dashboard)
        window.set_child(shell)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        adjustment = self.dashboard.get_vadjustment()
        navigation_y = self.dashboard.navigation.compute_bounds(shell)[1].get_y()
        self.assertFalse(self.dashboard.navigation.is_ancestor(self.dashboard))
        adjustment.set_value(adjustment.get_upper())
        self.assertGreater(adjustment.get_value(), 0)
        self.assertEqual(self.dashboard.navigation.compute_bounds(shell)[1].get_y(), navigation_y)
        self.dashboard._restore_scroll_anchor(adjustment.get_value(), True)
        self.assertIsNotNone(self.dashboard.scroll_restore_source_id)
        self.dashboard.sections.set_visible_child_name("settings")
        self.assertIsNone(self.dashboard.scroll_restore_source_id)
        self.assertEqual(adjustment.get_value(), 0)
        self.assertEqual(self.dashboard.page_title.get_text(), "Cài đặt")
        self.assertEqual(self.dashboard.navigation.compute_bounds(shell)[1].get_y(), navigation_y)
        self.assert_no_hardware_requests()

    def test_native_window_keeps_menu_and_recovery_visible_at_large_text(self):
        settings = Gtk.Settings.get_default()
        dpi = settings.get_property("gtk-xft-dpi")
        self.addCleanup(settings.set_property, "gtk-xft-dpi", dpi)
        settings.set_property("gtk-xft-dpi", 144 * 1024)
        client = self.fake_fan_client(running=True, ready=True)
        self.dashboard._fan_changed()
        app = Adw.Application(application_id="io.github.awcclinux.MenuTest", flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        with patch("awcc_linux.ui.Dashboard", return_value=self.dashboard):
            window = MainWindow(app, self.backend)
        window.set_default_size(480, 520)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        self.assertEqual(window.get_width(), 480)
        for widget in (self.dashboard.navigation, self.dashboard.recovery_button):
            self.assertTrue(widget.get_mapped())
            found, bounds = widget.compute_bounds(window)
            self.assertTrue(found)
            self.assertGreaterEqual(bounds.get_x(), 0)
            self.assertLessEqual(bounds.get_x() + bounds.get_width(), 480)
        self.dashboard.recovery_button.emit("clicked")
        client.stop.assert_called_once()
        self.assert_no_hardware_requests()

    def test_busy_is_visible_and_disabled(self) -> None:
        self.power.busy = True
        self.dashboard.refresh()
        card = self.profile_card("Cân bằng")
        self.assertFalse(self.button(card).get_sensitive())
        self.assertIn("Đang chuyển profile", self.button(card).get_tooltip_text())
        self.assertIn("khựng", self.button(card).get_tooltip_text())
        self.assert_no_hardware_requests()

    def test_advanced_disclosure_only_changes_visibility_and_keeps_gate_closed(self):
        self.assertFalse(self.dashboard.profile_toggle.get_active())
        self.assertFalse(self.dashboard.session_panel.get_visible())
        for row, _ in self.dashboard.fan_rows.values():
            self.assertFalse(row.controls_box.get_visible())
        self.assertTrue(self.dashboard.fan_summary.get_text())
        self.dashboard.profile_toggle.set_active(True)
        self.dashboard.fan_controls_toggle.set_active(True)
        self.assertTrue(self.dashboard.session_panel.get_visible())
        self.assertFalse(self.dashboard.fan_start.get_sensitive())
        self.assertFalse(self.dashboard.fan_sliders[1].get_sensitive())
        self.assert_no_hardware_requests()

    def test_active_session_keeps_recovery_visible_when_details_are_collapsed(self):
        client = self.fake_fan_client(running=True, ready=True)
        self.dashboard._fan_changed()
        self.dashboard.fan_controls_toggle.set_active(False)
        self.assertTrue(self.dashboard.fan_controls_toggle.get_active())
        self.assertTrue(self.dashboard.session_panel.get_visible())
        self.assertTrue(self.dashboard.fan_stop.get_sensitive())
        self.dashboard.fan_stop.emit("clicked")
        client.stop.assert_called_once()

    def test_preset_block_reason_remains_visible_outside_disabled_button(self):
        self.backend.snapshot.return_value = replace(
            self.state, capabilities=replace(self.state.capabilities, external_awccd_controller=True)
        )
        self.dashboard.refresh()
        card = self.dashboard.preset_cards["quiet"]
        reason = card.status_widgets[2]
        self.assertTrue(reason.get_visible())
        self.assertIn("awccd", reason.get_text())
        self.assertFalse(self.button(card).get_sensitive())
        self.assert_no_hardware_requests()

    def test_common_modes_fit_first_screen_at_default_window_size(self):
        self.dashboard.sections.set_visible_child_name("modes")
        window = Gtk.Window()
        window.set_default_size(1080, 760)
        window.set_child(self.dashboard)
        self.addCleanup(window.destroy)
        window.present()
        loop = GLib.MainLoop()
        GLib.timeout_add(250, lambda: loop.quit() or False)
        loop.run()
        found, bounds = self.dashboard.preset_box.compute_bounds(self.dashboard)
        self.assertTrue(found)
        self.assertGreaterEqual(bounds.get_y(), 0)
        self.assertLessEqual(bounds.get_y() + bounds.get_height(), self.dashboard.get_height())
        buttons = [self.button(card) for card in self.dashboard.preset_cards.values()]
        bottoms = [button.compute_bounds(self.dashboard)[1].get_y()
                   + button.get_height() for button in buttons]
        self.assertLessEqual(max(bottoms) - min(bottoms), 1)
        self.assert_no_hardware_requests()

    def test_selected_preset_does_not_save_or_write_again(self) -> None:
        with patch.object(self.dashboard.settings_store, "save") as save:
            self.dashboard._request_preset(Gtk.Button(), PRESETS_BY_KEY["auto"])
            save.assert_not_called()
        self.assert_no_hardware_requests()

    def test_missing_transports_has_distinct_reason(self) -> None:
        self.power.state = PowerProfilesState()
        self.power.refresh.return_value = self.power.state
        self.profile.available = False
        self.backend.snapshot.return_value = replace(self.state, bios_version="1.28.0")
        self.dashboard.refresh()
        card = self.profile_card("Hiệu năng")
        self.assertTrue(card.has_css_class("control-unavailable"))
        self.assertFalse(self.button(card).get_sensitive())
        self.assertIn("helper", self.button(card).get_tooltip_text())
        self.dashboard._request_profile(Gtk.Button(), "performance")
        self.assert_no_hardware_requests()

    def test_performance_fallback_is_blocked_on_tested_machine(self) -> None:
        self.power.state = PowerProfilesState()
        self.power.refresh.return_value = self.power.state
        self.dashboard.refresh()
        card = self.profile_card("Hiệu năng")
        self.assertFalse(self.button(card).get_sensitive())
        self.assertIn("fallback privileged helper", self.button(card).get_tooltip_text())

    def test_default_dashboard_shares_single_nvidia_query_per_snapshot(self) -> None:
        backend = HardwareBackend(Path(self.temp.name))
        with patch("awcc_linux.nvidia_telemetry.shutil.which", return_value="/usr/bin/nvidia-smi"), patch(
            "awcc_linux.nvidia_telemetry.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, "48.0, 300, 25, 2100\n", ""),
        ) as run, patch("awcc_linux.ui.ProfileClient", return_value=self.profile), patch(
            "awcc_linux.ui.PowerProfilesClient", return_value=self.power
        ), patch("awcc_linux.ui.MaxSpeedClient", return_value=self.max_speed):
            dashboard = Dashboard(backend, self.notify, SettingsStore(Path(self.temp.name) / "shared_nvidia.json"))
            self.addCleanup(dashboard.close)
            run.reset_mock()
            backend.nvidia_temperature_reader.__self__._last_time = -1.0
            snapshot = dashboard._read_snapshot()

        self.assertEqual(run.call_count, 1)
        self.assertEqual(snapshot.resources.gpu_mhz, 300.0)
        self.assertEqual(snapshot.resources.gpu_percent, 25.0)
        self.assertEqual(snapshot.resources.gpu_max_mhz, 2100.0)

    def test_display_changed_with_invalid_selection_does_not_crash(self) -> None:
        initial_settings = self.dashboard.settings
        with patch.object(self.dashboard.color_row, "get_selected", return_value=Gtk.INVALID_LIST_POSITION):
            self.dashboard._display_changed(self.dashboard.color_row, None)
        self.assertEqual(self.dashboard.settings, initial_settings)

        with patch.object(self.dashboard.theme_row, "get_selected", return_value=999):
            self.dashboard._display_changed(self.dashboard.theme_row, None)
        self.assertEqual(self.dashboard.settings, initial_settings)

        with patch.object(self.dashboard.history_row, "get_selected", return_value=Gtk.INVALID_LIST_POSITION):
            self.dashboard._display_changed(self.dashboard.history_row, None)
        self.assertEqual(self.dashboard.settings, initial_settings)

    def test_ui_components_survive_null_gtk_settings(self) -> None:
        from awcc_linux.gauges import GaugeRing
        from awcc_linux.history_chart import _xft_dpi

        with patch("gi.repository.Gtk.Settings.get_default", return_value=None):
            self.dashboard._sync_max_speed_motion()

            ring = GaugeRing(segmented=True)
            ring.set_speed(1500)
            result = ring._animate(None, Mock(get_frame_time=lambda: 1_000_000))
            self.assertEqual(result, GLib.SOURCE_CONTINUE)

            dpi = _xft_dpi()
            self.assertEqual(dpi, 96 * 1024)

            chart = self.dashboard.history_chart.charts["cpu"]
            surface = chart.plot.render(300, 150, time.clock_gettime(HISTORY_CLOCK))
            self.assertIsNotNone(surface)

    def test_render_survives_missing_theme_foreground_color(self) -> None:
        from awcc_linux.gauges import GaugeRing
        from awcc_linux.history_chart import HistoryPlot
        from awcc_linux.telemetry_history import TelemetryHistory

        plot = HistoryPlot(TelemetryHistory(), "cpu", "%", ())
        with patch.object(plot, "get_style_context") as mock_ctx:
            mock_ctx.return_value.lookup_color.return_value = (False, None)
            surface = plot.render(300, 150, time.clock_gettime(HISTORY_CLOCK))
            self.assertIsNotNone(surface)

        ring = GaugeRing(segmented=False)
        with patch.object(ring, "get_style_context") as mock_ctx:
            mock_ctx.return_value.lookup_color.return_value = (False, None)
            surface = ring.render(128)
            self.assertIsNotNone(surface)

        segmented_ring = GaugeRing(segmented=True)
        with patch.object(segmented_ring, "get_style_context") as mock_ctx:
            mock_ctx.return_value.lookup_color.return_value = (False, None)
            surface = segmented_ring.render(128)
            self.assertIsNotNone(surface)

    def test_dashboard_lifecycle_survives_null_gdk_display(self) -> None:
        from awcc_linux.ui import Dashboard

        with patch("gi.repository.Gdk.Display.get_default", return_value=None):
            dashboard = Dashboard(self.backend, Mock())
            self.assertIsNotNone(dashboard)
            dashboard.close()
            self.assertTrue(dashboard.closed)

    def test_snapshot_ready_monotonic_delivery_handles_clock_skew(self) -> None:
        chart = self.dashboard.history_chart
        chart.history.samples.clear()
        base_hw = replace(self.state, captured_at=datetime.now().astimezone())

        # Sample 1: delivered normally with monotonic_at
        snap1 = DashboardSnapshot(base_hw, ResourceMetrics(cpu_mhz=2000, cpu_max_mhz=4000), monotonic_at=time.monotonic() - 0.05)
        self.dashboard._snapshot_ready(snap1)
        self.assertEqual(len(chart.history.samples), 1)

        # Sample 2: simulate wall clock jumping backward/forward (captured_at shifted relative to real delivery)
        # Even with wall clock skew, monotonic delivery and target_at clamping prevent dropping the sample.
        snap2 = DashboardSnapshot(replace(base_hw, captured_at=snap1.hardware.captured_at - timedelta(seconds=2)),
                                  ResourceMetrics(cpu_mhz=2500, cpu_max_mhz=4000),
                                  monotonic_at=time.monotonic() - 0.02)
        self.dashboard._snapshot_ready(snap2)
        self.assertEqual(len(chart.history.samples), 2)
        self.assertGreater(chart.history.samples[1][0], chart.history.samples[0][0])
        self.assertEqual(chart.history.samples[1][1]["frequency"]["CPU"], 62.5)

    def test_gauge_ring_caches_texture_and_rotates_in_snapshot_without_reallocating(self) -> None:
        from awcc_linux.gauges import GaugeRing

        ring = GaugeRing(segmented=True)
        ring.fraction = 0.5
        ring.rpm = 2500
        ring.running = True

        with patch.object(ring, "get_width", return_value=128), \
             patch.object(ring, "get_height", return_value=128):
            # Frame 1: initial frame at angle 0.0
            snap1 = Gtk.Snapshot()
            ring.do_snapshot(snap1)
            cached_tex = ring._cached_texture
            self.assertIsNotNone(cached_tex)
            node1 = snap1.to_node()
            self.assertIsNotNone(node1)
            self.assertEqual(node1.get_node_type(), Gsk.RenderNodeType.TEXTURE_NODE)

            # Frame 2: animation advances angle, texture must be reused across frames
            ring.angle = 0.35
            snap2 = Gtk.Snapshot()
            ring.do_snapshot(snap2)
            self.assertIs(ring._cached_texture, cached_tex)
            node2 = snap2.to_node()
            self.assertIsNotNone(node2)
            self.assertEqual(node2.get_node_type(), Gsk.RenderNodeType.TRANSFORM_NODE)

            # Frame 3: fraction update invalidates cache and regenerates base texture
            ring.fraction = 0.75
            snap3 = Gtk.Snapshot()
            ring.do_snapshot(snap3)
            self.assertIsNotNone(ring._cached_texture)
            self.assertIsNot(ring._cached_texture, cached_tex)
