"""Native GTK chart; Cairo renders to a texture without a gi-cairo bridge."""
from __future__ import annotations

import math
import time
from xml.sax.saxutils import escape

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gtk

from .telemetry_history import HISTORY_CLOCK, TelemetryHistory

COLORS = ("#3584e4", "#e66100", "#26a269", "#a347ba", "#c01c28", "#9c6e03")
TEMPERATURE_COLORS = ("#3584e4", "#e66100", "#a347ba", "#26a269")
SECTIONS = (
    ("cpu", "CPU", "%", (("usage", "CPU", "Tải CPU"), ("frequency", "CPU", "Xung CPU"))),
    ("memory", "Bộ nhớ RAM", "GiB", ()),
    ("gpu", "GPU", "%", (("usage", "GPU", "Tải GPU"), ("frequency", "GPU", "Xung GPU"))),
    ("temperature", "Nhiệt độ", "°C", ()),
)


def _xft_dpi() -> int:
    settings = Gtk.Settings.get_default()
    if settings is not None:
        try:
            dpi = settings.get_property("gtk-xft-dpi")
            if isinstance(dpi, (int, float)) and dpi > 0:
                return int(dpi)
        except (TypeError, ValueError):
            pass
    return 96 * 1024


class HistoryPlot(Gtk.Widget):
    def __init__(self, history: TelemetryHistory, group: str, unit: str, sources: tuple) -> None:
        super().__init__()
        self.history = history
        self.colors = TEMPERATURE_COLORS if group == "temperature" else COLORS
        self.group, self.unit, self.sources = group, unit, sources
        self._texture = None
        self._texture_key = None
        self.set_hexpand(True)
        self.set_accessible_role(Gtk.AccessibleRole.IMG)

    def do_measure(self, orientation, _for_size):
        return (0, 640, -1, -1) if orientation == Gtk.Orientation.HORIZONTAL else (150, 150, -1, -1)

    def series_color(self, label: str, index: int) -> str:
        if self.group == "temperature":
            name = label.casefold()
            index = (0 if "cpu" in name else 1 if "gpu" in name else
                     2 if "sodimm" in name or "ram" in name else 3)
        return self.colors[index % len(self.colors)]

    def series(self, now: float) -> dict:
        if not self.sources:
            return self.history.series(self.group, now)
        return {title: self.history.series(group, now).get(label, [])
                for group, label, title in self.sources}

    def latest(self) -> dict:
        groups = self.history.samples[-1][1] if self.history.samples else {}
        if not self.sources:
            return groups.get(self.group, {})
        return {title: groups.get(group, {}).get(label) for group, label, title in self.sources}

    def render(self, width: int, height: int, now: float) -> cairo.ImageSurface:
        scale = self.get_scale_factor()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * scale, height * scale)
        context = cairo.Context(surface)
        context.scale(scale, scale)
        font_scale = max(1, _xft_dpi() / (96 * 1024))
        context.select_font_face("Sans")
        context.set_font_size(12 * font_scale)
        _, foreground = self.get_style_context().lookup_color("window_fg_color")
        fg = (foreground.red, foreground.green, foreground.blue) if foreground is not None else (1.0, 1.0, 1.0)
        data = self.series(now)
        values = [value for segments in data.values() for segment in segments for _, value in segment]
        minimum = min([0, *values])
        maximum = max([1, *values])
        if self.group in ("cpu", "gpu"):
            maximum = max(100, math.ceil(maximum / 25) * 25)
        else:
            step = 10 ** math.floor(math.log10(maximum))
            maximum = math.ceil(maximum * 1.1 / step) * step
        left, top, right, bottom = 58 * font_scale, 26 * font_scale, width - 12, height - 30 * font_scale
        plot_width, plot_height = max(1, right - left), max(1, bottom - top)

        def text(label, x, y):
            context.set_source_rgba(*fg, .78)
            context.move_to(x, y)
            context.show_text(label)

        text(self.unit, left, 14 * font_scale)
        ticks = 4
        for index in range(ticks + 1):
            y = top + plot_height * index / ticks
            value = maximum - (maximum - minimum) * index / ticks
            label = f"{value:.0f}" if maximum >= 10 else f"{value:.1f}"
            text(label, left - context.text_extents(label).width - 10, y + 4)
            context.set_source_rgba(*fg, .12)
            context.set_line_width(1)
            context.move_to(left, y)
            context.line_to(right, y)
            context.stroke()
        for index in range(7):
            x = left + plot_width * index / 6
            context.set_source_rgba(*fg, .10)
            context.move_to(x, top)
            context.line_to(x, bottom)
            context.stroke()
            if plot_width < 500 * font_scale and index not in (0, 3, 6):
                continue
            seconds = round(self.history.seconds * (1 - index / 6))
            is_vi = getattr(self, "language", "vi") == "vi"
            label = ("Bây giờ" if is_vi else "Now") if index == 6 else f"{seconds} s"
            label_width = context.text_extents(label).width
            text(label, min(right - label_width, max(left, x - label_width / 2)), height - 6)

        context.save()
        context.rectangle(left, top - 3, plot_width, plot_height + 6)
        context.clip()
        for index, (label, segments) in enumerate(data.items()):
            color = Gdk.RGBA()
            color.parse(self.series_color(label, index))
            context.set_source_rgb(color.red, color.green, color.blue)
            context.set_line_width(2)
            for segment in segments:
                points = [(left + (at - now + self.history.seconds) / self.history.seconds * plot_width,
                           bottom - (value - minimum) / (maximum - minimum) * plot_height) for at, value in segment]
                context.move_to(*points[0])
                for point in points[1:]:
                    context.line_to(*point)
                context.stroke_preserve()
                context.line_to(points[-1][0], bottom)
                context.line_to(points[0][0], bottom)
                context.close_path()
                context.set_source_rgba(color.red, color.green, color.blue, .08)
                context.fill()
                context.set_source_rgb(color.red, color.green, color.blue)
                context.arc(*points[-1], 2.5, 0, math.tau)
                context.fill()
        context.restore()
        if not values:
            is_vi = getattr(self, "language", "vi") == "vi"
            text("Đang thu thập mẫu…" if is_vi else "Collecting samples…", left + 8, top + plot_height / 2)
        return surface

    def do_snapshot(self, snapshot):
        width, height = self.get_width(), self.get_height()
        if width <= 0 or height <= 0:
            return
        _, foreground = self.get_style_context().lookup_color("window_fg_color")
        key = (
            width,
            height,
            self.get_scale_factor(),
            foreground.to_string() if foreground is not None else "",
            _xft_dpi(),
            self.colors,
            self.history.seconds,
            getattr(self, "language", "vi"),
        )
        # Scrolling snapshots the same plot repeatedly; rasterize only after data or style changes.
        if self._texture is None or self._texture_key != key:
            surface = self.render(width, height, time.clock_gettime(HISTORY_CLOCK))
            surface.flush()
            self._texture = Gdk.MemoryTexture.new(
                surface.get_width(), surface.get_height(), Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
                GLib.Bytes.new(bytes(surface.get_data())), surface.get_stride(),
            )
            self._texture_key = key
        bounds = Graphene.Rect()
        bounds.init(0, 0, width, height)
        snapshot.append_texture(self._texture, bounds)


class TimeSeriesChart(Gtk.Box):
    def __init__(self, history: TelemetryHistory, name: str, title: str, unit: str, sources: tuple) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add_css_class("history-chart")
        self.history = history
        self.title = title
        self.stale = False
        self.heading = Gtk.Label(label=title, xalign=0)
        self.heading.add_css_class("heading")
        self.append(self.heading)
        self.plot = HistoryPlot(history, name, unit, sources)
        self.append(self.plot)
        self.legend = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE)
        self.legend.set_can_focus(False)
        self.legend.set_min_children_per_line(1)
        self.legend.set_max_children_per_line(4)
        self.legend.set_column_spacing(16)
        self.legend.set_row_spacing(6)
        self.append(self.legend)
        self.legend_labels = {}
        self.language = "vi"
        self.refresh(False)

    def refresh(self, stale: bool) -> None:
        self.stale = stale
        group, unit = self.plot.group, self.plot.unit
        data = self.plot.series(time.clock_gettime(HISTORY_CLOCK))
        latest = self.plot.latest()
        for label in tuple(self.legend_labels):
            if label not in data:
                self.legend.remove(self.legend_labels.pop(label).get_parent())
        descriptions = []
        is_vi = getattr(self, "language", "vi") == "vi"
        label_map = {
            "Đang dùng": "Used",
            "Tổng RAM": "Total RAM",
            "Đang chạy": "Running",
            "Tải CPU": "CPU Load",
            "Xung CPU": "CPU Clock",
            "Tải GPU": "GPU Load",
            "Xung GPU": "GPU Clock",
        }
        for index, label in enumerate(data):
            if label not in self.legend_labels:
                widget = Gtk.Label(xalign=0, wrap=True, max_width_chars=28)
                self.legend.insert(widget, -1)
                self.legend_labels[label] = widget
            value = latest.get(label) if not stale else None
            reading = f"{value:.1f}" if value is not None and group == "memory" else f"{value:.0f}" if value is not None else "—"
            disp_label = label_map.get(label, label) if not is_vi else label
            description = f"{disp_label} · {reading} {unit}"
            descriptions.append(description)
            marker = "━━"
            self.legend_labels[label].set_markup(
                f'<span foreground="{self.plot.series_color(label, index)}">{marker}</span> {escape(description)}'
            )
        desc_extra = (
            ("Dữ liệu cũ" if is_vi else "Stale data")
            if stale
            else (f"{self.history.seconds} giây gần nhất; thiếu dữ liệu sẽ ngắt đoạn" if is_vi else f"Last {self.history.seconds} seconds; gaps indicate missing data")
        )
        self.plot.update_property(
            [Gtk.AccessibleProperty.LABEL, Gtk.AccessibleProperty.DESCRIPTION],
            [f"{self.title}. " + "; ".join(descriptions), desc_extra],
        )
        self.plot._texture = None
        self.plot.queue_draw()


class ResourceMonitor(Gtk.Box):
    def __init__(self, language: str = "vi") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.history = TelemetryHistory()
        self.charts = {}
        self.language = language
        self.status_label = Gtk.Label(xalign=0, wrap=True)
        self.status_label.add_css_class("dim-label")
        self.append(self.status_label)
        titles = {
            "vi": {"cpu": "CPU", "memory": "Bộ nhớ RAM", "gpu": "GPU", "temperature": "Nhiệt độ"},
            "en": {"cpu": "CPU", "memory": "RAM Memory", "gpu": "GPU", "temperature": "Temperature"},
        }
        for name, title, unit, sources in SECTIONS:
            c_title = titles.get(language, titles["vi"]).get(name, title)
            chart = TimeSeriesChart(self.history, name, c_title, unit, sources)
            chart.language = language
            chart.plot.language = language
            self.charts[name] = chart
            self.append(chart)
        self.refresh(False)

    def set_language(self, lang: str) -> None:
        self.language = lang
        titles = {
            "vi": {"cpu": "CPU", "memory": "Bộ nhớ RAM", "gpu": "GPU", "temperature": "Nhiệt độ"},
            "en": {"cpu": "CPU", "memory": "RAM Memory", "gpu": "GPU", "temperature": "Temperature"},
        }
        for name, chart in self.charts.items():
            chart.language = lang
            chart.plot.language = lang
            chart.title = titles.get(lang, titles["vi"]).get(name, chart.title)
            chart.heading.set_text(chart.title)
        self.refresh(self.stale)

    def refresh(self, stale: bool) -> None:
        self.stale = stale
        is_vi = getattr(self, "language", "vi") == "vi"
        if is_vi:
            self.status_label.set_text(
                "Dữ liệu cũ · chờ mẫu mới; lịch sử được giữ nguyên" if stale else
                "Đang thu thập mẫu · giá trị thiếu sẽ hiện —" if not self.history.samples else
                f"{self.history.seconds} giây gần nhất · xung theo % tối đa · khoảng trống là thiếu dữ liệu"
            )
        else:
            self.status_label.set_text(
                "Stale data · awaiting fresh sample; history is preserved" if stale else
                "Collecting samples · missing values show —" if not self.history.samples else
                f"Last {self.history.seconds} seconds · clock as % of max · gaps indicate missing data"
            )
        for chart in self.charts.values():
            chart.refresh(stale)
