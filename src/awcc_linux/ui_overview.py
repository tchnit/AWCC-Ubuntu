"""Overview tab builder and reusable MetricCard widget."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .gauges import GaugePanel
from .history_chart import ResourceMonitor
from .i18n import t


class MetricCard(Gtk.Box):
    def __init__(self, title: str, value: str = "—", subtitle: str = "") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add_css_class("metric-card")
        self.title_label = Gtk.Label(label=title, xalign=0)
        self.title_label.add_css_class("metric-title")
        self.value_label = Gtk.Label(label=value, xalign=0)
        self.value_label.add_css_class("metric-value")
        self.value_label.set_wrap(True)
        self.value_label.set_max_width_chars(12)
        self.subtitle_label = Gtk.Label(label=subtitle, xalign=0)
        self.subtitle_label.add_css_class("dim-label")
        self.subtitle_label.set_wrap(True)
        self.subtitle_label.set_max_width_chars(22)
        self.append(self.title_label)
        self.append(self.value_label)
        self.append(self.subtitle_label)

    def set_title(self, title: str) -> None:
        self.title_label.set_text(title)

    def update(self, value: str, subtitle: str = "") -> None:
        self.value_label.set_text(value)
        self.subtitle_label.set_text(subtitle)


def build_overview_page(dashboard) -> Gtk.Box:
    lang = dashboard.settings.language
    overview = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    dashboard.overview_heading = dashboard._section_title(
        t("overview.resources_heading", lang),
        t("overview.resources_sub", lang),
    )
    overview.append(dashboard.overview_heading)

    dashboard.monitor_gauges = GaugePanel(resource_mode=True)
    dashboard.monitor_gauges.language = lang
    overview.append(dashboard.monitor_gauges)

    dashboard.history_chart = ResourceMonitor(language=lang)
    overview.append(dashboard.history_chart)

    dashboard.metrics = Gtk.FlowBox()
    dashboard.metrics.set_can_focus(False)
    dashboard.metrics.set_selection_mode(Gtk.SelectionMode.NONE)
    dashboard.metrics.set_min_children_per_line(1)
    dashboard.metrics.set_max_children_per_line(5)
    dashboard.metrics.set_homogeneous(True)
    dashboard.metrics.set_column_spacing(8)
    dashboard.metrics.set_row_spacing(8)

    dashboard.fans_card = MetricCard(t("overview.card_running_fans", lang))
    dashboard.cpu_usage_card = MetricCard(t("overview.card_cpu_usage", lang))
    dashboard.gpu_usage_card = MetricCard(t("overview.card_gpu_usage", lang))
    for card in (dashboard.cpu_usage_card, dashboard.gpu_usage_card):
        card.add_css_class("metric-dense")
        card.value_label.set_max_width_chars(18)
    dashboard.ram_card = MetricCard(t("overview.card_ram", lang))
    for card in (dashboard.cpu_usage_card, dashboard.gpu_usage_card, dashboard.ram_card):
        dashboard.metrics.insert(card, -1)
    overview.append(dashboard.metrics)
    return overview
