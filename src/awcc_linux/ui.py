from __future__ import annotations

import gi
from pathlib import Path
import time
from datetime import datetime
from dataclasses import replace

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gio", "2.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from .anomaly_monitor import AnomalyMonitor
from .backend import HardwareBackend
from .global_shortcut import GlobalShortcut
from .control_status import ControlStatus, control_status
from .models import ControlState, SystemSnapshot
from .power_automation import (
    AC_PROFILE_OPTIONS,
    BATTERY_PROFILE_OPTIONS,
    PowerSourceMonitor,
    read_ac_online,
)
from .power_profiles import PowerProfileResult, PowerProfilesClient
from .presets import PRESETS, Preset
from .privileged import ClientResult, ProfileClient
from .profile_control import SAFE_PROFILES
from .profile_policy import profile_block_reason
from .i18n import format_duration, t, t_message
from .settings import (
    ACCENT_OPTIONS,
    HISTORY_OPTIONS,
    LANGUAGE_OPTIONS,
    THEME_OPTIONS,
    AppSettings,
    REFRESH_OPTIONS,
    SettingsStore,
)
from .telemetry import SnapshotPoller
from .resource_telemetry import DashboardSnapshot, ResourceMetrics, ResourceReader
from .nvidia_telemetry import NvidiaTelemetryReader
from .max_speed_client import MaxSpeedClient
from .history_chart import ResourceMonitor
from .gauges import GaugePanel
from .led_page import LedPage
from .led_draft import LedDraftStore
from .telemetry_history import HISTORY_CLOCK
from .tray import TrayIndicator
from .ui_fans import FanRow, _HoldProgressRing, build_fans_page
from .ui_modes import ActionFlowBox, build_modes_page
from .ui_overview import MetricCard, build_overview_page
from .ui_settings import build_settings_page

PERFORMANCE_SHORTCUT_KEYS = (Gdk.KEY_F17, Gdk.KEY_Launch8)
APP_ICON_NAME = "io.github.awcclinux.ControlCenter"
EMBLEM_ICON_NAME = "alienware-emblem-symbolic"
_ICONS_DIR = Path(__file__).resolve().with_name("icons")


def register_app_icons(display: Gdk.Display | None) -> None:
    """Register bundled Alienware app/emblem icons on the active GTK icon theme."""
    if display is None or not _ICONS_DIR.is_dir():
        return
    theme = Gtk.IconTheme.get_for_display(display)
    icon_path = str(_ICONS_DIR)
    if icon_path not in (theme.get_search_path() or ()):
        theme.add_search_path(icon_path)



PROFILE_LABELS = {
    "low-power": "Tiết kiệm",
    "quiet": "Yên tĩnh",
    "balanced": "Cân bằng",
    "balanced-performance": "Cân bằng+",
    "performance": "Hiệu năng",
    "custom": "Custom (thermal)",
}

PROFILE_LABELS_EN = {
    "low-power": "Battery Saver",
    "quiet": "Quiet",
    "balanced": "Balanced",
    "balanced-performance": "Balanced+",
    "performance": "Performance",
    "custom": "Custom (thermal)",
}

SNAPSHOT_MAX_AGE_SECONDS = 10

PRESET_DESCRIPTIONS = {
    "auto": "Giữ lựa chọn hiện tại của hệ thống.",
    "balanced": "Dùng hằng ngày, cân bằng hiệu năng và tiếng quạt.",
    "quiet": "Ưu tiên máy chạy êm khi làm việc nhẹ.",
    "performance": "Ưu tiên hiệu năng cho công việc nặng.",
}

PRESET_DESCRIPTIONS_EN = {
    "auto": "Keep current system selection.",
    "balanced": "Everyday use, balanced performance and fan acoustics.",
    "quiet": "Prioritize quiet operation for light workloads.",
    "performance": "Prioritize performance for heavy workloads.",
}


def _status_css(state: ControlState) -> str:
    return "success" if state == ControlState.MANUAL else "warning"


def scroll_restore_target(
    value: float,
    upper: float,
    page_size: float,
    was_at_bottom: bool,
) -> float:
    """Return a valid vertical adjustment after refresh changed its content."""

    maximum = max(upper - page_size, 0.0)
    if was_at_bottom:
        return maximum
    return min(max(value, 0.0), maximum)



_UNSET = object()


class Dashboard(Gtk.ScrolledWindow):
    def __init__(
        self,
        backend: HardwareBackend,
        notify,
        settings_store: SettingsStore | None = None,
        resource_reader: ResourceReader | None = None,
    ) -> None:
        super().__init__()
        self.backend = backend
        self.notify = notify
        self.profile_client = ProfileClient()
        self.power_client = PowerProfilesClient()
        self.max_speed_client = MaxSpeedClient()
        self.power_monitor = PowerSourceMonitor()
        self.anomaly_monitor = AnomalyMonitor()
        self._pre_stealth_led_snapshot: dict | None = None
        self.on_desktop_alert = None
        self.on_tray_update = None
        self._hold_charge_start: float | None = None
        self._hold_charge_progress: float = 0.0
        self._hold_charge_source_id: int | None = None
        self._suppress_max_speed_click: bool = False
        self.settings_store = settings_store or SettingsStore()
        self.settings = self.settings_store.load()
        self._syncing_preferences = False
        self.style_manager = Adw.StyleManager.get_default()
        self.previous_color_scheme = self.style_manager.get_color_scheme()
        self.color_provider = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        register_app_icons(display)
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, self.color_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1
            )
        self.last_snapshot: SystemSnapshot | None = None
        self._last_rendered_profile: str | None = None
        self._f17_down = False
        self._f17_return_profile: str | None = None
        self._f17_read_after = 0.0
        self.pending_preset: str | None = None
        self.refresh_source_id: int | None = None
        self.scroll_restore_source_id: int | None = None
        if resource_reader is None:
            if getattr(backend, "nvidia_temperature_reader", None) is None:
                nvidia_sampler = NvidiaTelemetryReader()
                backend.nvidia_temperature_reader = nvidia_sampler.read_temperatures
                self.resource_reader = ResourceReader(gpu_reader=nvidia_sampler.read_gpu_metrics)
            else:
                self.resource_reader = ResourceReader()
        else:
            self.resource_reader = resource_reader
        self.resources = ResourceMetrics()
        self.poller = SnapshotPoller(self._read_snapshot, GLib.idle_add)
        self.preset_cards: dict = {}
        self.profile_cards: dict = {}
        self.fan_rows: dict = {}
        self.sensor_cards: dict[str, MetricCard] = {}
        self.closed = False
        self._snapshot_error = False
        self.snapshot_deadline = float("inf")
        self.set_vexpand(True)
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        clamp = Adw.Clamp()
        clamp.set_maximum_size(1120)
        clamp.set_tightening_threshold(760)
        self.set_child(clamp)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        content.add_css_class("dashboard-content")
        content.set_margin_top(16)
        content.set_margin_bottom(32)
        content.set_margin_start(20)
        content.set_margin_end(20)
        clamp.set_child(content)

        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.hero = hero
        hero.add_css_class("dashboard-hero")
        emblem = Gtk.Image.new_from_icon_name(EMBLEM_ICON_NAME)
        emblem.set_pixel_size(30)
        emblem.set_valign(Gtk.Align.CENTER)
        emblem.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)
        emblem.add_css_class("gaming-emblem")
        hero.append(emblem)
        hero_copy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        hero_copy.set_hexpand(True)
        eyebrow = Gtk.Label(label="ALIENWARE  /  CONTROL CENTER", xalign=0)
        eyebrow.add_css_class("section-eyebrow")
        title = Gtk.Label(label=t("tab.overview", self.settings.language), xalign=0, wrap=True)
        self.page_title = title
        title.add_css_class("title-1")
        self.system_label = Gtk.Label(xalign=0, wrap=True)
        self.system_label.add_css_class("dim-label")
        hero_copy.append(eyebrow)
        hero_copy.append(title)
        hero_copy.append(self.system_label)
        hero.append(hero_copy)
        top.append(hero)

        self.banner = Adw.Banner()
        self.banner.set_title("Đang đọc trạng thái phần cứng…" if self.settings.language == "vi" else "Reading hardware telemetry…")
        self.banner.set_revealed(True)
        top.append(self.banner)

        self.data_status_label = Gtk.Label(label="Đang lấy mẫu cảm biến…" if self.settings.language == "vi" else "Sampling sensors…", xalign=0, wrap=True)
        self.data_status_label.add_css_class("data-status")
        top.append(self.data_status_label)
        content.append(top)

        overview = build_overview_page(self)
        modes = build_modes_page(self)
        fan_section = build_fans_page(self)
        settings_page = build_settings_page(self)

        self.led_page = LedPage(LedDraftStore(self.settings_store.path.with_name("led-draft.json")))
        if hasattr(self.led_page, "set_language"):
            self.led_page.set_language(self.settings.language)
        if hasattr(self.led_page, "sync_switch"):
            self.led_page.sync_switch.set_active(self.settings.sync_profile_lighting)
            self.led_page.sync_switch.connect("notify::active", self._led_profile_sync_toggled)
        self.section_pages = {
            "overview": overview,
            "modes": modes,
            "fans": fan_section,
            "led": self.led_page,
            "settings": settings_page,
        }
        self.sections = Adw.ViewStack()
        self.sections.set_hhomogeneous(False)
        self.sections.set_vhomogeneous(False)
        self.sections.set_vexpand(False)
        section_icons = {
            "overview": "view-grid-symbolic",
            "modes": "power-profile-balanced-symbolic",
            "fans": "preferences-system-symbolic",
            "led": "display-brightness-symbolic",
            "settings": "emblem-system-symbolic",
        }
        for name, page in self.section_pages.items():
            self.sections.add_titled_with_icon(
                page, name, t(f"tab.{name}", self.settings.language), section_icons[name]
            )
        self.sections.connect("notify::visible-child-name", self._section_changed)
        content.append(self.sections)

        self.navigation = Adw.ViewSwitcher()
        self.navigation.add_css_class("gaming-navigation")
        self.navigation.set_policy(Adw.ViewSwitcherPolicy.NARROW)
        self.navigation.set_stack(self.sections)
        self.navigation.set_halign(Gtk.Align.CENTER)
        self.navigation.set_margin_top(6)
        self.navigation.set_margin_bottom(6)
        self.navigation.update_property(
            [Gtk.AccessibleProperty.LABEL], [t("nav.accessible_label", self.settings.language)]
        )

        self.theme_signal = self.style_manager.connect("notify::dark", lambda *_: self._apply_colors())
        self._apply_preferences(lang_changed=True)
        self.refresh()
        self._schedule_refresh()

    def _section_changed(self, stack: Adw.ViewStack, _parameter) -> None:
        if self.scroll_restore_source_id is not None:
            GLib.source_remove(self.scroll_restore_source_id)
            self.scroll_restore_source_id = None
        self.get_vadjustment().set_value(0)
        self.page_title.set_text(stack.get_page(stack.get_visible_child()).get_title())

    def _profile_details_toggled(self, button: Gtk.ToggleButton) -> None:
        expanded = button.get_active()
        self.profile_revealer.set_reveal_child(expanded)
        button.update_state([Gtk.AccessibleState.EXPANDED], [int(expanded)])

    @staticmethod
    def _section_title(title: str, subtitle: str) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        box.add_css_class("section-heading")
        heading = Gtk.Label(label=title, xalign=0, wrap=True)
        heading.add_css_class("title-2")
        sub = Gtk.Label(label=subtitle, xalign=0, wrap=True)
        sub.add_css_class("dim-label")
        box.append(heading)
        box.append(sub)
        return box

    @staticmethod
    def _update_heading(box: Gtk.Box, title: str, subtitle: str) -> None:
        heading = box.get_first_child()
        if isinstance(heading, Gtk.Label):
            heading.set_text(title)
            sub = heading.get_next_sibling()
            if isinstance(sub, Gtk.Label):
                sub.set_text(subtitle)

    @staticmethod
    def _clear(container: Gtk.Widget) -> None:
        child = container.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            container.remove(child)
            child = next_child

    @staticmethod
    def _control_card(
        title: str,
        description: str,
        button: Gtk.ToggleButton,
    ) -> Gtk.Box:
        # Only the action is disabled; the reason remains legible/focus-independent.
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("control-card")
        title_label = Gtk.Label(label=title, xalign=0)
        title_label.add_css_class("heading")
        card.append(title_label)
        card.title_label = title_label
        card.description_label = None
        if description:
            text = Gtk.Label(label=description, xalign=0)
            text.set_wrap(True)
            text.set_max_width_chars(22)
            text.add_css_class("dim-label")
            text.set_vexpand(True)
            text.set_valign(Gtk.Align.START)
            card.description_label = text
            card.append(text)
        badge = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        badge.append(Gtk.Image())
        badge.append(Gtk.Label(xalign=0))
        badge.add_css_class("control-badge")
        card.append(badge)
        reason = Gtk.Label(xalign=0)
        reason.set_wrap(True)
        reason.set_max_width_chars(22)
        reason.set_vexpand(True)
        reason.set_valign(Gtk.Align.START)
        card.append(reason)
        button.set_hexpand(True)
        card.append(button)
        card.status_widgets = (badge.get_first_child(), badge.get_last_child(), reason, button)
        card.status_kind = None
        return card

    @staticmethod
    def _update_control_card(card, title, status, action, description: str = "", language: str = "vi") -> None:
        icon, badge, reason, button = card.status_widgets
        if hasattr(card, "title_label") and card.title_label is not None:
            card.title_label.set_text(title)
        if hasattr(card, "description_label") and card.description_label is not None and description:
            card.description_label.set_text(description)
        if card.status_kind is not None:
            card.remove_css_class(f"control-{card.status_kind}")
        card.add_css_class(f"control-{status.kind}")
        card.status_kind = status.kind
        icon.set_from_icon_name({
            "selected": "emblem-ok-symbolic", "blocked": "changes-prevent-symbolic",
            "unavailable": "dialog-warning-symbolic", "busy": "content-loading-symbolic",
            "preview": "view-reveal-symbolic", "ready": "emblem-default-symbolic",
        }[status.kind])
        badge.set_text(status.label)
        reason.set_text(status.detail)
        if card.has_css_class("preset-card"):
            simple = status.kind in {"ready", "selected"}
            reason.set_visible(not simple and bool(status.detail))
            card.description_label.set_visible(simple)
            badge.get_parent().set_visible(status.kind != "ready")
        else:
            reason.set_visible(bool(status.detail))
        button.set_active(status.selected)
        button.set_sensitive(status.enabled)
        is_vi = language == "vi"
        busy_label = "Đang chuyển profile…" if is_vi else "Switching profile…"
        unavail_label = "Không khả dụng" if is_vi else "Unavailable"
        button.set_label(busy_label if status.kind == "busy" else status.label if status.selected else action if status.enabled else unavail_label)
        if status.selected:
            button.add_css_class("suggested-action")
        else:
            button.remove_css_class("suggested-action")
        button.update_property([Gtk.AccessibleProperty.LABEL], [f"{title}: {button.get_label()}"])
        tooltip = f"{title}: {status.label}" + (f". {status.detail}" if status.detail else "")
        button.set_tooltip_text(tooltip)

    @staticmethod
    def _sync_rows(container, cache, entries) -> None:
        keys = {key for key, *_ in entries}
        for key in tuple(cache):
            if key not in keys:
                container.remove(cache.pop(key)[0])
        for key, title, subtitle, text in entries:
            if key not in cache:
                row = FanRow()
                container.append(row)
                cache[key] = (row, row.value_label)
            cache[key][0].update(title, subtitle, text)

    def _sync_sensor_cards(self, state: SystemSnapshot) -> None:
        entries = {
            sensor.label.casefold(): (sensor.label, sensor.celsius, sensor.source)
            for sensor in state.temperatures
        }
        # Missing CPU/GPU stay visible as missing data, never a fabricated value.
        for key in ("cpu", "gpu"):
            if not any(key in label for label in entries):
                entries[key] = (key.upper(), None, "")

        def priority(key: str):
            group = 0 if "cpu" in key else 1 if "gpu" in key else 2 if key == "sodimm" else 3
            return group, key

        for key in tuple(self.sensor_cards):
            if key not in entries:
                card = self.sensor_cards.pop(key)
                self.metrics.remove(card.get_parent())
        is_vi = self.settings.language == "vi"
        for index, key in enumerate(sorted(entries, key=priority)):
            title, temperature, source = entries[key]
            title = {"sodimm": "RAM · SODIMM", "other": "Cảm biến phụ" if is_vi else "Secondary Sensor"}.get(key, title)
            if key not in self.sensor_cards:
                card = MetricCard(title)
                self.metrics.insert(card, index)
                self.sensor_cards[key] = card
            card = self.sensor_cards[key]
            card.set_title(title)
            if card.get_parent().get_index() != index:
                self.metrics.remove(card.get_parent())
                self.metrics.insert(card, index)
            if is_vi:
                description = (
                    "Bộ xử lý" if "cpu" in key else "Đồ họa" if "gpu" in key
                    else "Nhiệt độ RAM" if key == "sodimm" else "Nhiệt độ bổ sung" if key == "other"
                    else ""
                )
                missing_txt = "Không có dữ liệu hợp lệ"
            else:
                description = (
                    "Processor" if "cpu" in key else "Graphics" if "gpu" in key
                    else "RAM Temp" if key == "sodimm" else "Auxiliary Temp" if key == "other"
                    else ""
                )
                missing_txt = "No valid data"
            subtitle = " · ".join(part for part in (description, source) if part)
            card.update(
                f"{temperature:.0f} °C" if temperature is not None else "—",
                subtitle if temperature is not None else missing_txt,
            )

    def _profile_status(
        self, state: SystemSnapshot, profile: str | None, selected: bool,
        *, preset: bool = False, transport_reasons=None,
    ) -> ControlStatus:
        holding = self._max_speed_holding()
        if holding or self.max_speed_client.busy:
            is_vi = self.settings.language == "vi"
            if holding:
                detail = ("Để đổi chế độ, vào Quạt và bấm Max Speed một lần để dừng giữ."
                          if is_vi else "To change profile, open Fans and tap Max Speed once to stop the hold.")
            else:
                detail = ("Chờ yêu cầu Max Speed kết thúc trước khi đổi chế độ."
                          if is_vi else "Wait for the Max Speed request to finish before changing profile.")
            return ControlStatus("blocked", "Bị khóa" if is_vi else "Blocked", detail, False, selected)
        power_state = self.power_client.state
        daemon_manages_profile = bool(
            profile and power_state.supports_platform_profile(profile)
        )
        # Selecting the current profile only saves UI settings; it never writes.
        record_only = preset and (profile is None or profile == state.profile.current)
        blocked = None
        if profile and not record_only and self.snapshot_stale:
            blocked = "Dữ liệu phần cứng đã cũ; làm mới thành công trước khi đổi profile."
        elif profile and not record_only and state.capabilities.external_awccd_controller:
            blocked = (
                "awccd đang chạy và ép profile/fan boost từ cấu hình riêng; "
                "dừng controller này trước khi ứng dụng gửi profile."
            )
        elif profile:
            blocked = profile_block_reason(
                state.model,
                state.bios_version,
                profile,
                verified_ppd_route=daemon_manages_profile,
            )
        if profile and blocked is None:
            if profile not in SAFE_PROFILES:
                blocked = "Profile chưa được policy cho phép."
        detail = ""
        reason = None
        if not record_only:
            client = self.power_client if daemon_manages_profile else self.profile_client
            if transport_reasons is None:
                reason = client.unavailable_reason
            else:
                if client not in transport_reasons:
                    transport_reasons[client] = client.unavailable_reason
                reason = transport_reasons[client]
            detail = reason or (power_state.warning(profile) if daemon_manages_profile else "")
        return control_status(
            selected=selected,
            busy=self._profile_change_busy(),
            block_reason=None if record_only else (t_message(blocked, self.settings.language) if blocked else None),
            available=reason is None,
            detail=t_message(detail, self.settings.language) if detail else "",
            selected_label=("Đang chọn" if preset else "Đang dùng") if self.settings.language == "vi" else ("Selected" if preset else "Active"),
            lang=self.settings.language,
        )

    @property
    def snapshot_stale(self) -> bool:
        return self._snapshot_error or time.monotonic() >= self.snapshot_deadline

    def _tick(self) -> bool:
        self.refresh(render_cached=self.snapshot_stale)
        return GLib.SOURCE_CONTINUE

    def _schedule_refresh(self) -> None:
        if self.refresh_source_id is not None:
            GLib.source_remove(self.refresh_source_id)
        self.refresh_source_id = GLib.timeout_add(
            round(self.settings.refresh_seconds * 1000), self._tick
        )

    def refresh(self, *, render_cached: bool = True) -> None:
        if self.closed:
            return
        # Updating cached controls is cheap and keeps busy indicators immediate.
        if render_cached and self.last_snapshot is not None:
            self._render(self.last_snapshot)
        requested_at = time.monotonic()
        self.poller.request(lambda snapshot: self._snapshot_ready(snapshot, requested_at), self._snapshot_failed)

    def _read_snapshot(self) -> DashboardSnapshot:
        return DashboardSnapshot(
            self.backend.snapshot(),
            self.resource_reader.read(),
            monotonic_at=time.monotonic(),
            ac_online=read_ac_online(self.backend.sys_root),
        )

    def _snapshot_ready(self, snapshot: DashboardSnapshot, requested_at: float | None = None) -> None:
        if self.closed:
            return
        scroll_anchor = self._scroll_anchor()
        self.last_snapshot = snapshot.hardware
        self.resources = snapshot.resources
        self._snapshot_error = False
        hardware_age = max(0.0, (datetime.now().astimezone() - snapshot.hardware.captured_at).total_seconds())
        now = time.monotonic()
        delivery_delay = max(0.0, now - snapshot.monotonic_at) if snapshot.monotonic_at is not None else hardware_age
        self.snapshot_deadline = now + SNAPSHOT_MAX_AGE_SECONDS - hardware_age
        fresh = not self.snapshot_stale
        current = snapshot.hardware.profile.current
        if fresh and current and requested_at is not None and requested_at >= self._f17_read_after:
            self._f17_read_after = 0.0
            if current != "performance":
                self._f17_return_profile = None
        sample_at = time.clock_gettime(HISTORY_CLOCK)
        target_at = sample_at - delivery_delay if fresh else sample_at
        last_sample = self.history_chart.history.samples[-1][0] if self.history_chart.history.samples else None
        if last_sample is not None and target_at <= last_sample:
            target_at = last_sample + 0.0001
        self.history_chart.history.append(snapshot if fresh else None, target_at)
        warnings = snapshot.hardware.warnings
        is_vi = self.settings.language == "vi"
        captured = snapshot.hardware.captured_at.astimezone()
        if is_vi:
            self.data_status_label.set_text(
                f"Cập nhật {captured:%H:%M:%S}"
                + (f"  ·  {len(warnings)} cảnh báo nguồn đọc" if warnings else "  ·  Dữ liệu mới")
            )
        else:
            self.data_status_label.set_text(
                f"Updated {captured:%H:%M:%S}"
                + (f"  ·  {len(warnings)} sensor warnings" if warnings else "  ·  Fresh data")
            )
        self.data_status_label.set_tooltip_text("\n".join(warnings) if warnings else None)
        self.data_status_label.remove_css_class("warning")
        if warnings:
            self.data_status_label.add_css_class("warning")
        self._render(snapshot.hardware)
        self._process_snapshot_automation(snapshot.hardware, fresh=fresh, on_ac=snapshot.ac_online)
        if scroll_anchor is not None:
            self._restore_scroll_anchor(*scroll_anchor)

    @staticmethod
    def _format_tray_telemetry(
        state: SystemSnapshot,
        resources: ResourceMetrics,
        *,
        stale: bool = False,
        lang: str = "vi",
    ) -> tuple[str, str]:
        if stale:
            return "CPU — | GPU —", t("tray.stale_summary", lang)
        cpu_t = next((s.celsius for s in state.temperatures if "cpu" in s.label.casefold()), None)
        gpu_t = next((s.celsius for s in state.temperatures if "gpu" in s.label.casefold()), None)
        cpu_p = resources.cpu_percent
        gpu_p = resources.gpu_percent

        def _segment(name: str, pct: float | None, temp: float | None) -> str | None:
            tokens = []
            if pct is not None and 0 <= pct <= 100:
                tokens.append(f"{pct:.0f}%")
            if temp is not None and 0 <= temp <= 150:
                tokens.append(f"{temp:.0f}°C")
            return f"{name} {' '.join(tokens)}" if tokens else None

        bar_parts = [seg for seg in (_segment("CPU", cpu_p, cpu_t), _segment("GPU", gpu_p, gpu_t)) if seg]
        bar_label = " | ".join(bar_parts) if bar_parts else "CPU — | GPU —"

        fans = state.awcc_fans or state.fans
        max_rpm = max((f.rpm for f in fans if f.rpm is not None), default=None)
        summary_parts = list(bar_parts)
        if max_rpm is not None:
            summary_parts.append(f"{max_rpm} RPM")
        summary = " · ".join(summary_parts) if summary_parts else "Alienware Control Center"
        return bar_label, summary

    def _process_snapshot_automation(
        self,
        state: SystemSnapshot,
        *,
        fresh: bool,
        on_ac: bool | None | object = _UNSET,
    ) -> None:
        if self.on_tray_update is not None:
            bar_label, summary = self._format_tray_telemetry(
                state, self.resources, stale=not fresh, lang=self.settings.language
            )
            self.on_tray_update(
                label=bar_label,
                summary=summary,
                profile=state.profile.current,
                lang=self.settings.language,
            )

        if self.settings.anomaly_alerts:
            for alert in self.anomaly_monitor.check(state, stale=not fresh, lang=self.settings.language):
                self.notify(f"{alert.title} — {alert.body}")
                if self.on_desktop_alert is not None:
                    self.on_desktop_alert(alert.code, alert.title, alert.body)

        else:
            self.anomaly_monitor.reset()

        if fresh:
            ac_state = read_ac_online(self.backend.sys_root) if on_ac is _UNSET else on_ac
            if self.power_monitor.last_on_ac is None or not self._profile_change_busy():
                transition = self.power_monitor.observe(
                    ac_state,
                    enabled=self.settings.auto_power_switch,
                    ac_profile=self.settings.ac_profile,
                    battery_profile=self.settings.battery_profile,
                    battery_led_stealth=self.settings.battery_led_stealth,
                )
                if transition is not None:
                    self._apply_power_transition(state, transition)

    def _apply_power_transition(self, state: SystemSnapshot, transition) -> None:
        is_vi = self.settings.language == "vi"
        target = transition.target_profile
        if not self._profile_change_busy() and state.profile.current != target:
            status = self._profile_status(state, target, False)
            if status.enabled:
                if self._set_profile(target, self._profile_finished):
                    src = ("cắm sạc (AC)" if is_vi else "AC power") if transition.on_ac else ("dùng Pin" if is_vi else "battery")
                    self.notify(
                        f"Nguồn {src}: tự chuyển sang {self._profile_label(target)}…"
                        if is_vi else f"Switched to {src}: applying {self._profile_label(target)}…"
                    )
        if hasattr(self, "led_page"):
            if transition.led_stealth and hasattr(self.led_page, "_blackout_all"):
                if self._pre_stealth_led_snapshot is None and hasattr(self.led_page, "capture_lighting_state"):
                    self._pre_stealth_led_snapshot = self.led_page.capture_lighting_state()
                self.led_page._blackout_all()
            elif not transition.led_stealth:
                saved = self._pre_stealth_led_snapshot
                self._pre_stealth_led_snapshot = None
                if getattr(self.settings, "sync_profile_lighting", False) and hasattr(self.led_page, "apply_profile_lighting"):
                    self.led_page.apply_profile_lighting(target)
                elif saved is not None and hasattr(self.led_page, "restore_lighting_state"):
                    self.led_page.restore_lighting_state(saved)
                elif hasattr(self.led_page, "apply_profile_lighting"):
                    self.led_page.apply_profile_lighting(target)

    def _request_profile_from_tray(self, profile: str) -> None:
        self._request_profile(None, profile)

    def _snapshot_failed(self, error: str) -> None:
        self._snapshot_error = True
        if self.last_snapshot is not None:
            self.anomaly_monitor.check(self.last_snapshot, stale=True)
        self.history_chart.history.append(None, time.clock_gettime(HISTORY_CLOCK))
        is_vi = self.settings.language == "vi"
        self.data_status_label.set_text("Không cập nhật được · giá trị bên dưới có thể đã cũ" if is_vi else "Update failed · values below may be stale")
        self.data_status_label.add_css_class("warning")
        self.banner.set_title("Không đọc được dữ liệu mới; chưa xác nhận trạng thái phần cứng" if is_vi else "Cannot read fresh data; hardware state unconfirmed")
        if self.last_snapshot is not None:
            self._render(self.last_snapshot)
        if self.on_tray_update is not None:
            self.on_tray_update(label="CPU — | GPU —", summary=t("tray.failed_summary", self.settings.language))
        self.notify(f"Không đọc được telemetry: {error}")

    def close(self) -> bool:
        if self.closed:
            return False
        self.closed = True
        self.style_manager.disconnect(self.theme_signal)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.remove_provider_for_display(display, self.color_provider)
        self.style_manager.set_color_scheme(self.previous_color_scheme)
        self._cancel_hold_charge()
        if hasattr(self, "max_speed_ring"):
            self.max_speed_ring.stop_animation()
        self.max_speed_client.close()
        self.poller.close()
        if hasattr(self, "led_page") and hasattr(self.led_page, "close"):
            self.led_page.close()
        for source in (self.refresh_source_id, self.scroll_restore_source_id):
            if source is not None:
                GLib.source_remove(source)
        self.refresh_source_id = self.scroll_restore_source_id = None
        return False

    def _scroll_anchor(self) -> tuple[float, bool] | None:
        adjustment = self.get_vadjustment()
        maximum = max(adjustment.get_upper() - adjustment.get_page_size(), 0.0)
        # Before the first allocation there is no meaningful user position to
        # restore.  Restoring that value after layout would jump the initial
        # view to the bottom.
        if maximum <= 0:
            return None
        value = adjustment.get_value()
        return value, value >= maximum - 2.0

    def _restore_scroll_anchor(self, value: float, was_at_bottom: bool) -> None:
        if self.scroll_restore_source_id is not None:
            GLib.source_remove(self.scroll_restore_source_id)
        adjustment = self.get_vadjustment()
        geometry = adjustment.get_upper(), adjustment.get_page_size()

        def restore() -> bool:
            self.scroll_restore_source_id = None
            adjustment = self.get_vadjustment()
            # Never rewind an ongoing scroll, or touch GTK's kinetic scroll for unchanged rows.
            if adjustment.get_value() != value or geometry == (adjustment.get_upper(), adjustment.get_page_size()):
                return GLib.SOURCE_REMOVE
            adjustment.set_value(
                scroll_restore_target(
                    value,
                    adjustment.get_upper(),
                    adjustment.get_page_size(),
                    was_at_bottom,
                )
            )
            return GLib.SOURCE_REMOVE

        # Preserve the anchor when discovery changes the set of visible rows.
        self.scroll_restore_source_id = GLib.idle_add(restore)

    def _render(self, state: SystemSnapshot) -> None:
        self.history_chart.refresh(self.snapshot_stale)
        self.fan_history_chart.refresh(self.snapshot_stale)
        self.monitor_gauges.refresh(state, self.snapshot_stale, self.resources)
        self.fan_gauges.refresh(state, self.snapshot_stale)
        is_vi = self.settings.language == "vi"
        self.system_label.set_text(state.model or ("Không rõ model" if is_vi else "Unknown model"))
        self.system_label.set_tooltip_text(f"BIOS {state.bios_version or '—'} · Kernel {state.kernel}")
        cap = state.capabilities
        power_state = self.power_client.refresh()
        self.banner.set_revealed(bool(
            self.snapshot_stale or cap.external_awccd_controller
            or cap.control_state != ControlState.BIOS_AUTO
        ))
        if self.snapshot_stale:
            self.data_status_label.set_text("Không cập nhật được · giá trị bên dưới có thể đã cũ" if is_vi else "Update failed · values below may be stale")
            self.data_status_label.add_css_class("warning")
            self.banner.set_title("Không đọc được dữ liệu mới; chưa xác nhận trạng thái phần cứng" if is_vi else "Cannot read fresh data; hardware state unconfirmed")
        elif cap.external_awccd_controller:
            self.banner.set_title("Xung đột controller: awccd đang ghi profile và fan boost" if is_vi else "Controller conflict: awccd is writing profile and fan boost")
        elif cap.stable_manual_fan_control:
            self.banner.set_title("Manual fan control đã được xác minh" if is_vi else "Manual fan control verified")
        else:
            self.banner.set_title("Chế độ an toàn: BIOS / EC vẫn kiểm soát quạt" if is_vi else "Safe mode: BIOS / EC controls fans")

        self._sync_sensor_cards(state)
        resources = self.resources
        cpu_clock = f"{resources.cpu_mhz / 1000:.2f} GHz" if resources.cpu_mhz is not None else "—"
        cpu_usage = f"{resources.cpu_percent:.0f} %" if resources.cpu_percent is not None else "—"
        if is_vi:
            cpu_sub = (
                "Xung trung bình các luồng · tải toàn CPU" if resources.cpu_percent is not None
                else "Đang lấy mẫu tải CPU…" if resources.cpu_mhz is not None else "Không có dữ liệu hợp lệ"
            )
            gpu_sub = (
                "NVIDIA GPU 0 · xung đồ họa / mức sử dụng" if resources.gpu_mhz is not None or resources.gpu_percent is not None
                else "Không có dữ liệu NVIDIA hợp lệ"
            )
            ram_percent = (
                f"{100 * resources.ram_used_bytes / resources.ram_total_bytes:.0f} % đang dùng · không tính cache khả dụng"
                if resources.ram_used_bytes is not None and resources.ram_total_bytes
                else "Không có dữ liệu bộ nhớ hợp lệ"
            )
        else:
            cpu_sub = (
                "Average thread clock · all-core CPU load" if resources.cpu_percent is not None
                else "Sampling CPU load…" if resources.cpu_mhz is not None else "No valid data"
            )
            gpu_sub = (
                "NVIDIA GPU 0 · graphics clock / usage" if resources.gpu_mhz is not None or resources.gpu_percent is not None
                else "No valid NVIDIA data"
            )
            ram_percent = (
                f"{100 * resources.ram_used_bytes / resources.ram_total_bytes:.0f} % in use · excluding available cache"
                if resources.ram_used_bytes is not None and resources.ram_total_bytes
                else "No valid memory data"
            )
        self.cpu_usage_card.update(f"{cpu_clock} / {cpu_usage}", cpu_sub)
        gpu_clock = f"{resources.gpu_mhz:.0f} MHz" if resources.gpu_mhz is not None else "—"
        gpu_usage = f"{resources.gpu_percent:.0f} %" if resources.gpu_percent is not None else "—"
        self.gpu_usage_card.update(f"{gpu_clock} / {gpu_usage}", gpu_sub)
        gib = 1024 ** 3
        ram_used = f"{resources.ram_used_bytes / gib:.1f}" if resources.ram_used_bytes is not None else "—"
        ram_total = f"{resources.ram_total_bytes / gib:.1f} GiB" if resources.ram_total_bytes is not None else "—"
        self.ram_card.update(f"{ram_used} / {ram_total}", ram_percent)
        display_fans = state.awcc_fans or state.fans
        running = sum(1 for fan in display_fans if (fan.rpm or 0) > 0)
        source = "AWCC WMI" if state.awcc_fans else "dell_smm"
        self.fans_card.update(
            f"{running} / {len(display_fans)}",
            f"Kênh có RPM > 0 · {source}" if self.settings.language == "vi" else f"Channels with RPM > 0 · {source}"
        )
        current = state.profile.current or "—"
        self.profile_card.update(self._profile_label(current), state.profile.provider or "")
        if current != "—" and current != self._last_rendered_profile:
            self._last_rendered_profile = current
            if getattr(self.settings, "sync_profile_lighting", False):
                self.led_page.apply_profile_lighting(current)

        if power_state.available:
            active = power_state.active or "unknown"
            self.power_row.set_title(
                f"Chế độ nguồn: {active}" if self.settings.language == "vi" else f"Power Profile: {active}"
            )
            if power_state.performance_degraded:
                self.power_row.set_subtitle(
                    f"Hiệu năng bị giới hạn: {power_state.performance_degraded}"
                    if self.settings.language == "vi"
                    else f"Performance degraded: {power_state.performance_degraded}"
                )
            else:
                self.power_row.set_subtitle("")
        else:
            self.power_row.set_title(
                "power-profiles-daemon không khả dụng" if self.settings.language == "vi" else "power-profiles-daemon unavailable"
            )
            self.power_row.set_subtitle("")

        transport_reasons = {}
        for preset in PRESETS:
            title = self._preset_label(preset)
            preset_active = (
                self.settings.preferred_preset == "auto"
                if preset.profile is None
                else preset.profile == state.profile.current
                and self.settings.preferred_preset != "auto"
            )
            status = self._profile_status(state, preset.profile, preset_active, preset=True, transport_reasons=transport_reasons)
            action_text = "Chọn chế độ" if self.settings.language == "vi" else "Select Mode"
            desc = self._preset_description(preset.key)
            if preset.key not in self.preset_cards:
                button = Gtk.ToggleButton()
                card = self._control_card(title, desc, button)
                card.add_css_class("preset-card")
                button.connect("clicked", self._request_preset, preset)
                self.preset_box.insert(card, -1)
                card.get_parent().set_focusable(False)
                self.preset_cards[preset.key] = card
            self._update_control_card(self.preset_cards[preset.key], title, status, action_text, desc, language=self.settings.language)

        for profile in tuple(self.profile_cards):
            if profile not in state.profile.choices:
                card = self.profile_cards.pop(profile)
                self.profile_box.remove(card.get_parent())
        for profile in state.profile.choices:
            status = self._profile_status(state, profile, profile == state.profile.current, transport_reasons=transport_reasons)
            profile_title = self._profile_label(profile)
            action_text = "Áp dụng profile" if self.settings.language == "vi" else "Apply Profile"
            if profile not in self.profile_cards:
                button = Gtk.ToggleButton()
                card = self._control_card(profile_title, "", button)
                button.connect("clicked", self._request_profile, profile)
                self.profile_box.insert(card, -1)
                card.get_parent().set_focusable(False)
                self.profile_cards[profile] = card
            self._update_control_card(self.profile_cards[profile], profile_title, status, action_text, language=self.settings.language)
        self.profile_empty.set_visible(not bool(state.profile.choices))

        fan_entries = []
        if state.awcc_fans:
            for fan in state.awcc_fans:
                boost = f"{fan.boost}/255" if fan.boost is not None else "—"
                rpm = fan.rpm if fan.rpm is not None else "—"
                boost_lbl = f"Boost raw {boost}" if is_vi else f"Raw boost {boost}"
                fan_entries.append((("awcc", fan.channel), f"{fan.label} · {fan.channel}", boost_lbl, f"{rpm} RPM"))
        else:
            for fan in state.fans:
                target = (
                    f" · target {fan.target_rpm} RPM"
                    if fan.target_rpm is not None
                    else ""
                )
                ch_lbl = f"{fan.label} · dell_smm kênh {fan.channel}" if is_vi else f"{fan.label} · dell_smm channel {fan.channel}"
                fan_entries.append((("dell", fan.channel), ch_lbl, f"{fan.control_label}{target}", f"{fan.rpm if fan.rpm is not None else '—'} RPM"))
        self._sync_rows(self.fan_list, self.fan_rows, fan_entries)
        for fan in state.awcc_fans:
            if is_vi:
                tt = f"AWCC kênh {fan.channel} · cảm biến {fan.temperature_channel or '—'} · fan_max tham chiếu {fan.max_rpm or '—'} RPM"
            else:
                tt = f"AWCC channel {fan.channel} · sensor {fan.temperature_channel or '—'} · reference fan_max {fan.max_rpm or '—'} RPM"
            self.fan_rows[("awcc", fan.channel)][0].set_tooltip_text(tt)
        self._render_max_speed(state)

        self.control_row.remove_css_class("success")
        self.control_row.remove_css_class("warning")
        self.control_row.add_css_class(_status_css(cap.control_state))
        labels = {
            ControlState.BIOS_AUTO: "BIOS / EC đang kiểm soát" if is_vi else "BIOS / EC in control",
            ControlState.MANUAL: "Driver báo manual — chưa xác minh độ ổn định" if is_vi else "Driver reports manual — stability unverified",
            ControlState.MIXED: "Trạng thái điều khiển hỗn hợp" if is_vi else "Mixed control state",
            ControlState.UNKNOWN: "Không xác định được quyền điều khiển" if is_vi else "Unknown control state",
            ControlState.UNAVAILABLE: "Không có backend quạt" if is_vi else "No fan backend",
        }
        self.control_row.set_title(
            ("Controller bên ngoài đang hoạt động" if is_vi else "External controller active")
            if cap.external_awccd_controller
            else labels[cap.control_state]
        )
        self.control_row.set_subtitle(" ".join(t_message(r, self.settings.language) for r in cap.reasons))

    def _max_speed_holding(self) -> bool:
        return getattr(self.max_speed_client, "holding", False) is True

    def _max_speed_permanent(self) -> bool:
        return self._max_speed_holding() and getattr(self.max_speed_client, "permanent", False) is True

    def _max_speed_block_reason(self, state):
        is_vi = self.settings.language == "vi"
        if self._max_speed_holding():
            return None
        if self._profile_change_busy():
            return "Chờ thao tác profile/quạt hiện tại kết thúc trước." if is_vi else "Wait for current profile/fan operation to finish."
        if state is None or self.snapshot_stale:
            return "Chờ dữ liệu hệ thống mới trước khi yêu cầu Max Speed." if is_vi else "Awaiting fresh system telemetry before requesting Max Speed."
        if state.capabilities.external_awccd_controller:
            return "Controller bên ngoài đang hoạt động." if is_vi else "External controller active."
        if (sorted(f.channel for f in state.fans) != [1, 2, 3, 4]
                or any(f.pwm_enable != 2 for f in state.fans)):
            return "Cần đủ 4 kênh dell_smm đang BIOS-auto." if is_vi else "Requires all 4 dell_smm channels in BIOS-auto."
        reason = self.max_speed_client.unavailable_reason
        return t_message(reason, self.settings.language) if reason else None

    def _render_max_speed(self, state):
        reason = self._max_speed_block_reason(state)
        charging = self._hold_charge_source_id is not None
        if not charging:
            self.max_speed_button.set_sensitive(reason is None)
        is_vi = self.settings.language == "vi"
        if self._max_speed_permanent():
            detail = "Đang khóa vĩnh viễn Max Speed (bấm 1 lần để tắt)." if is_vi else "Max Speed locked permanently (tap once to unlock)."
        elif self._max_speed_holding():
            detail = "Đang khóa giữ Max Speed 5 phút (bấm 1 lần để tắt, giữ thêm 5 giây để khóa vĩnh viễn)." if is_vi else "Max Speed locked for 5 minutes (tap once to unlock, hold 5s more for permanent lock)."
        else:
            detail = reason or t("fans.max_speed_tooltip", self.settings.language)
        if self._hold_charge_source_id is None and self.max_speed_button.get_tooltip_text() != detail:
            self.max_speed_button.set_tooltip_text(detail)
        self.max_speed_button.update_property([Gtk.AccessibleProperty.DESCRIPTION], [detail])
        self._sync_max_speed_motion()

    def _sync_max_speed_motion(self):
        settings = Gtk.Settings.get_default()
        system_animations = (
            bool(settings.get_property("gtk-enable-animations"))
            if settings is not None
            else True
        )
        holding = self._max_speed_holding()
        charging = self._hold_charge_source_id is not None
        animate = (
            self.settings.animate_fans
            and system_animations
            and self.max_speed_button.get_sensitive()
            and not self.max_speed_client.busy
        )
        if animate:
            self.max_speed_button.add_css_class("nitro-motion")
        else:
            self.max_speed_button.remove_css_class("nitro-motion")
        if holding and animate:
            self.max_speed_button.add_css_class("nitro-locked")
        else:
            self.max_speed_button.remove_css_class("nitro-locked")
        if charging:
            self.max_speed_button.add_css_class("nitro-charging")
        else:
            self.max_speed_button.remove_css_class("nitro-charging")
        is_vi = self.settings.language == "vi"
        permanent = self._max_speed_permanent()
        if hasattr(self, "max_speed_subtitle"):
            if permanent:
                self.max_speed_subtitle.set_text("VĨNH VIỄN · TẮT" if is_vi else "LOCKED ∞ · STOP")
            elif holding:
                self.max_speed_subtitle.set_text("ĐANG GIỮ 5P · TẮT" if is_vi else "5M LOCK · STOP")
            elif not charging:
                self.max_speed_subtitle.set_text("MAX SPEED")
        if hasattr(self, "max_speed_ring"):
            self._update_max_speed_ring()

    def _update_max_speed_ring(self) -> None:
        settings = Gtk.Settings.get_default()
        system_animations = bool(settings.get_property("gtk-enable-animations")) if settings is not None else True
        animate = self.settings.animate_fans and system_animations
        found, accent = self.max_speed_button.get_style_context().lookup_color("accent_color")
        rgb = (accent.red, accent.green, accent.blue) if found and accent is not None else (1.0, 1.0, 1.0)
        self.max_speed_ring.set_state(
            self._hold_charge_progress,
            self._max_speed_holding() and self._hold_charge_progress <= 0.0,
            rgb,
            animate=animate,
        )

    def _on_max_speed_press(self, _gesture, _n_press, _x, _y) -> None:
        self._suppress_max_speed_click = False
        self._begin_hold_charge()

    def _on_max_speed_gesture_cancel(self, *_args) -> None:
        self._suppress_max_speed_click = False
        self._cancel_hold_charge()

    def _on_max_speed_key_pressed(self, _ctrl, keyval, _keycode, _state) -> bool:
        if keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self._hold_charge_source_id is None:
            self._suppress_max_speed_click = False
            self._begin_hold_charge()
        return False

    def _on_max_speed_key_released(self, _ctrl, keyval, _keycode, _state) -> None:
        if keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._cancel_hold_charge()

    def _begin_hold_charge(self) -> None:
        if self._max_speed_permanent() or not self.max_speed_button.get_sensitive():
            return
        if not self._max_speed_holding() and self._max_speed_block_reason(self.last_snapshot) is not None:
            return
        self._cancel_hold_charge()
        self._hold_charge_start = time.monotonic()
        self._hold_charge_progress = 0.01
        self._hold_charge_source_id = GLib.timeout_add(16, self._hold_charge_tick)
        self._sync_max_speed_motion()

    def _clear_suppressed_max_speed_click(self) -> bool:
        self._suppress_max_speed_click = False
        return GLib.SOURCE_REMOVE

    def _cancel_hold_charge(self) -> None:
        source = self._hold_charge_source_id
        self._hold_charge_source_id = None
        if source is not None:
            GLib.source_remove(source)
        self._hold_charge_start = None
        self._hold_charge_progress = 0.0
        if self._suppress_max_speed_click:
            GLib.idle_add(self._clear_suppressed_max_speed_click)
        self._sync_max_speed_motion()

    def _hold_charge_tick(self) -> bool:
        if self._hold_charge_start is None or self.closed:
            self._hold_charge_source_id = None
            return GLib.SOURCE_REMOVE
        elapsed = time.monotonic() - self._hold_charge_start
        hold_seconds = 5.0
        if elapsed >= hold_seconds:
            self._hold_charge_source_id = None
            self._hold_charge_start = None
            self._hold_charge_progress = 0.0
            self._suppress_max_speed_click = True
            if self._max_speed_holding():
                self._lock_permanent_max_speed_hold()
            else:
                self._start_max_speed_hold()
            return GLib.SOURCE_REMOVE
        self._hold_charge_progress = min(1.0, elapsed / hold_seconds)
        if hasattr(self, "max_speed_ring"):
            self._update_max_speed_ring()
        return GLib.SOURCE_CONTINUE

    def _start_max_speed_hold(self) -> None:
        reason = self._max_speed_block_reason(self.last_snapshot)
        if reason:
            self._sync_max_speed_motion()
            self.notify(reason)
            return
        if hasattr(self.max_speed_client, "start_hold") and self.max_speed_client.start_hold(self._max_speed_finished):
            self.notify("Đang mở khóa giữ Max Speed 5 phút (vòng lặp 3s)…" if self.settings.language == "vi" else "Locking Max Speed 5-min hold loop (3s)…")
            self._fan_changed()
        else:
            self._sync_max_speed_motion()

    def _lock_permanent_max_speed_hold(self) -> None:
        if hasattr(self.max_speed_client, "lock_permanent") and self.max_speed_client.lock_permanent():
            self.notify("Đang chuyển sang khóa vĩnh viễn Max Speed…" if self.settings.language == "vi" else "Switching to permanent Max Speed lock…")
            self._fan_changed()
        else:
            self._sync_max_speed_motion()

    def _request_max_speed(self, _button):
        if self._suppress_max_speed_click:
            self._suppress_max_speed_click = False
            return
        if self._max_speed_holding():
            if self.max_speed_client.stop_hold():
                self.notify("Đang dừng giữ Max Speed…" if self.settings.language == "vi" else "Stopping Max Speed hold…")
                self._fan_changed()
            return
        reason = self._max_speed_block_reason(self.last_snapshot)
        if reason:
            self.notify(reason)
            return
        if self.max_speed_client.request(self._max_speed_finished):
            self.notify("Đang yêu cầu mức quạt cao nhất một lần…" if self.settings.language == "vi" else "Requesting maximum fan speed once…")
            self._fan_changed()  # Cached render only, no extra sensor read.

    def _max_speed_finished(self, result):
        if not self.closed:
            self.notify(result.message)
            self._fan_changed()  # Acknowledgement only, no RPM verification.

    def _fan_changed(self):
        if not self.closed and self.last_snapshot is not None:
            # Keep controls immediately responsive; never perform a hardware read here.
            self._render(self.last_snapshot)

    def _request_profile(self, _button: Gtk.Button, profile: str) -> None:
        state = self.last_snapshot
        if state is None:
            self.notify("Chưa có snapshot hệ thống.")
            return
        status = self._profile_status(state, profile, profile == state.profile.current)
        if status.selected or not status.enabled:
            self.notify(status.detail)
            self.refresh()
            return
        started = self._set_profile(profile, self._profile_finished)
        if started:
            self.notify(f"Đang yêu cầu profile {self._profile_label(profile)}…")
            self.refresh()

    def _profile_finished(self, result: ClientResult | PowerProfileResult) -> None:
        if self.closed:
            return
        if result.ok:
            self._f17_return_profile = None
        self.notify(result.message)
        self.refresh()

    def _profile_change_busy(self) -> bool:
        return (self.profile_client.busy or self.power_client.busy
                or self.max_speed_client.busy
                or self._max_speed_holding())

    def _set_profile(self, profile: str, callback) -> bool:
        if self.max_speed_client.busy or self._max_speed_holding():
            self.notify("Chờ yêu cầu quạt kết thúc hoặc dừng giữ Max Speed trước khi đổi profile.")
            return False
        if self.power_client.state.supports_platform_profile(profile):
            return self.power_client.set_platform_profile(profile, callback)
        return self.profile_client.set_profile(profile, callback)

    def _request_preset(self, _button: Gtk.Button, preset: Preset) -> None:
        state = self.last_snapshot
        title = self._preset_label(preset)
        if state is None:
            self.notify("Chưa có snapshot hệ thống để áp dụng preset.")
            return

        status = self._profile_status(state, preset.profile, False, preset=True)
        if not status.enabled:
            self.notify(status.detail)
            self.refresh()
            return

        if preset.key == self.settings.preferred_preset and (
            preset.profile is None or preset.profile == state.profile.current
        ):
            self.notify("Chế độ này đang được chọn; giữ nguyên trạng thái hệ thống.")
            self.refresh()
            return

        if preset.profile is None or preset.profile == state.profile.current:
            self._save_settings(
                replace(self.settings, preferred_preset=preset.key),
                f"Đã chọn {title}; giữ nguyên chế độ đang dùng.",
            )
            self.refresh()
            return

        self.pending_preset = preset.key
        started = self._set_profile(
            preset.profile,
            lambda result: self._preset_finished(preset, result),
        )
        if started:
            self.notify(f"Đang áp dụng chế độ {title}…")
            self.refresh()
        else:
            self.pending_preset = None

    def _on_key_pressed(self, _controller, keyval, _keycode, _state) -> bool:
        if keyval not in PERFORMANCE_SHORTCUT_KEYS:
            return False
        if self._f17_down:
            return True
        self._f17_down = True
        self.toggle_performance()
        return True

    def toggle_performance(self):
        state = self.last_snapshot
        current = state.profile.current if state else None
        is_vi = self.settings.language == "vi"
        if (self.snapshot_stale or self._f17_read_after or current not in SAFE_PROFILES
                or current not in state.profile.choices):
            self.notify("Chưa xác nhận được chế độ hiện tại." if is_vi else "Current profile is unconfirmed.")
            self.refresh()
            return
        target = self._f17_return_profile if current == "performance" else "performance"
        if target is None:
            self.notify("Đang ở Hiệu năng." if is_vi else "Performance is already active.")
            return
        status = self._profile_status(state, target, False)
        if not status.enabled:
            self.notify(status.detail)
        elif target not in state.profile.choices:
            self.notify("Chế độ đích không khả dụng." if is_vi else "Target profile unavailable.")
        else:
            def finished(result):
                if self.closed:
                    return
                # Ignore snapshots requested before the helper's final read-back.
                self._f17_read_after = time.monotonic()
                message = result.message
                if result.ok and result.final_profile == target:
                    self._f17_return_profile = current if target == "performance" else None
                    if self._f17_return_profile:
                        label = self._profile_label(current)
                        message = (f"Đã bật Hiệu năng · Nhấn Fn+F1 để về {label}." if is_vi
                                   else f"Performance enabled · Press Fn+F1 to return to {label}.")
                self.notify(message)
                self.refresh()
            self._set_profile(target, finished)

    def _on_key_released(self, _controller, keyval, _keycode, _state):
        if keyval in PERFORMANCE_SHORTCUT_KEYS:
            self._f17_down = False

    def _preset_finished(
        self,
        preset: Preset,
        result: ClientResult | PowerProfileResult,
    ) -> None:
        self.pending_preset = None
        if self.closed:
            return
        if result.ok:
            self._f17_return_profile = None
            self._save_settings(
                replace(self.settings, preferred_preset=preset.key),
                result.message,
            )
        else:
            self.notify(result.message)
        self.refresh()

    def _refresh_changed(self, row: Adw.ComboRow, _parameter) -> None:
        index = row.get_selected()
        if index >= len(REFRESH_OPTIONS):
            return
        seconds = REFRESH_OPTIONS[index]
        if seconds == self.settings.refresh_seconds:
            return
        self._save_settings(
            replace(self.settings, refresh_seconds=seconds),
            f"Chu kỳ làm mới: {seconds} giây.",
        )
        row.set_selected(REFRESH_OPTIONS.index(self.settings.refresh_seconds))
        self._schedule_refresh()

    def _preset_label(self, preset: Preset) -> str:
        if self.settings.language == "en":
            return PROFILE_LABELS_EN.get(preset.profile, "System")
        return PROFILE_LABELS.get(preset.profile, "Theo hệ thống")

    def _preset_description(self, key: str) -> str:
        if self.settings.language == "en":
            return PRESET_DESCRIPTIONS_EN.get(key, "")
        return PRESET_DESCRIPTIONS.get(key, "")

    def _profile_label(self, profile: str) -> str:
        if self.settings.language == "en":
            return PROFILE_LABELS_EN.get(profile, profile)
        return PROFILE_LABELS.get(profile, profile)

    @staticmethod
    def _update_string_list(model: Gtk.StringList, new_strings: list[str]) -> None:
        model.splice(0, model.get_n_items(), new_strings)

    def _sync_combo_models(self) -> None:
        lang = self.settings.language
        refresh_strings = [
            format_duration(seconds, lang)
            for seconds in REFRESH_OPTIONS
        ]
        self._update_string_list(self.refresh_row.get_model(), refresh_strings)

        accent_strings = [
            t(f"accent.{item[0]}", lang) for item in ACCENT_OPTIONS
        ]
        self._update_string_list(self.color_row.get_model(), accent_strings)

        theme_strings = [
            t(f"theme.{item[0]}", lang) for item in THEME_OPTIONS
        ]
        self._update_string_list(self.theme_row.get_model(), theme_strings)

        history_strings = [
            format_duration(seconds, lang)
            for seconds in HISTORY_OPTIONS
        ]
        self._update_string_list(self.history_row.get_model(), history_strings)
        if hasattr(self, "ac_profile_row"):
            self._update_string_list(
                self.ac_profile_row.get_model(),
                [self._profile_label(p) for p in AC_PROFILE_OPTIONS],
            )
        if hasattr(self, "battery_profile_row"):
            self._update_string_list(
                self.battery_profile_row.get_model(),
                [self._profile_label(p) for p in BATTERY_PROFILE_OPTIONS],
            )

    def _sync_preference_rows(self) -> None:
        self._syncing_preferences = True
        try:
            self.refresh_row.set_selected(REFRESH_OPTIONS.index(self.settings.refresh_seconds))
            self.color_row.set_selected([item[0] for item in ACCENT_OPTIONS].index(self.settings.accent_color))
            self.theme_row.set_selected([item[0] for item in THEME_OPTIONS].index(self.settings.theme))
            self.history_row.set_selected(HISTORY_OPTIONS.index(self.settings.history_seconds))
            self.animation_row.set_active(self.settings.animate_fans)
            if hasattr(self, "language_row"):
                self.language_row.set_selected([item[0] for item in LANGUAGE_OPTIONS].index(self.settings.language))
            if hasattr(self, "auto_power_row"):
                self.auto_power_row.set_active(self.settings.auto_power_switch)
                self.ac_profile_row.set_selected(AC_PROFILE_OPTIONS.index(self.settings.ac_profile))
                self.battery_profile_row.set_selected(BATTERY_PROFILE_OPTIONS.index(self.settings.battery_profile))
                self.battery_stealth_row.set_active(self.settings.battery_led_stealth)
                self.anomaly_alerts_row.set_active(self.settings.anomaly_alerts)
                self.minimize_tray_row.set_active(self.settings.minimize_to_tray)
            if hasattr(self, "led_page") and hasattr(self.led_page, "sync_switch"):
                self.led_page.sync_switch.set_active(self.settings.sync_profile_lighting)
        finally:
            self._syncing_preferences = False

    def _automation_changed(self, _row, _parameter) -> None:
        if self._syncing_preferences:
            return
        ac_idx = self.ac_profile_row.get_selected()
        bat_idx = self.battery_profile_row.get_selected()
        if ac_idx >= len(AC_PROFILE_OPTIONS) or bat_idx >= len(BATTERY_PROFILE_OPTIONS):
            return
        selected = replace(
            self.settings,
            auto_power_switch=self.auto_power_row.get_active(),
            ac_profile=AC_PROFILE_OPTIONS[ac_idx],
            battery_profile=BATTERY_PROFILE_OPTIONS[bat_idx],
            battery_led_stealth=self.battery_stealth_row.get_active(),
            anomaly_alerts=self.anomaly_alerts_row.get_active(),
            minimize_to_tray=self.minimize_tray_row.get_active(),
        )
        if selected == self.settings:
            return
        msg = "Đã lưu cài đặt tự động hóa & cảnh báo." if selected.language == "vi" else "Automation & alert settings saved."
        self._save_settings(selected, msg)
        self._sync_preference_rows()

    def _led_profile_sync_toggled(self, switch, _parameter) -> None:
        if self._syncing_preferences:
            return
        active = switch.get_active()
        if active == self.settings.sync_profile_lighting:
            return
        self._save_settings(
            replace(self.settings, sync_profile_lighting=active),
            "Đã bật đồng bộ đèn theo Profile." if active else "Đã tắt đồng bộ đèn theo Profile.",
        )
        if active and self.last_snapshot and self.last_snapshot.profile.current:
            self.led_page.apply_profile_lighting(self.last_snapshot.profile.current)

    def _display_changed(self, _row, _parameter) -> None:
        if self._syncing_preferences:
            return
        lang_idx = self.language_row.get_selected() if hasattr(self, "language_row") else 0
        color_idx = self.color_row.get_selected()
        theme_idx = self.theme_row.get_selected()
        history_idx = self.history_row.get_selected()
        if (
            lang_idx >= len(LANGUAGE_OPTIONS)
            or color_idx >= len(ACCENT_OPTIONS)
            or theme_idx >= len(THEME_OPTIONS)
            or history_idx >= len(HISTORY_OPTIONS)
        ):
            return
        selected = replace(
            self.settings,
            language=LANGUAGE_OPTIONS[lang_idx][0],
            accent_color=ACCENT_OPTIONS[color_idx][0],
            theme=THEME_OPTIONS[theme_idx][0],
            history_seconds=HISTORY_OPTIONS[history_idx],
            animate_fans=self.animation_row.get_active(),
        )
        if selected == self.settings:
            return
        lang_changed = selected.language != self.settings.language
        if self._save_settings(selected, "Đã lưu tùy chỉnh giao diện." if selected.language == "vi" else "Preferences saved."):
            self._apply_preferences(lang_changed=lang_changed)
        self._sync_preference_rows()

    def _apply_preferences(self, lang_changed: bool = False) -> None:
        self.style_manager.set_color_scheme({
            "system": Adw.ColorScheme.DEFAULT, "light": Adw.ColorScheme.FORCE_LIGHT,
            "dark": Adw.ColorScheme.FORCE_DARK,
        }[self.settings.theme])
        self.history_chart.history.seconds = self.settings.history_seconds
        self.history_chart.history.prune(time.clock_gettime(HISTORY_CLOCK))
        self._apply_colors()
        if lang_changed:
            self._apply_language()

    def _apply_language(self) -> None:
        lang = self.settings.language
        self._syncing_preferences = True
        try:
            self._sync_combo_models()
            self.refresh_row.set_selected(REFRESH_OPTIONS.index(self.settings.refresh_seconds))
            self.color_row.set_selected([item[0] for item in ACCENT_OPTIONS].index(self.settings.accent_color))
            self.theme_row.set_selected([item[0] for item in THEME_OPTIONS].index(self.settings.theme))
            self.history_row.set_selected(HISTORY_OPTIONS.index(self.settings.history_seconds))
            if hasattr(self, "language_row"):
                self.language_row.set_selected([item[0] for item in LANGUAGE_OPTIONS].index(lang))
        finally:
            self._syncing_preferences = False

        if hasattr(self, "section_pages") and hasattr(self, "sections"):
            for name, page in self.section_pages.items():
                view_page = self.sections.get_page(page)
                if view_page:
                    view_page.set_title(t(f"tab.{name}", lang))
        if hasattr(self, "navigation"):
            self.navigation.update_property([Gtk.AccessibleProperty.LABEL], [t("nav.accessible_label", lang)])
        if hasattr(self, "sections") and hasattr(self, "page_title"):
            cur = self.sections.get_visible_child()
            if cur is not None:
                cur_page = self.sections.get_page(cur)
                if cur_page:
                    self.page_title.set_text(cur_page.get_title())

        if hasattr(self, "modes_heading"):
            self._update_heading(self.modes_heading, t("modes.heading", lang), t("modes.sub", lang))
        if hasattr(self, "automation_heading"):
            self._update_heading(
                self.automation_heading,
                t("settings.automation_heading", lang),
                t("settings.automation_sub", lang),
            )
            self.auto_power_row.set_title(t("settings.auto_power_title", lang))
            self.auto_power_row.set_subtitle(t("settings.auto_power_sub", lang))
            self.ac_profile_row.set_title(t("settings.ac_profile_title", lang))
            self.ac_profile_row.set_subtitle(t("settings.ac_profile_sub", lang))
            self.battery_profile_row.set_title(t("settings.battery_profile_title", lang))
            self.battery_profile_row.set_subtitle(t("settings.battery_profile_sub", lang))
            self.battery_stealth_row.set_title(t("settings.battery_stealth_title", lang))
            self.battery_stealth_row.set_subtitle(t("settings.battery_stealth_sub", lang))
            self.anomaly_alerts_row.set_title(t("settings.anomaly_alerts_title", lang))
            self.anomaly_alerts_row.set_subtitle(t("settings.anomaly_alerts_sub", lang))
            self.minimize_tray_row.set_title(t("settings.minimize_tray_title", lang))
            self.minimize_tray_row.set_subtitle(t("settings.minimize_tray_sub", lang))
            self._sync_preference_rows()
        if hasattr(self, "overview_heading"):
            self._update_heading(self.overview_heading, t("overview.resources_heading", lang), t("overview.resources_sub", lang))
        if hasattr(self, "fans_heading"):
            self._update_heading(self.fans_heading, t("fans.heading", lang), t("fans.sub", lang))
        if hasattr(self, "settings_preferences_heading"):
            self._update_heading(self.settings_preferences_heading, t("settings.preferences_heading", lang), t("settings.preferences_sub", lang))
        if hasattr(self, "settings_control_heading"):
            self._update_heading(self.settings_control_heading, t("settings.control_heading", lang), t("settings.control_sub", lang))

        if hasattr(self, "settings_group"):
            settings_desc = t("settings.preferences_desc", lang)
            self.settings_group.set_description(settings_desc or None)
        if hasattr(self, "language_row"):
            self.language_row.set_title(t("settings.language_title", lang))
            self.language_row.set_subtitle(t("settings.language_sub", lang))
        if hasattr(self, "refresh_row"):
            self.refresh_row.set_title(t("settings.refresh_title", lang))
            self.refresh_row.set_subtitle(t("settings.refresh_sub", lang))
        if hasattr(self, "color_row"):
            self.color_row.set_title(t("settings.color_title", lang))
            self.color_row.set_subtitle(t("settings.color_sub", lang))
        if hasattr(self, "theme_row"):
            self.theme_row.set_title(t("settings.theme_title", lang))
            self.theme_row.set_subtitle(t("settings.theme_sub", lang))
        if hasattr(self, "history_row"):
            self.history_row.set_title(t("settings.history_title", lang))
            self.history_row.set_subtitle(t("settings.history_sub", lang))
        if hasattr(self, "animation_row"):
            self.animation_row.set_title(t("settings.animation_title", lang))
            self.animation_row.set_subtitle(t("settings.animation_sub", lang))
        if hasattr(self, "power_row"):
            self.power_row.set_title(t("settings.power_row_title", lang))

        if hasattr(self, "fans_card"):
            self.fans_card.set_title(t("overview.card_running_fans", lang))
        if hasattr(self, "profile_card"):
            self.profile_card.set_title(t("modes.active_card", lang))
        if hasattr(self, "cpu_usage_card"):
            self.cpu_usage_card.set_title(t("overview.card_cpu_usage", lang))
        if hasattr(self, "gpu_usage_card"):
            self.gpu_usage_card.set_title(t("overview.card_gpu_usage", lang))
        if hasattr(self, "ram_card"):
            self.ram_card.set_title(t("overview.card_ram", lang))
        if hasattr(self, "profile_empty"):
            self.profile_empty.set_text(t("modes.firmware_empty", lang))

        if hasattr(self, "max_speed_button"):
            self.max_speed_button.set_tooltip_text(t("fans.max_speed_tooltip", lang))
            self.max_speed_button.update_property([Gtk.AccessibleProperty.LABEL], [t("fans.max_speed_acc_label", lang)])

        if hasattr(self, "history_chart") and hasattr(self.history_chart, "set_language"):
            self.history_chart.set_language(lang)
        if hasattr(self, "fan_history_chart"):
            self.fan_history_chart.title = t("fans.chart_title", lang)
            self.fan_history_chart.language = lang
            self.fan_history_chart.plot.language = lang
        if hasattr(self, "monitor_gauges"):
            self.monitor_gauges.language = lang
        if hasattr(self, "fan_gauges"):
            self.fan_gauges.language = lang
        if hasattr(self, "fan_empty"):
            self.fan_empty.set_text(t("fans.empty", lang))
        if hasattr(self, "profile_toggle"):
            self.profile_toggle.set_label(t("modes.advanced_toggle", lang))

        if hasattr(self, "window_title_widget") and self.window_title_widget:
            self.window_title_widget.set_subtitle(t("window.subtitle", lang))
        if hasattr(self, "header_refresh_button") and self.header_refresh_button:
            self.header_refresh_button.set_tooltip_text(t("header.refresh_tooltip", lang))
            self.header_refresh_button.update_property([Gtk.AccessibleProperty.LABEL], [t("header.refresh_acc", lang)])

        if hasattr(self, "led_page") and hasattr(self.led_page, "set_language"):
            self.led_page.set_language(lang)

        if self.last_snapshot is not None:
            self._render(self.last_snapshot)

    def _apply_colors(self) -> None:
        self._sync_max_speed_motion()
        palette = next(item for item in ACCENT_OPTIONS if item[0] == self.settings.accent_color)
        dark = self.style_manager.get_dark()
        color = palette[3] if dark else palette[2]
        surfaces = {
            "window_bg_color": "#0b0f18" if dark else "#eef1f7",
            "view_bg_color": "#0b0f18" if dark else "#eef1f7",
            "card_bg_color": "#131b28" if dark else "#ffffff",
            "headerbar_bg_color": "#0e1420" if dark else "#f7f9fe",
            "headerbar_backdrop_color": "#0e1420" if dark else "#f7f9fe",
            "popover_bg_color": "#151d2a" if dark else "#ffffff",
            "dialog_bg_color": "#151d2a" if dark else "#ffffff",
            "window_fg_color": "#e9edf7" if dark else "#172136",
            "view_fg_color": "#e9edf7" if dark else "#172136",
            "card_fg_color": "#e9edf7" if dark else "#172136",
        }
        surface_css = " ".join(f"@define-color {name} {value};" for name, value in surfaces.items())
        self.color_provider.load_from_data((
            f"@define-color accent_bg_color {palette[2]}; @define-color accent_color {color}; "
            "@define-color accent_fg_color white; " + surface_css
        ).encode())
        rgba = Gdk.RGBA()
        rgba.parse(color)
        for panel in (self.monitor_gauges, self.fan_gauges):
            panel.color = (rgba.red, rgba.green, rgba.blue)
            panel.animations_enabled = self.settings.animate_fans
            if self.last_snapshot is not None:
                panel.refresh(self.last_snapshot, self.snapshot_stale, self.resources)
        secondary = "#3584e4" if self.settings.accent_color in ("orange", "red") else "#a347ba" if self.settings.accent_color == "green" else "#e66100"
        for chart in (*self.history_chart.charts.values(), self.fan_history_chart):
            if chart.plot.group != "temperature":
                chart.plot.colors = (color, secondary, *chart.plot.colors[2:])
            chart.refresh(self.snapshot_stale)
        self.history_chart.refresh(self.snapshot_stale)

    def _save_settings(self, settings: AppSettings, message: str) -> bool:
        try:
            self.settings_store.save(settings)
        except OSError as exc:
            self.notify(f"Không lưu được cài đặt: {exc}")
            return False
        self.settings = settings.normalized()
        self.notify(message)
        return True


CSS = b"""
window { background: @window_bg_color; color: @window_fg_color; }
.gaming-window headerbar {
  background: @headerbar_bg_color;
  border-bottom: 1px solid alpha(@accent_color, .16);
  box-shadow: none;
}
.dashboard-content { background: @window_bg_color; }
.dashboard-hero {
  padding: 14px 16px;
  border: 1px solid alpha(@accent_color, .25);
  border-left: 3px solid @accent_color;
  border-radius: 8px;
  background: linear-gradient(120deg, mix(@card_bg_color, @accent_bg_color, .13), @card_bg_color);
}
.dashboard-hero .title-1 { font-size: 28px; font-weight: 800; }
.gaming-emblem {
  padding: 12px;
  border-radius: 8px;
  color: @accent_color;
  background: alpha(@accent_bg_color, .12);
  border: 1px solid alpha(@accent_color, .28);
}
.section-eyebrow { color: @accent_color; font-size: 10px; font-weight: 800; }
.section-heading { padding-top: 5px; }
.section-heading .title-2 { font-size: 19px; font-weight: 800; }
.data-status { font-size: 12px; color: alpha(@window_fg_color, .78); }
.gaming-navigation {
  padding: 4px;
  margin: 0 8px 4px;
  border: 1px solid alpha(@accent_color, .18);
  border-radius: 8px;
  background: @card_bg_color;
}
.gaming-navigation button {
  min-width: 48px;
  padding: 7px 10px;
  border-radius: 5px;
  border: 1px solid transparent;
}
.gaming-navigation button label { font-size: 11px; font-weight: 700; }
.gaming-navigation button:checked {
  color: @accent_color;
  background: alpha(@accent_bg_color, .18);
  border-color: alpha(@accent_color, .65);
  box-shadow: inset 0 -2px @accent_color;
}
.gaming-navigation button:hover { background: alpha(@accent_bg_color, .12); }
.gauge-panel, .history-chart {
  padding: 12px;
  border: 1px solid alpha(@accent_color, .23);
  border-top: 2px solid alpha(@accent_color, .65);
  border-radius: 8px;
  background: linear-gradient(135deg, mix(@card_bg_color, @accent_bg_color, .035), @card_bg_color);
  box-shadow: 0 4px 12px alpha(black, .12);
}
.dial-gauge { padding: 4px; }
.dial-gauge .heading { font-family: monospace; font-size: 12px; }
.dial-value { font-family: monospace; font-size: 22px; font-weight: 600; }
.history-chart > .heading { font-weight: 800; }
.nitro-panel { padding: 8px 0 12px; }
button.nitro-boost {
  min-width: 140px;
  min-height: 140px;
  margin: 18px;
  padding: 0;
  border-radius: 999px;
  border: 2px solid @accent_color;
  color: @accent_fg_color;
  background: linear-gradient(155deg, shade(@accent_bg_color, .85), shade(@accent_bg_color, .45));
  box-shadow: inset 0 0 0 6px alpha(@accent_color, .13),
              inset 0 3px 10px alpha(white, .13),
              0 0 0 5px alpha(@accent_color, .12), 0 0 22px alpha(@accent_color, .3);
}
button.nitro-boost .nitro-bolt { font-size: 30px; color: mix(@accent_color, white, .7); }
button.nitro-boost .nitro-title { font-size: 20px; font-weight: 900; }
button.nitro-boost .nitro-subtitle { font-family: monospace; font-size: 10px; font-weight: 700; color: alpha(@accent_fg_color, .85); }
@keyframes nitro-pulse {
  0% { box-shadow: inset 0 0 0 6px alpha(@accent_color, .13), 0 0 0 5px alpha(@accent_color, .12), 0 0 18px alpha(@accent_color, .24); }
  50% { box-shadow: inset 0 0 0 6px alpha(@accent_color, .23), 0 0 0 7px alpha(@accent_color, .08), 0 0 30px alpha(@accent_color, .45); }
  100% { box-shadow: inset 0 0 0 6px alpha(@accent_color, .13), 0 0 0 5px alpha(@accent_color, .12), 0 0 18px alpha(@accent_color, .24); }
}
button.nitro-motion { animation: nitro-pulse 2.4s ease-in-out infinite; }
@keyframes nitro-charging-pulse {
  0% { box-shadow: inset 0 0 18px alpha(@accent_color, .35), 0 0 0 6px alpha(@accent_color, .22), 0 0 28px alpha(@accent_color, .55); }
  50% { box-shadow: inset 0 0 28px alpha(white, .32), 0 0 0 11px alpha(@accent_color, .14), 0 0 46px alpha(@accent_color, .88); }
  100% { box-shadow: inset 0 0 18px alpha(@accent_color, .35), 0 0 0 6px alpha(@accent_color, .22), 0 0 28px alpha(@accent_color, .55); }
}
button.nitro-charging {
  border-color: white;
  background: radial-gradient(circle, mix(@accent_bg_color, white, .18), shade(@accent_bg_color, .45));
  box-shadow: inset 0 0 22px alpha(@accent_color, .40), 0 0 0 7px alpha(@accent_color, .22), 0 0 34px alpha(@accent_color, .65);
}
button.nitro-charging.nitro-motion {
  animation: nitro-charging-pulse .75s ease-in-out infinite;
}
button.nitro-charging .nitro-bolt { color: white; }
button.nitro-charging .nitro-subtitle { color: white; }
@keyframes nitro-locked-pulse {
  0% { box-shadow: inset 0 0 18px alpha(@accent_color, .38), 0 0 0 6px alpha(@accent_color, .26), 0 0 26px alpha(@accent_color, .60); }
  50% { box-shadow: inset 0 0 28px alpha(white, .28), 0 0 0 12px alpha(@accent_color, .16), 0 0 48px alpha(@accent_color, .90); }
  100% { box-shadow: inset 0 0 18px alpha(@accent_color, .38), 0 0 0 6px alpha(@accent_color, .26), 0 0 26px alpha(@accent_color, .60); }
}
button.nitro-locked {
  border-color: white;
  background: radial-gradient(circle, mix(@accent_bg_color, white, .24), shade(@accent_bg_color, .52));
  animation: nitro-locked-pulse 1.1s ease-in-out infinite;
}
button.nitro-locked .nitro-bolt { color: white; }
button.nitro-boost:hover {
  border-color: mix(@accent_color, white, .4);
  background: linear-gradient(155deg, @accent_bg_color, shade(@accent_bg_color, .6));
}
button.nitro-boost:active {
  color: white;
  background: linear-gradient(155deg, shade(@accent_bg_color, 1.1), shade(@accent_bg_color, .7));
  box-shadow: inset 0 0 0 7px alpha(@accent_color, .3), 0 0 32px alpha(@accent_color, .6);
}
button.nitro-boost:focus-visible { outline: 3px solid @accent_color; outline-offset: 9px; }
button.nitro-boost:disabled {
  animation: none;
  color: alpha(@window_fg_color, .55);
  border-color: alpha(@window_fg_color, .24);
  background: @card_bg_color;
  box-shadow: inset 0 0 0 6px alpha(@window_fg_color, .04);
}
button.nitro-boost:disabled .nitro-bolt,
button.nitro-boost:disabled .nitro-subtitle { color: alpha(@window_fg_color, .45); }
.metric-card {
  min-width: 132px;
  min-height: 74px;
  padding: 12px;
  border: 1px solid alpha(@accent_color, .18);
  border-radius: 8px;
  background: @card_bg_color;
}
.metric-title { font-size: 11px; font-weight: 700; color: alpha(@window_fg_color, .78); }
.metric-value { font-family: monospace; font-size: 23px; font-weight: 700; font-feature-settings: 'tnum'; }
.metric-dense .metric-value { font-size: 18px; }
.metric-inline { min-height: 0; padding: 10px 14px; }
.metric-inline .metric-title { padding-top: 3px; }
.metric-inline .metric-value { font-size: 17px; }
.control-card {
  min-width: 132px;
  padding: 14px;
  border-radius: 8px;
  border: 1px solid alpha(@window_fg_color, .16);
  background: @card_bg_color;
}
.control-badge { font-size: 12px; font-weight: 700; }
.control-selected {
  border-color: @accent_color;
  background: mix(@card_bg_color, @accent_bg_color, .10);
  box-shadow: 0 0 10px alpha(@accent_bg_color, .12);
}
.control-selected .control-badge { color: @accent_color; }
.control-card button { border-radius: 5px; font-weight: 700; }
.preset-card button { min-height: 32px; }
.advanced-toggle { padding: 12px; border-radius: 8px; }
.control-blocked .control-badge, .control-unavailable .control-badge { color: @warning_color; }
.fan-row { background: @card_bg_color; }
.fan-rpm { font-family: monospace; font-size: 19px; font-weight: 700; font-feature-settings: 'tnum'; }
.session-panel {
  padding: 16px;
  border: 1px solid alpha(@accent_color, .25);
  border-radius: 8px;
  background: @card_bg_color;
}
.session-copy { font-size: 13px; }
.empty-state {
  padding: 18px;
  border-radius: 8px;
  background: @card_bg_color;
  color: alpha(@window_fg_color, .78);
}
.numeric { font-family: monospace; font-feature-settings: 'tnum'; font-weight: 650; }
.warning { color: @warning_color; }
.success { color: @success_color; }
"""


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, application: Adw.Application, backend: HardwareBackend) -> None:
        super().__init__(application=application)
        self.add_css_class("gaming-window")
        self.set_title("Alienware Control Center")
        self.set_icon_name(APP_ICON_NAME)
        self.set_default_size(1080, 800)
        self.set_size_request(480, 520)

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        overlay = Adw.ToastOverlay()

        def notify(message: str) -> None:
            lang = dashboard.settings.language if hasattr(dashboard, "settings") else "vi"
            overlay.add_toast(Adw.Toast.new(t_message(message, lang)))

        dashboard = Dashboard(backend, notify)
        self.dashboard = dashboard
        self._quitting = False

        def send_desktop_alert(alert_id: str, title_text: str, body_text: str) -> None:
            app = self.get_application()
            if app is None:
                return
            notification = Gio.Notification.new(title_text)
            notification.set_body(body_text)
            notification.set_priority(Gio.NotificationPriority.HIGH)
            try:
                app.send_notification(f"awcc-{alert_id}", notification)
            except GLib.Error:
                pass

        dashboard.on_desktop_alert = send_desktop_alert

        def toggle_window() -> None:
            if self.get_visible():
                self.set_visible(False)
            else:
                self.set_visible(True)
                self.present()

        def quit_app() -> None:
            self._quitting = True
            self.tray.stop()
            dashboard.close()
            app = self.get_application()
            if app is not None:
                app.quit()
            else:
                self.close()

        self.tray = TrayIndicator(
            on_toggle_window=toggle_window,
            on_select_profile=dashboard._request_profile_from_tray,
            on_boost=lambda: dashboard._request_max_speed(None),
            on_stealth_led=lambda: dashboard.led_page._blackout_all() if hasattr(dashboard, "led_page") else None,
            on_quit=quit_app,
            icon_name=APP_ICON_NAME,
            lang=dashboard.settings.language,
        )
        self.tray.start()
        dashboard.on_tray_update = self.tray.update
        if dashboard.last_snapshot is not None:
            bar_label, summary = dashboard._format_tray_telemetry(
                dashboard.last_snapshot,
                dashboard.resources,
                stale=dashboard.snapshot_stale,
                lang=dashboard.settings.language,
            )
            self.tray.update(
                label=bar_label,
                summary=summary,
                profile=dashboard.last_snapshot.profile.current,
                lang=dashboard.settings.language,
            )

        def on_close_request(*_args) -> bool:
            if not self._quitting and dashboard.settings.minimize_to_tray and self.tray.active:
                self.set_visible(False)
                return True
            self.tray.stop()
            return dashboard.close()

        self.global_shortcut = GlobalShortcut(self.get_display(), PERFORMANCE_SHORTCUT_KEYS,
                                              dashboard.toggle_performance)
        self.connect("unrealize", lambda *_: self.global_shortcut.close())
        shortcut_controller = Gtk.EventControllerKey()
        shortcut_controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        shortcut_controller.connect("key-pressed", dashboard._on_key_pressed)
        shortcut_controller.connect("key-released", dashboard._on_key_released)
        def reset_shortcut_on_blur(window, _property):
            if not window.is_active():
                dashboard._f17_down = False

        self.connect("notify::is-active", reset_shortcut_on_blur)
        self.add_controller(shortcut_controller)
        title = Adw.WindowTitle(
            title="Alienware Control Center",
            subtitle=t("window.subtitle", dashboard.settings.language),
        )
        header.set_title_widget(title)
        refresh = Gtk.Button(
            icon_name="view-refresh-symbolic",
            tooltip_text=t("header.refresh_tooltip", dashboard.settings.language),
        )
        refresh.update_property(
            [Gtk.AccessibleProperty.LABEL],
            [t("header.refresh_acc", dashboard.settings.language)],
        )
        header.pack_end(refresh)
        dashboard.window_title_widget = title
        dashboard.header_refresh_button = refresh
        self.connect("close-request", on_close_request)
        refresh.connect("clicked", lambda _button: dashboard.refresh())
        overlay.set_child(dashboard)
        toolbar.add_top_bar(header)
        toolbar.add_top_bar(dashboard.navigation)
        toolbar.set_content(overlay)
        self.set_content(toolbar)
