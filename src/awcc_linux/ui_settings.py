"""Settings tab builder (display, automation, alerts, tray, and control status)."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from .i18n import format_duration, t
from .power_automation import AC_PROFILE_OPTIONS, BATTERY_PROFILE_OPTIONS
from .settings import (
    ACCENT_OPTIONS,
    HISTORY_OPTIONS,
    LANGUAGE_OPTIONS,
    REFRESH_OPTIONS,
    THEME_OPTIONS,
)


def build_settings_page(dashboard) -> Gtk.Box:
    lang = dashboard.settings.language
    settings_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)

    dashboard.settings_control_heading = dashboard._section_title(
        t("settings.control_heading", lang),
        t("settings.control_sub", lang),
    )
    dashboard.control_group = Adw.PreferencesGroup()
    dashboard.control_row = Adw.ActionRow(title=t("settings.control_row_title_bios", lang))
    dashboard.control_row.set_focusable(False)
    dashboard.control_row.set_subtitle(t("settings.control_row_sub_bios", lang))
    lock = Gtk.Image.new_from_icon_name("changes-prevent-symbolic")
    dashboard.control_row.add_prefix(lock)
    dashboard.control_group.add(dashboard.control_row)
    dashboard.power_row = Adw.ActionRow(title=t("settings.power_row_title", lang))
    dashboard.power_row.set_focusable(False)
    dashboard.control_group.add(dashboard.power_row)

    dashboard.settings_preferences_heading = dashboard._section_title(
        t("settings.preferences_heading", lang),
        t("settings.preferences_sub", lang),
    )
    settings_page.append(dashboard.settings_preferences_heading)

    settings_group = Adw.PreferencesGroup()
    dashboard.settings_group = settings_group
    settings_desc = t("settings.preferences_desc", lang)
    if settings_desc:
        settings_group.set_description(settings_desc)

    dashboard.refresh_row = Adw.ComboRow(
        title=t("settings.refresh_title", lang),
        subtitle=t("settings.refresh_sub", lang),
        use_subtitle=True,
    )
    dashboard.refresh_row.set_model(
        Gtk.StringList.new([format_duration(s, lang) for s in REFRESH_OPTIONS])
    )
    dashboard.refresh_row.connect("notify::selected", dashboard._refresh_changed)
    settings_group.add(dashboard.refresh_row)

    dashboard.color_row = Adw.ComboRow(
        title=t("settings.color_title", lang),
        subtitle=t("settings.color_sub", lang),
        use_subtitle=True,
    )
    dashboard.color_row.set_model(
        Gtk.StringList.new([t(f"accent.{item[0]}", lang) for item in ACCENT_OPTIONS])
    )
    dashboard.theme_row = Adw.ComboRow(
        title=t("settings.theme_title", lang),
        subtitle=t("settings.theme_sub", lang),
        use_subtitle=True,
    )
    dashboard.theme_row.set_model(
        Gtk.StringList.new([t(f"theme.{item[0]}", lang) for item in THEME_OPTIONS])
    )
    dashboard.history_row = Adw.ComboRow(
        title=t("settings.history_title", lang),
        subtitle=t("settings.history_sub", lang),
        use_subtitle=True,
    )
    dashboard.history_row.set_model(
        Gtk.StringList.new([format_duration(s, lang) for s in HISTORY_OPTIONS])
    )
    dashboard.animation_row = Adw.SwitchRow(
        title=t("settings.animation_title", lang),
        subtitle=t("settings.animation_sub", lang),
    )
    dashboard.language_row = Adw.ComboRow(
        title=t("settings.language_title", lang),
        subtitle=t("settings.language_sub", lang),
        use_subtitle=True,
    )
    dashboard.language_row.set_model(Gtk.StringList.new([item[1] for item in LANGUAGE_OPTIONS]))

    # Automation, alerts & tray group
    dashboard.automation_heading = dashboard._section_title(
        t("settings.automation_heading", lang),
        t("settings.automation_sub", lang),
    )
    automation_group = Adw.PreferencesGroup()
    dashboard.automation_group = automation_group

    dashboard.auto_power_row = Adw.SwitchRow(
        title=t("settings.auto_power_title", lang),
        subtitle=t("settings.auto_power_sub", lang),
    )
    dashboard.ac_profile_row = Adw.ComboRow(
        title=t("settings.ac_profile_title", lang),
        subtitle=t("settings.ac_profile_sub", lang),
        use_subtitle=True,
    )
    dashboard.ac_profile_row.set_model(
        Gtk.StringList.new([dashboard._profile_label(p) for p in AC_PROFILE_OPTIONS])
    )
    dashboard.battery_profile_row = Adw.ComboRow(
        title=t("settings.battery_profile_title", lang),
        subtitle=t("settings.battery_profile_sub", lang),
        use_subtitle=True,
    )
    dashboard.battery_profile_row.set_model(
        Gtk.StringList.new([dashboard._profile_label(p) for p in BATTERY_PROFILE_OPTIONS])
    )
    dashboard.battery_stealth_row = Adw.SwitchRow(
        title=t("settings.battery_stealth_title", lang),
        subtitle=t("settings.battery_stealth_sub", lang),
    )
    dashboard.anomaly_alerts_row = Adw.SwitchRow(
        title=t("settings.anomaly_alerts_title", lang),
        subtitle=t("settings.anomaly_alerts_sub", lang),
    )
    dashboard.minimize_tray_row = Adw.SwitchRow(
        title=t("settings.minimize_tray_title", lang),
        subtitle=t("settings.minimize_tray_sub", lang),
    )

    dashboard._sync_preference_rows()

    for row in (dashboard.color_row, dashboard.theme_row, dashboard.history_row):
        row.connect("notify::selected", dashboard._display_changed)
        settings_group.add(row)
    dashboard.animation_row.connect("notify::active", dashboard._display_changed)
    settings_group.add(dashboard.animation_row)
    dashboard.language_row.connect("notify::selected", dashboard._display_changed)
    settings_group.add(dashboard.language_row)

    for switch_row in (
        dashboard.auto_power_row,
        dashboard.battery_stealth_row,
        dashboard.anomaly_alerts_row,
        dashboard.minimize_tray_row,
    ):
        switch_row.connect("notify::active", dashboard._automation_changed)
        automation_group.add(switch_row)
    for combo_row in (dashboard.ac_profile_row, dashboard.battery_profile_row):
        combo_row.connect("notify::selected", dashboard._automation_changed)
        automation_group.add(combo_row)

    settings_page.append(settings_group)
    settings_page.append(dashboard.automation_heading)
    settings_page.append(automation_group)
    settings_page.append(dashboard.settings_control_heading)
    settings_page.append(dashboard.control_group)
    return settings_page
