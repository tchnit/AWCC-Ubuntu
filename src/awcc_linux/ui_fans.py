"""Fans tab builder, FanRow list widget, and Boost hold-progress ring."""
from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gtk  # noqa: E402

from .gauges import GaugePanel
from .history_chart import TimeSeriesChart
from .i18n import t


class _HoldProgressRing(Gtk.Widget):
    """Non-interactive Cairo reactor/turbine overlay ring rendered via Gdk.MemoryTexture."""

    def __init__(self) -> None:
        super().__init__(can_target=False, focusable=False, hexpand=True, vexpand=True)
        self.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)
        self.progress: float = 0.0
        self.holding: bool = False
        self.animate: bool = True
        self.accent: tuple[float, float, float] = (1.0, 1.0, 1.0)
        self._phase: float = 0.0
        self._last_frame_time: int | None = None
        self._tick_id: int = 0
        self._texture: Gdk.MemoryTexture | None = None
        self._cache_key: tuple | None = None
        self.connect("map", lambda *_: self._sync_tick())
        self.connect("unmap", lambda *_: self.stop_animation())

    def set_state(
        self,
        progress: float,
        holding: bool,
        accent: tuple[float, float, float],
        animate: bool = True,
    ) -> None:
        progress = min(1.0, max(0.0, progress))
        changed = (progress, holding, accent, animate) != (
            self.progress, self.holding, self.accent, self.animate
        )
        if progress > 0.0 and not holding and animate:
            self._phase = (progress * math.tau * 2.5) % math.tau
        self.progress = progress
        self.holding = holding
        self.accent = accent
        self.animate = animate
        self._sync_tick()
        if changed or (progress > 0.0 and animate):
            self.queue_draw()

    def _sync_tick(self) -> None:
        should_spin = self.holding and self.animate and self.get_mapped()
        if should_spin and not self._tick_id:
            self._last_frame_time = None
            self._tick_id = self.add_tick_callback(self._on_tick)
        elif not should_spin:
            self.stop_animation()

    def stop_animation(self) -> None:
        if self._tick_id:
            self.remove_tick_callback(self._tick_id)
            self._tick_id = 0
        self._last_frame_time = None
        if not self.holding and self.progress <= 0.0:
            self._phase = 0.0

    def _on_tick(self, _widget, frame_clock) -> bool:
        if not (self.holding and self.animate and self.get_mapped()):
            self._tick_id = 0
            self._last_frame_time = None
            return GLib.SOURCE_REMOVE
        now = frame_clock.get_frame_time()
        if self._last_frame_time is not None:
            dt = max(0.0, (now - self._last_frame_time) / 1_000_000.0)
            self._phase = (self._phase + dt * 2.8) % math.tau
        self._last_frame_time = now
        self.queue_draw()
        return GLib.SOURCE_CONTINUE

    def do_snapshot(self, snapshot) -> None:
        progress = 1.0 if self.holding else self.progress
        if progress <= 0.0:
            return
        size = min(self.get_width(), self.get_height())
        if size <= 0:
            return
        scale = max(1, self.get_scale_factor())
        phase = self._phase if self.animate else 0.0
        key = (size, scale, round(progress, 3), self.holding, self.accent, round(phase, 2))
        if self._texture is None or self._cache_key != key:
            px = size * scale
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
            ctx = cairo.Context(surface)
            ctx.scale(scale, scale)
            r, g, b = self.accent
            cx = cy = size / 2.0
            radius = max(size / 2.0 - 7.0, 12.0)
            start = -math.pi / 2.0
            end = start + math.tau * progress

            glow_alpha = 0.34 if self.holding else (0.06 + 0.28 * (progress ** 1.4))
            core = cairo.RadialGradient(cx, cy, 4.0, cx, cy, radius)
            core.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, glow_alpha * 0.45)
            core.add_color_stop_rgba(0.55, r, g, b, glow_alpha * 0.55)
            core.add_color_stop_rgba(1.0, r, g, b, glow_alpha)
            ctx.set_source(core)
            ctx.arc(cx, cy, radius, 0.0, math.tau)
            ctx.fill()

            tick_count = 24
            tick_inner = max(radius - 11.5, 6.0)
            tick_outer = max(radius - 6.5, 8.0)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            for idx in range(tick_count):
                frac = idx / tick_count
                theta = start + frac * math.tau
                lit = self.holding or frac <= progress
                if lit:
                    if self.holding:
                        wave = 0.5 + 0.5 * math.cos(theta - phase * 2.0)
                        alpha = 0.50 + 0.45 * wave
                    else:
                        head_dist = max(0.0, 1.0 - (progress - frac) * 4.5)
                        alpha = 0.42 + 0.55 * head_dist
                    mix_w = 0.55 if (self.holding or progress - frac < 0.14) else 0.15
                    ctx.set_source_rgba(
                        r + (1.0 - r) * mix_w,
                        g + (1.0 - g) * mix_w,
                        b + (1.0 - b) * mix_w,
                        alpha,
                    )
                    ctx.set_line_width(2.2)
                else:
                    ctx.set_source_rgba(r, g, b, 0.16)
                    ctx.set_line_width(1.5)
                cos_t, sin_t = math.cos(theta), math.sin(theta)
                ctx.move_to(cx + tick_inner * cos_t, cy + tick_inner * sin_t)
                ctx.line_to(cx + tick_outer * cos_t, cy + tick_outer * sin_t)
                ctx.stroke()

            inner_r = max(radius - 15.5, 5.0)
            spin = -phase * 1.35 if self.holding else -(progress ** 1.4) * math.tau * 2.4
            ctx.set_line_width(1.8)
            for offset in (0.0, math.pi):
                a0 = spin + offset
                a1 = a0 + (0.95 if self.holding else 0.45 + 0.55 * progress)
                ctx.set_source_rgba(1.0, 1.0, 1.0, 0.55 if self.holding else 0.25 + 0.45 * progress)
                ctx.arc(cx, cy, inner_r, a0, a1)
                ctx.stroke()

            ctx.set_line_width(5.5)
            ctx.set_source_rgba(r, g, b, 0.20)
            ctx.arc(cx, cy, radius, 0.0, math.tau)
            ctx.stroke()

            if self.holding:
                for arc_off in (0.0, math.pi):
                    a0 = phase + arc_off
                    a1 = a0 + math.pi * 0.65
                    ctx.set_line_width(9.0)
                    ctx.set_source_rgba(r, g, b, 0.26)
                    ctx.arc(cx, cy, radius, a0, a1)
                    ctx.stroke()
                    ctx.set_line_width(4.5)
                    ctx.set_source_rgba(r, g, b, 0.95)
                    ctx.arc(cx, cy, radius, a0, a1)
                    ctx.stroke()
                    ctx.set_line_width(1.8)
                    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.90)
                    ctx.arc(cx, cy, radius, a0, a1)
                    ctx.stroke()
                for node_off in (0.0, math.pi):
                    na = phase + math.pi * 0.65 + node_off
                    nx, ny = cx + radius * math.cos(na), cy + radius * math.sin(na)
                    flare = cairo.RadialGradient(nx, ny, 0.5, nx, ny, 7.5)
                    flare.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.98)
                    flare.add_color_stop_rgba(0.45, r, g, b, 0.70)
                    flare.add_color_stop_rgba(1.0, r, g, b, 0.0)
                    ctx.set_source(flare)
                    ctx.arc(nx, ny, 7.5, 0.0, math.tau)
                    ctx.fill()
            else:
                ctx.set_line_width(9.5)
                ctx.set_source_rgba(r, g, b, 0.24 + 0.16 * progress)
                ctx.arc(cx, cy, radius, start, end)
                ctx.stroke()

                ctx.set_line_width(4.8)
                ctx.set_source_rgba(r, g, b, 0.96)
                ctx.arc(cx, cy, radius, start, end)
                ctx.stroke()

                ctx.set_line_width(1.8)
                ctx.set_source_rgba(1.0, 1.0, 1.0, 0.92)
                ctx.arc(cx, cy, radius, start, end)
                ctx.stroke()

                tip_x = cx + radius * math.cos(end)
                tip_y = cy + radius * math.sin(end)
                tip_r = 6.5 + 3.0 * progress
                flare = cairo.RadialGradient(tip_x, tip_y, 0.5, tip_x, tip_y, tip_r)
                flare.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 1.0)
                flare.add_color_stop_rgba(0.4, r, g, b, 0.80)
                flare.add_color_stop_rgba(1.0, r, g, b, 0.0)
                ctx.set_source(flare)
                ctx.arc(tip_x, tip_y, tip_r, 0.0, math.tau)
                ctx.fill()

            surface.flush()
            self._texture = Gdk.MemoryTexture.new(
                px, px, Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
                GLib.Bytes.new(bytes(surface.get_data())), surface.get_stride(),
            )
            self._cache_key = key

        bounds = Graphene.Rect()
        bounds.init((self.get_width() - size) / 2.0, (self.get_height() - size) / 2.0, size, size)
        snapshot.append_texture(self._texture, bounds)


class FanRow(Gtk.ListBoxRow):
    def __init__(self) -> None:
        super().__init__()
        self.set_activatable(False)
        self.set_selectable(False)
        self.set_focusable(False)
        self.add_css_class("fan-row")
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.set_margin_top(10)
        row.set_margin_bottom(10)
        row.set_margin_start(14)
        row.set_margin_end(14)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        left.set_hexpand(True)
        self.title_label = Gtk.Label(xalign=0, wrap=True)
        self.title_label.add_css_class("heading")
        self.subtitle_label = Gtk.Label(xalign=0, wrap=True)
        self.subtitle_label.add_css_class("dim-label")
        self.subtitle_label.add_css_class("caption")
        left.append(self.title_label)
        left.append(self.subtitle_label)
        self.value_label = Gtk.Label(xalign=1)
        self.value_label.add_css_class("fan-rpm")
        row.append(left)
        row.append(self.value_label)
        self.set_child(row)

    def update(self, title: str, subtitle: str, value: str) -> None:
        self.title_label.set_text(title)
        self.subtitle_label.set_text(subtitle)
        self.value_label.set_text(value)


def build_fans_page(dashboard) -> Gtk.Box:
    lang = dashboard.settings.language
    fan_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    dashboard.fans_heading = dashboard._section_title(
        t("fans.heading", lang),
        t("fans.sub", lang),
    )
    fan_section.append(dashboard.fans_heading)

    dashboard.max_speed_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    dashboard.max_speed_panel.add_css_class("nitro-panel")
    dashboard.max_speed_button = Gtk.Button()
    dashboard.max_speed_button.add_css_class("nitro-boost")
    dashboard.max_speed_button.update_property(
        [Gtk.AccessibleProperty.LABEL], [t("fans.max_speed_acc_label", lang)]
    )
    boost_face = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=2,
        halign=Gtk.Align.CENTER,
        valign=Gtk.Align.CENTER,
    )
    for text, style in (("⚡︎", "nitro-bolt"), ("BOOST", "nitro-title"), ("MAX SPEED", "nitro-subtitle")):
        label = Gtk.Label(label=text)
        label.add_css_class(style)
        boost_face.append(label)
        if style == "nitro-subtitle":
            dashboard.max_speed_subtitle = label
    dashboard.max_speed_ring = _HoldProgressRing()
    boost_overlay = Gtk.Overlay()
    boost_overlay.set_child(boost_face)
    boost_overlay.add_overlay(dashboard.max_speed_ring)
    dashboard.max_speed_button.set_child(boost_overlay)
    dashboard.max_speed_frame = Gtk.AspectFrame(ratio=1.0, obey_child=False, halign=Gtk.Align.CENTER)
    dashboard.max_speed_frame.set_child(dashboard.max_speed_button)
    dashboard.max_speed_panel.append(dashboard.max_speed_frame)
    dashboard.max_speed_button.set_tooltip_text(t("fans.max_speed_tooltip", lang))
    dashboard.max_speed_button.connect("clicked", dashboard._request_max_speed)
    for controller in list(dashboard.max_speed_button.observe_controllers()):
        if isinstance(controller, Gtk.GestureClick):
            controller.connect("pressed", dashboard._on_max_speed_press)
            controller.connect("released", lambda *_args: dashboard._cancel_hold_charge())
            controller.connect("cancel", dashboard._on_max_speed_gesture_cancel)
            break
    hold_key = Gtk.EventControllerKey()
    hold_key.connect("key-pressed", dashboard._on_max_speed_key_pressed)
    hold_key.connect("key-released", dashboard._on_max_speed_key_released)
    dashboard.max_speed_button.add_controller(hold_key)

    dashboard.fan_gauges = GaugePanel()
    dashboard.fan_gauges.language = lang
    fan_section.append(dashboard.fan_gauges)
    fan_section.append(dashboard.max_speed_panel)

    dashboard.fan_history_chart = TimeSeriesChart(
        dashboard.history_chart.history, "fans", t("fans.chart_title", lang), "RPM", ()
    )
    dashboard.fan_history_chart.language = lang
    dashboard.fan_history_chart.plot.language = lang
    fan_section.append(dashboard.fan_history_chart)

    dashboard.fan_list = Gtk.ListBox()
    dashboard.fan_list.add_css_class("boxed-list")
    dashboard.fan_list.set_selection_mode(Gtk.SelectionMode.NONE)
    dashboard.fan_empty = Gtk.Label(label=t("fans.empty", lang))
    dashboard.fan_empty.add_css_class("empty-state")
    dashboard.fan_list.set_placeholder(dashboard.fan_empty)
    fan_section.append(dashboard.fan_list)
    fan_section.append(dashboard.fans_card)
    return fan_section
