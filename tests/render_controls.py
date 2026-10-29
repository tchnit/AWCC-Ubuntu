"""Render only our GTK controls for visual QA using the no-write test fixture."""
from __future__ import annotations

import argparse
from dataclasses import replace
import math
from pathlib import Path
import sys
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gtk

from test_ui_controls import DashboardControlTests
from awcc_linux.ui import CSS
from awcc_linux.resource_telemetry import DashboardSnapshot
from awcc_linux.telemetry_history import HISTORY_CLOCK


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "research/results/ui-reliability-2026-10-13")
    parser.add_argument("--width", type=int, default=980)
    parser.add_argument("--height", type=int, default=780)
    parser.add_argument("--expanded", action="store_true", help="Show advanced profile and fan controls")
    parser.add_argument("--text-scale", type=float, default=1.0)
    parser.add_argument("--light", action="store_true")
    parser.add_argument("--section", choices=("overview", "modes", "fans", "led", "settings"), default="overview")
    parser.add_argument("--history-demo", action="store_true", help="Seed explicitly labelled synthetic chart history")
    args = parser.parse_args()
    fixture = DashboardControlTests()
    fixture.setUp()
    chart = fixture.dashboard.history_chart
    if args.history_demo:
        chart.history.samples.clear()
        now = time.clock_gettime(HISTORY_CLOCK)
        for index in range(61):
            resources = replace(fixture.resources.read(), cpu_mhz=2600 + 700 * math.sin(index / 5),
                                gpu_mhz=1000 + 500 * math.sin(index / 8), cpu_max_mhz=5000, gpu_max_mhz=2400,
                                cpu_percent=40 + 30 * math.sin(index / 5),
                                gpu_percent=45 + 35 * math.sin(index / 8))
            chart.history.append(DashboardSnapshot(fixture.state, resources), now - 60 + index)
        chart.refresh(False)
        fixture.dashboard.data_status_label.set_text("DỮ LIỆU MẪU · kiểm tra biểu đồ, không phải kết quả đo thực tế")
    fixture.dashboard.sections.set_visible_child_name(args.section)
    Gtk.Settings.get_default().set_property("gtk-xft-dpi", round(96 * 1024 * args.text_scale))
    from gi.repository import Adw
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_LIGHT if args.light else Adw.ColorScheme.FORCE_DARK)
    if args.expanded:
        fixture.dashboard.profile_toggle.set_active(True)
        fixture.dashboard.fan_controls_toggle.set_active(True)
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    window = Gtk.Window(title="AWCC · kiểm tra giao diện, không ghi phần cứng")
    window.set_default_size(args.width, args.height)
    shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    shell.append(fixture.dashboard.navigation)
    shell.append(fixture.dashboard)
    window.set_child(shell)
    window.present()
    loop = GLib.MainLoop()
    result = [1]

    def capture():
        try:
            destination = args.output
            destination.mkdir(parents=True, exist_ok=True)
            for name, widget in (
                ("dashboard", shell),
                ("led", fixture.dashboard.led_page),
                ("led-keyboard", fixture.dashboard.led_page.keyboard_grid),
                ("navigation", fixture.dashboard.navigation),
                ("hero", fixture.dashboard.hero),
                ("chart", fixture.dashboard.history_chart),
                ("temperature-history", fixture.dashboard.history_chart.charts["temperature"]),
                ("monitor-gauges", fixture.dashboard.monitor_gauges),
                ("fan-gauges", fixture.dashboard.fan_gauges),
                ("fan-history", fixture.dashboard.fan_history_chart),
                ("preset", fixture.dashboard.preset_box),
                ("sensors", fixture.dashboard.metrics),
                ("fans", fixture.dashboard.fan_list),
                ("session", fixture.dashboard.session_panel),
                ("profiles", fixture.dashboard.profile_box),
                ("safety", fixture.dashboard.control_group),
                ("settings", fixture.dashboard.settings_group),
            ):
                snapshot = Gtk.Snapshot()
                width, height = widget.get_width(), widget.get_height()
                if width <= 0 or height <= 0:
                    continue
                found, background = widget.get_style_context().lookup_color("window_bg_color")
                if not found:
                    raise RuntimeError("Missing window background color")
                bounds = Graphene.Rect()
                bounds.init(0, 0, width, height)
                snapshot.append_color(background, bounds)
                Gtk.WidgetPaintable.new(widget).snapshot(snapshot, width, height)
                node = snapshot.to_node()
                if node is None:
                    raise RuntimeError(f"No render node for {name}")
                texture = window.get_renderer().render_texture(node, None)
                target = destination / f"ui-{name}-status.png"
                if not texture.save_to_png(str(target)):
                    raise RuntimeError(f"Could not save {target}")
                print(f"Rendered {target}: {width}x{height}", flush=True)
            fixture.assert_no_hardware_requests()
            result[0] = 0
        except Exception as exc:
            print(f"Visual QA failed: {exc!r}", file=sys.stderr, flush=True)
        finally:
            window.destroy()
            fixture.doCleanups()
            loop.quit()
        return False

    GLib.timeout_add(1000, capture)
    loop.run()
    return result[0]


if __name__ == "__main__":
    raise SystemExit(main())
