"""Thermal Modes tab builder and ActionFlowBox focus container."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .i18n import t
from .ui_overview import MetricCard


class ActionFlowBox(Gtk.FlowBox):
    def do_focus(self, direction: Gtk.DirectionType) -> bool:
        # Gtk.FlowBox moves between child cells with arrows and consumes Tab;
        # use normal container focus so keyboard Tab reaches every card button.
        return Gtk.Widget.do_focus(self, direction)


def build_modes_page(dashboard) -> Gtk.Box:
    lang = dashboard.settings.language
    modes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    dashboard.modes_heading = dashboard._section_title(
        t("modes.heading", lang),
        t("modes.sub", lang),
    )
    modes.append(dashboard.modes_heading)

    dashboard.profile_card = MetricCard(t("modes.active_card", lang))
    dashboard.profile_card.add_css_class("metric-inline")
    dashboard.profile_card.set_orientation(Gtk.Orientation.HORIZONTAL)
    dashboard.profile_card.set_spacing(12)
    dashboard.profile_card.subtitle_label.set_visible(False)
    modes.append(dashboard.profile_card)

    dashboard.preset_box = ActionFlowBox()
    dashboard.preset_box.set_selection_mode(Gtk.SelectionMode.NONE)
    dashboard.preset_box.set_column_spacing(10)
    dashboard.preset_box.set_row_spacing(10)
    dashboard.preset_box.set_min_children_per_line(1)
    dashboard.preset_box.set_max_children_per_line(5)
    dashboard.preset_box.set_homogeneous(True)
    modes.append(dashboard.preset_box)
    return modes
