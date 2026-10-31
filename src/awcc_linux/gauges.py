"""Read-only circular resource and fan indicators from cached snapshots."""
from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gtk

from .models import SystemSnapshot
from .resource_telemetry import ResourceMetrics
from .telemetry_history import frequency_percent


def valid(value) -> bool:
    return value is not None and math.isfinite(value) and value >= 0


def _system_animations_enabled() -> bool:
    settings = Gtk.Settings.get_default()
    return bool(settings.get_property("gtk-enable-animations")) if settings is not None else True


class GaugeRing(Gtk.Widget):
    def __init__(self, segmented: bool) -> None:
        super().__init__()
        self.segmented = segmented
        self.color = (.50, .53, 1)
        self.animations_enabled = True
        self.fraction = None
        self.running = False
        self.rpm = 0.0
        self.last_frame_time = None
        self.angle = 0.0
        self.tick_id = 0
        self._cached_texture: Gdk.MemoryTexture | None = None
        self._cache_key: tuple | None = None
        self.connect("map", lambda *_: self.set_speed(self.rpm))
        self.connect("unmap", lambda *_: self.stop_animation())
        self.set_halign(Gtk.Align.CENTER)
        self.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)

    def set_speed(self, rpm: float | None) -> None:
        self.rpm = rpm if self.segmented and valid(rpm) else 0.0
        self.running = self.rpm > 0
        animate = (
            self.running
            and self.animations_enabled
            and self.get_mapped()
            and _system_animations_enabled()
        )
        if animate and not self.tick_id:
            self.tick_id = self.add_tick_callback(self._animate)
        elif not animate:
            self.stop_animation()
        self.queue_draw()

    def stop_animation(self) -> None:
        if self.tick_id:
            self.remove_tick_callback(self.tick_id)
            self.tick_id = 0
        self.angle = 0.0
        self.last_frame_time = None
        self.queue_draw()

    def _animate(self, _widget, frame_clock):
        if not self.animations_enabled or not _system_animations_enabled():
            self.tick_id = 0
            self.angle = 0.0
            self.last_frame_time = None
            self.queue_draw()
            return GLib.SOURCE_REMOVE
        now = frame_clock.get_frame_time()
        if self.last_frame_time is not None:
            # 3000 RPM maps to one visual turn per second to keep the ring readable.
            self.angle = (self.angle + (now - self.last_frame_time) / 1_000_000
                          * self.rpm / 3000 * math.tau) % math.tau
        self.last_frame_time = now
        self.queue_draw()
        return GLib.SOURCE_CONTINUE

    def do_measure(self, _orientation, _for_size):
        return 128, 128, -1, -1

    def render(self, size: int, angle: float | None = None) -> cairo.ImageSurface:
        if angle is None:
            angle = self.angle
        scale = self.get_scale_factor()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size * scale, size * scale)
        context = cairo.Context(surface)
        context.scale(scale, scale)
        _, fg_color = self.get_style_context().lookup_color("window_fg_color")
        fg = (fg_color.red, fg_color.green, fg_color.blue) if fg_color is not None else (1.0, 1.0, 1.0)
        center, radius = size / 2, size / 2 - 9
        start, sweep = math.radians(120), math.tau if self.segmented else math.radians(300)
        context.set_line_width(1)
        context.set_source_rgba(*fg, .18)
        context.arc(center, center, radius - 10, 0, math.tau)
        context.stroke()
        context.set_line_width(7 if self.segmented else 4)
        fraction = min(1, max(0, self.fraction)) if self.fraction is not None else 0
        if self.segmented:
            context.save()
            context.translate(center, center)
            context.rotate(angle)
            context.translate(-center, -center)
            # Shading keeps rotation visible even when all dashes are filled.
            for index in range(40):
                active = index / 40 < fraction
                opacity = (1 if active else .18) * (.4 + .6 * (index + 1) / 40)
                context.set_source_rgba(*self.color, opacity)
                context.arc(center, center, radius, start + index * sweep / 40,
                            start + (index + .72) * sweep / 40)
                context.stroke()
            context.restore()
        else:
            context.set_source_rgba(*fg, .20)
            context.arc(center, center, radius, start, start + sweep)
            context.stroke()
            if fraction > 0:
                context.set_source_rgb(*self.color)
                context.arc(center, center, radius, start, start + sweep * fraction)
                context.stroke()
        return surface

    def do_snapshot(self, snapshot):
        size = min(self.get_width(), self.get_height())
        if size <= 0:
            return
        scale = self.get_scale_factor()
        _, fg_color = self.get_style_context().lookup_color("window_fg_color")
        fg = (fg_color.red, fg_color.green, fg_color.blue) if fg_color is not None else (1.0, 1.0, 1.0)
        fraction = min(1, max(0, self.fraction)) if self.fraction is not None else 0
        cache_key = (size, scale, self.color, fg, fraction, self.segmented)
        if self._cached_texture is None or self._cache_key != cache_key:
            surface = self.render(size, angle=0.0)
            surface.flush()
            self._cached_texture = Gdk.MemoryTexture.new(
                surface.get_width(), surface.get_height(), Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
                GLib.Bytes.new(bytes(surface.get_data())), surface.get_stride(),
            )
            self._cache_key = cache_key

        if self.segmented and self.angle != 0.0:
            center = Graphene.Point()
            center.init(self.get_width() / 2, self.get_height() / 2)
            snapshot.save()
            snapshot.translate(center)
            snapshot.rotate(math.degrees(self.angle))
            bounds = Graphene.Rect()
            bounds.init(-size / 2, -size / 2, size, size)
            snapshot.append_texture(self._cached_texture, bounds)
            snapshot.restore()
        else:
            bounds = Graphene.Rect()
            bounds.init((self.get_width() - size) / 2, (self.get_height() - size) / 2, size, size)
            snapshot.append_texture(self._cached_texture, bounds)


class DialGauge(Gtk.Box):
    def __init__(self, title: str, unit: str, segmented: bool) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.add_css_class("dial-gauge")
        self.title, self.unit = title, unit
        self.set_accessible_role(Gtk.AccessibleRole.IMG)
        overlay = Gtk.Overlay()
        self.ring = GaugeRing(segmented)
        overlay.set_child(self.ring)
        reading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        reading.set_halign(Gtk.Align.CENTER)
        reading.set_valign(Gtk.Align.CENTER)
        self.value_label = Gtk.Label(label="—")
        self.value_label.add_css_class("dial-value")
        unit_label = Gtk.Label(label=unit)
        unit_label.add_css_class("dim-label")
        unit_label.add_css_class("caption")
        reading.append(self.value_label)
        reading.append(unit_label)
        overlay.add_overlay(reading)
        self.append(overlay)
        self.heading = Gtk.Label(label=title, wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=18)
        self.heading.add_css_class("heading")
        self.append(self.heading)
        self.detail_label = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=18)
        self.detail_label.add_css_class("caption")
        self.detail_label.add_css_class("dim-label")
        self.append(self.detail_label)

    def update(self, value, maximum, detail: str, stale: bool, lang: str = "vi") -> None:
        value = value if valid(value) and not stale else None
        self.value_label.set_text(f"{value:.0f}" if value is not None else "—")
        self.ring.fraction = value / maximum if value is not None and valid(maximum) and maximum > 0 else None
        self.ring.set_speed(value)
        is_vi = lang == "vi"
        detail = (
            ("Dữ liệu cũ" if is_vi else "Stale data")
            if stale
            else ("Thiếu dữ liệu" if is_vi else "Missing data")
            if value is None
            else detail
        )
        self.detail_label.set_text(detail)
        description = f"{self.title}: {self.value_label.get_text()} {self.unit}. {detail}"
        self.update_property([Gtk.AccessibleProperty.LABEL], [description])
        if self.ring.segmented:
            desc_extra = (
                " Vòng xoay nhanh/chậm theo RPM; tốc độ hiển thị đã được giảm để dễ nhìn."
                if is_vi
                else " Ring rotates according to RPM; visual speed scaled for readability."
            )
            description += desc_extra
        self.set_tooltip_text(description)
        self.ring.queue_draw()


class GaugePanel(Gtk.FlowBox):
    def __init__(self, resource_mode: bool = False) -> None:
        super().__init__(selection_mode=Gtk.SelectionMode.NONE)
        self.resource_mode = resource_mode
        self.language = "vi"
        self.color = (.50, .53, 1)
        self.animations_enabled = True
        self.gauges = {}
        self.set_can_focus(False)
        self.set_homogeneous(True)
        self.set_min_children_per_line(1)
        self.set_max_children_per_line(4)
        self.set_column_spacing(8)
        self.set_row_spacing(12)
        self.add_css_class("gauge-panel")

    def refresh(self, state: SystemSnapshot, stale: bool, resources: ResourceMetrics | None = None) -> None:
        entries = []
        is_vi = getattr(self, "language", "vi") == "vi"
        if self.resource_mode:
            resources = resources or ResourceMetrics()
            ram = frequency_percent(resources.ram_used_bytes, resources.ram_total_bytes)
            res_details = (
                ("CPU", resources.cpu_percent, "Tải toàn CPU" if is_vi else "All-core CPU load"),
                ("iGPU", resources.igpu_percent, "Intel · tiến trình đọc được" if is_vi else "Intel · readable processes"),
                ("GPU", resources.gpu_percent, "NVIDIA · GPU rời" if is_vi else "NVIDIA · discrete GPU"),
                ("RAM", ram, "Bộ nhớ đang dùng" if is_vi else "Memory in use"),
            )
            for label, value, detail in res_details:
                value = value if valid(value) and value <= 100 else None
                entries.append((("usage", label), label, "%", False, value, 100, detail))
        provider = "AWCC" if state.awcc_fans else "dell_smm"
        for fan in ((state.awcc_fans or state.fans) if not self.resource_mode else ()):
            maximum = getattr(fan, "max_rpm", None)
            detail = f"{provider} · {'kênh' if is_vi else 'channel'} {fan.channel}"
            if valid(maximum) and maximum > 0 and valid(fan.rpm):
                detail += f" · {fan.rpm / maximum * 100:.0f}% {'mốc tham chiếu' if is_vi else 'of reference'}"
            else:
                detail += f" · {'thiếu mốc RPM' if is_vi else 'reference RPM missing'}"
            fan_label = fan.label
            if not is_vi and "Quạt" in fan_label:
                fan_label = fan_label.replace("Quạt", "Fan")
            entries.append(((provider, fan.channel), f"{fan_label} {fan.channel}", "RPM", True,
                            fan.rpm, maximum, detail))
        self.set_visible(bool(entries))
        keys = {entry[0] for entry in entries}
        for key in tuple(self.gauges):
            if key not in keys:
                self.remove(self.gauges.pop(key).get_parent())
        for index, (key, title, unit, segmented, value, maximum, detail) in enumerate(entries):
            if key not in self.gauges:
                gauge = DialGauge(title, unit, segmented)
                self.insert(gauge, -1)
                gauge.get_parent().set_focusable(False)
                self.gauges[key] = gauge
            gauge = self.gauges[key]
            if gauge.get_parent().get_index() != index:
                self.remove(gauge.get_parent())
                self.insert(gauge, index)
                gauge.get_parent().set_focusable(False)
            gauge.title = title
            gauge.heading.set_text(title)
            gauge.ring.color = self.color
            gauge.ring.animations_enabled = self.animations_enabled
            gauge.update(value, maximum, detail, stale, lang=getattr(self, "language", "vi"))
