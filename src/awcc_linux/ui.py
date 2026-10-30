from __future__ import annotations

import gi
import time
from datetime import datetime
from dataclasses import replace

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from .backend import HardwareBackend
from .control_status import ControlStatus, control_status
from .models import ControlState, SystemSnapshot
from .power_profiles import PowerProfileResult, PowerProfilesClient
from .presets import PRESETS, Preset
from .privileged import ClientResult, ProfileClient
from .profile_control import SAFE_PROFILES
from .profile_policy import profile_block_reason
from .settings import ACCENT_OPTIONS, HISTORY_OPTIONS, THEME_OPTIONS, AppSettings, REFRESH_OPTIONS, SettingsStore
from .telemetry import SnapshotPoller
from .resource_telemetry import DashboardSnapshot, ResourceMetrics, ResourceReader
from .nvidia_telemetry import NvidiaTelemetryReader
from .fan_client import FanClient
from .max_speed_client import MaxSpeedClient
from .fan_experimental import allowed_raw, valid_experimental_raw
from .history_chart import ResourceMonitor, TimeSeriesChart
from .gauges import GaugePanel
from .led_page import LedPage
from .led_draft import LedDraftStore
from .telemetry_history import HISTORY_CLOCK


PROFILE_LABELS = {
    "low-power": "Tiết kiệm",
    "quiet": "Yên tĩnh",
    "balanced": "Cân bằng",
    "balanced-performance": "Cân bằng+",
    "performance": "Hiệu năng",
    "custom": "Custom (thermal)",
}

SNAPSHOT_MAX_AGE_SECONDS = 10

PRESET_DESCRIPTIONS = {
    "auto": "Giữ lựa chọn hiện tại của hệ thống.",
    "balanced": "Dùng hằng ngày, cân bằng hiệu năng và tiếng quạt.",
    "quiet": "Ưu tiên máy chạy êm khi làm việc nhẹ.",
    "performance": "Ưu tiên hiệu năng cho công việc nặng.",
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


class MetricCard(Gtk.Box):
    def __init__(self, title: str, value: str = "—", subtitle: str = "") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add_css_class("metric-card")
        title_label = Gtk.Label(label=title, xalign=0)
        title_label.add_css_class("metric-title")
        self.value_label = Gtk.Label(label=value, xalign=0)
        self.value_label.add_css_class("metric-value")
        self.value_label.set_wrap(True)
        self.value_label.set_max_width_chars(12)
        self.subtitle_label = Gtk.Label(label=subtitle, xalign=0)
        self.subtitle_label.add_css_class("dim-label")
        self.subtitle_label.set_wrap(True)
        self.subtitle_label.set_max_width_chars(22)
        self.append(title_label)
        self.append(self.value_label)
        self.append(self.subtitle_label)

    def update(self, value: str, subtitle: str = "") -> None:
        self.value_label.set_text(value)
        self.subtitle_label.set_text(subtitle)


class ActionFlowBox(Gtk.FlowBox):
    def do_focus(self, direction: Gtk.DirectionType) -> bool:
        if not self.get_mapped():
            return False
        # Use container navigation to skip wrappers and disabled actions.
        return Gtk.Widget.do_focus(self, direction)


class FanRow(Gtk.ListBoxRow):
    def __init__(self) -> None:
        super().__init__()
        self.add_css_class("fan-row")
        self.set_activatable(False)
        self.set_focusable(False)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        body.set_margin_top(10)
        body.set_margin_bottom(10)
        body.set_margin_start(16)
        body.set_margin_end(16)
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        heading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        heading.set_hexpand(True)
        self.title_label = Gtk.Label(xalign=0, wrap=True)
        self.title_label.add_css_class("heading")
        self.subtitle_label = Gtk.Label(xalign=0, wrap=True)
        self.subtitle_label.add_css_class("dim-label")
        heading.append(self.title_label)
        heading.append(self.subtitle_label)
        self.value_label = Gtk.Label(xalign=1)
        self.value_label.add_css_class("fan-rpm")
        header.append(heading)
        header.append(self.value_label)
        body.append(header)
        self.controls_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        body.append(self.controls_box)
        self.set_child(body)

    def update(self, title: str, subtitle: str, value: str) -> None:
        self.title_label.set_text(title)
        self.subtitle_label.set_text(subtitle)
        self.value_label.set_text(value)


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
        self.fan_client = FanClient(self._fan_changed)
        self.max_speed_client = MaxSpeedClient()
        self.fan_sliders: dict = {}
        self.fan_apply: dict = {}
        self.fan_desired: dict = {}
        self.fan_desired_labels: dict = {}
        self.fan_confirmation: Adw.AlertDialog | None = None
        self._syncing_fan_slider = False
        self.settings_store = settings_store or SettingsStore()
        self.settings = self.settings_store.load()
        self._syncing_preferences = False
        self.style_manager = Adw.StyleManager.get_default()
        self.previous_color_scheme = self.style_manager.get_color_scheme()
        self.color_provider = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, self.color_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1
            )
        self.last_snapshot: SystemSnapshot | None = None
        self._last_rendered_profile: str | None = None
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
        emblem = Gtk.Image.new_from_icon_name("applications-games-symbolic")
        emblem.set_pixel_size(30)
        emblem.set_valign(Gtk.Align.CENTER)
        emblem.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)
        emblem.add_css_class("gaming-emblem")
        hero.append(emblem)
        hero_copy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        hero_copy.set_hexpand(True)
        eyebrow = Gtk.Label(label="ALIENWARE  /  CONTROL CENTER", xalign=0)
        eyebrow.add_css_class("section-eyebrow")
        title = Gtk.Label(label="Tổng quan", xalign=0, wrap=True)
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
        self.banner.set_title("Đang đọc trạng thái phần cứng…")
        self.banner.set_revealed(True)
        top.append(self.banner)

        self.data_status_label = Gtk.Label(label="Đang lấy mẫu cảm biến…", xalign=0, wrap=True)
        self.data_status_label.add_css_class("data-status")
        top.append(self.data_status_label)
        content.append(top)

        modes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        modes.append(self._section_title(
            "Chọn chế độ",
            "Chọn theo nhu cầu · chỉ lưu chế độ sau khi xác minh thành công",
        ))
        overview = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        overview.append(self._section_title("Tài nguyên", "CPU, bộ nhớ và GPU · cập nhật trực tiếp"))
        self.monitor_gauges = GaugePanel(resource_mode=True)
        overview.append(self.monitor_gauges)
        self.history_chart = ResourceMonitor()
        overview.append(self.history_chart)

        self.metrics = Gtk.FlowBox()
        self.metrics.set_can_focus(False)
        self.metrics.set_selection_mode(Gtk.SelectionMode.NONE)
        self.metrics.set_min_children_per_line(1)
        self.metrics.set_max_children_per_line(5)
        self.metrics.set_homogeneous(True)
        self.metrics.set_column_spacing(8)
        self.metrics.set_row_spacing(8)
        self.fans_card = MetricCard("Quạt đang chạy")
        self.profile_card = MetricCard("Đang dùng")
        self.profile_card.add_css_class("metric-inline")
        self.profile_card.set_orientation(Gtk.Orientation.HORIZONTAL)
        self.profile_card.set_spacing(12)
        self.profile_card.subtitle_label.set_visible(False)
        modes.append(self.profile_card)
        self.cpu_usage_card = MetricCard("Xung CPU / % CPU")
        self.gpu_usage_card = MetricCard("Xung GPU / % GPU")
        for card in (self.cpu_usage_card, self.gpu_usage_card):
            card.add_css_class("metric-dense")
            card.value_label.set_max_width_chars(18)
        self.ram_card = MetricCard("RAM")
        for card in (self.cpu_usage_card, self.gpu_usage_card, self.ram_card):
            self.metrics.insert(card, -1)
        overview.append(self.metrics)

        fan_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        fan_section.append(
            self._section_title(
                "Tốc độ quạt",
                "Tốc độ đo thực tế · RPM được cập nhật liên tục",
            )
        )
        self.max_speed_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.max_speed_panel.add_css_class("nitro-panel")
        self.max_speed_button = Gtk.Button()
        self.max_speed_button.add_css_class("nitro-boost")
        self.max_speed_button.update_property([Gtk.AccessibleProperty.LABEL], ["Max Speed — gửi yêu cầu mức cao nhất một lần tới 4 quạt"])
        boost_face = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2,
                             halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        for text, style in (("⚡︎", "nitro-bolt"), ("BOOST", "nitro-title"), ("MAX SPEED", "nitro-subtitle")):
            label = Gtk.Label(label=text)
            label.add_css_class(style)
            boost_face.append(label)
        self.max_speed_button.set_child(boost_face)
        self.max_speed_frame = Gtk.AspectFrame(ratio=1.0, obey_child=False, halign=Gtk.Align.CENTER)
        self.max_speed_frame.set_child(self.max_speed_button)
        self.max_speed_panel.append(self.max_speed_frame)
        self.max_speed_button.set_tooltip_text("Yêu cầu mức SMM cao nhất một lần cho 4 quạt; không vào Custom, không giữ tốc độ.")
        self.max_speed_button.connect("clicked", self._request_max_speed)
        self.fan_gauges = GaugePanel()
        fan_section.append(self.fan_gauges)
        fan_section.append(self.max_speed_panel)
        self.fan_history_chart = TimeSeriesChart(
            self.history_chart.history, "fans", "Lịch sử tốc độ quạt", "RPM", ()
        )
        fan_section.append(self.fan_history_chart)
        self.fan_list = Gtk.ListBox()
        self.fan_list.add_css_class("boxed-list")
        self.fan_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.fan_empty = Gtk.Label(label="Chưa tìm thấy kênh quạt để hiển thị.")
        self.fan_empty.add_css_class("empty-state")
        self.fan_list.set_placeholder(self.fan_empty)
        fan_section.append(self.fan_list)
        fan_section.append(self.fans_card)
        self.fan_summary = Gtk.Label(xalign=0, wrap=True)
        self.fan_summary.add_css_class("dim-label")
        fan_section.append(self.fan_summary)
        self.fan_controls_toggle = Gtk.CheckButton(label="Hiện điều khiển quạt nâng cao")
        self.fan_controls_toggle.connect("toggled", lambda *_: self._fan_changed())
        fan_section.append(self.fan_controls_toggle)

        fan_controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        fan_controls.add_css_class("session-panel")
        self.session_panel = fan_controls
        session_title = Gtk.Label(label="Phiên Custom", xalign=0)
        session_title.add_css_class("heading")
        fan_controls.append(session_title)
        self.fan_experimental_toggle = Gtk.CheckButton()
        self.fan_experimental_toggle.set_child(Gtk.Label(
            label="Thử nghiệm giới hạn · không phải production", xalign=0, wrap=True))
        self.fan_experimental_toggle.update_property([Gtk.AccessibleProperty.LABEL],
                                                    ["Thử nghiệm quạt giới hạn, không phải production"])
        self.fan_experimental_toggle.connect("toggled", self._fan_experimental_changed)
        fan_controls.append(self.fan_experimental_toggle)
        self.fan_session_label = Gtk.Label(xalign=0, wrap=True)
        self.fan_session_label.add_css_class("session-copy")
        fan_controls.append(self.fan_session_label)
        fan_buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        fan_buttons.add_css_class("fan-actions")
        self.fan_start = Gtk.Button(label="Bắt đầu phiên · tối đa 60 giây")
        self.fan_start.connect("clicked", self._start_fans)
        self.fan_stop = Gtk.Button(label="Dừng và khôi phục")
        self.fan_stop.connect("clicked", lambda *_: self.fan_client.stop())
        fan_buttons.append(self.fan_start)
        fan_buttons.append(self.fan_stop)
        fan_controls.append(fan_buttons)
        fan_section.append(fan_controls)

        self.preset_box = ActionFlowBox()
        self.preset_box.set_selection_mode(Gtk.SelectionMode.NONE)
        self.preset_box.set_column_spacing(10)
        self.preset_box.set_row_spacing(10)
        self.preset_box.set_min_children_per_line(1)
        self.preset_box.set_max_children_per_line(4)
        self.preset_box.set_homogeneous(True)
        modes.append(self.preset_box)

        profile_options = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.profile_toggle = Gtk.ToggleButton(label="Tất cả hồ sơ nhiệt · tùy chọn nâng cao")
        self.profile_toggle.get_child().set_wrap(True)
        self.profile_toggle.get_child().set_xalign(0)
        self.profile_toggle.add_css_class("advanced-toggle")
        self.profile_toggle.update_state([Gtk.AccessibleState.EXPANDED], [0])
        modes.append(self.profile_toggle)
        self.profile_revealer = Gtk.Revealer()
        self.profile_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.profile_revealer.set_child(profile_options)
        self.profile_toggle.connect("toggled", self._profile_details_toggled)
        modes.append(self.profile_revealer)
        self.profile_box = ActionFlowBox()
        self.profile_box.set_selection_mode(Gtk.SelectionMode.NONE)
        self.profile_box.set_column_spacing(10)
        self.profile_box.set_row_spacing(10)
        self.profile_box.set_min_children_per_line(1)
        self.profile_box.set_max_children_per_line(3)
        self.profile_box.set_homogeneous(True)
        profile_options.append(self.profile_box)
        self.profile_empty = Gtk.Label(label="Firmware chưa công bố thermal profile nào.", xalign=0, wrap=True)
        self.profile_empty.add_css_class("empty-state")
        profile_options.append(self.profile_empty)
        settings_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        control_heading = self._section_title("Thông tin điều khiển", "Trạng thái hiện tại và nguồn điều khiển")
        self.control_group = Adw.PreferencesGroup()
        self.control_row = Adw.ActionRow(title="BIOS / EC đang kiểm soát")
        self.control_row.set_focusable(False)
        self.control_row.set_subtitle("Ứng dụng không ghi PWM khi chưa xác minh stable takeover.")
        lock = Gtk.Image.new_from_icon_name("changes-prevent-symbolic")
        self.control_row.add_prefix(lock)
        self.control_group.add(self.control_row)
        self.power_row = Adw.ActionRow(title="Chế độ nguồn")
        self.power_row.set_focusable(False)
        self.control_group.add(self.power_row)

        settings_page.append(self._section_title("Tùy chỉnh", "Tự lưu và áp dụng ngay cho người dùng hiện tại"))
        settings_group = Adw.PreferencesGroup()
        self.settings_group = settings_group
        settings_group.set_description("Làm mới nhanh dùng thêm tài nguyên; tốc độ thực tế tùy cảm biến.")
        self.refresh_row = Adw.ComboRow(title="Chu kỳ làm mới")
        self.refresh_row.set_subtitle("Tốc độ thực tế phụ thuộc cảm biến; mức nhanh dùng thêm tài nguyên")
        self.refresh_row.set_use_subtitle(True)
        self.refresh_row.set_model(
            Gtk.StringList.new([f"{seconds * 1000:.0f} ms" if seconds < 1 else f"{seconds} giây" for seconds in REFRESH_OPTIONS])
        )
        self.refresh_row.set_selected(REFRESH_OPTIONS.index(self.settings.refresh_seconds))
        self.refresh_row.connect("notify::selected", self._refresh_changed)
        settings_group.add(self.refresh_row)
        self.color_row = Adw.ComboRow(title="Màu nhấn", use_subtitle=True)
        self.color_row.set_model(Gtk.StringList.new([item[1] for item in ACCENT_OPTIONS]))
        self.theme_row = Adw.ComboRow(title="Giao diện", use_subtitle=True)
        self.theme_row.set_model(Gtk.StringList.new([item[1] for item in THEME_OPTIONS]))
        self.history_row = Adw.ComboRow(title="Thời lượng biểu đồ", use_subtitle=True)
        self.history_row.set_model(
            Gtk.StringList.new([
                f"{seconds} giây" if seconds < 60 else f"{seconds // 60} phút"
                for seconds in HISTORY_OPTIONS
            ])
        )
        self.animation_row = Adw.SwitchRow(title="Hiệu ứng vòng quạt", subtitle="Vòng nét đứt xoay theo RPM")
        self._sync_preference_rows()
        for row in (self.color_row, self.theme_row, self.history_row):
            row.connect("notify::selected", self._display_changed)
            settings_group.add(row)
        self.animation_row.connect("notify::active", self._display_changed)
        settings_group.add(self.animation_row)
        settings_page.append(settings_group)
        settings_page.append(control_heading)
        settings_page.append(self.control_group)

        self.led_page = LedPage(LedDraftStore(self.settings_store.path.with_name("led-draft.json")))
        if hasattr(self.led_page, "sync_switch"):
            self.led_page.sync_switch.set_active(self.settings.sync_profile_lighting)
            self.led_page.sync_switch.connect("notify::active", self._led_profile_sync_toggled)
        self.sections = Adw.ViewStack()
        self.sections.set_hhomogeneous(False)
        self.sections.set_vhomogeneous(False)
        self.sections.set_vexpand(False)
        for name, label, icon, page in (
            ("overview", "Tổng quan", "view-grid-symbolic", overview),
            ("modes", "Chế độ", "power-profile-balanced-symbolic", modes),
            ("fans", "Quạt", "preferences-system-symbolic", fan_section),
            ("led", "LED", "display-brightness-symbolic", self.led_page),
            ("settings", "Cài đặt", "emblem-system-symbolic", settings_page),
        ):
            self.sections.add_titled_with_icon(page, name, label, icon)
        self.sections.connect("notify::visible-child-name", self._section_changed)
        content.append(self.sections)

        self.navigation = Adw.ViewSwitcher()
        self.navigation.add_css_class("gaming-navigation")
        self.navigation.set_policy(Adw.ViewSwitcherPolicy.NARROW)
        self.navigation.set_stack(self.sections)
        self.navigation.set_halign(Gtk.Align.CENTER)
        self.navigation.set_margin_top(6)
        self.navigation.set_margin_bottom(6)
        self.navigation.update_property([Gtk.AccessibleProperty.LABEL], ["Các phần của ứng dụng"])
        self.recovery_button = Gtk.Button(
            icon_name="media-playback-stop-symbolic", tooltip_text="Dừng và khôi phục phiên quạt"
        )
        self.recovery_button.add_css_class("suggested-action")
        self.recovery_button.update_property([Gtk.AccessibleProperty.LABEL], ["Dừng và khôi phục phiên quạt"])
        self.recovery_button.connect("clicked", lambda *_: self.fan_client.stop())
        self.recovery_button.set_visible(False)

        self.theme_signal = self.style_manager.connect("notify::dark", lambda *_: self._apply_colors())
        self._apply_preferences()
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
        status: ControlStatus,
        button: Gtk.ToggleButton,
        action: str,
    ) -> Gtk.Box:
        # Only the action is disabled; the reason remains legible/focus-independent.
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("control-card")
        card.add_css_class(f"control-{status.kind}")
        title_label = Gtk.Label(label=title, xalign=0)
        title_label.add_css_class("heading")
        card.append(title_label)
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
        icons = {
            "selected": "emblem-ok-symbolic",
            "blocked": "changes-prevent-symbolic",
            "unavailable": "dialog-warning-symbolic",
            "busy": "content-loading-symbolic",
            "preview": "view-reveal-symbolic",
            "ready": "emblem-default-symbolic",
        }
        badge.append(Gtk.Image.new_from_icon_name(icons[status.kind]))
        badge.append(Gtk.Label(label=status.label, xalign=0))
        badge.add_css_class("control-badge")
        card.append(badge)
        reason = Gtk.Label(label=status.detail, xalign=0)
        reason.set_wrap(True)
        reason.set_max_width_chars(22)
        reason.set_vexpand(True)
        reason.set_valign(Gtk.Align.START)
        card.append(reason)
        button.set_active(status.selected)
        button.set_sensitive(status.enabled)
        button.set_hexpand(True)
        if status.kind == "busy":
            action_label = "Đang chuyển profile…"
        elif status.selected:
            action_label = "Đang dùng" if status.label == "Đang dùng" else "Đang chọn"
        else:
            action_label = action if status.enabled else "Không khả dụng"
        button.set_label(action_label)
        if status.selected:
            button.add_css_class("suggested-action")
        button.update_property([Gtk.AccessibleProperty.LABEL], [f"{title}: {action_label}"])
        button.set_tooltip_text(f"{title}: {status.label}. {status.detail}")
        card.append(button)
        card.status_widgets = (badge.get_first_child(), badge.get_last_child(), reason, button)
        card.status_kind = status.kind
        return card

    @staticmethod
    def _update_control_card(card, title, status, action) -> None:
        icon, badge, reason, button = card.status_widgets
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
            reason.set_visible(not simple)
            card.description_label.set_visible(simple)
            badge.get_parent().set_visible(status.kind != "ready")
        button.set_active(status.selected)
        button.set_sensitive(status.enabled)
        button.set_label("Đang chuyển profile…" if status.kind == "busy" else status.label if status.selected else action if status.enabled else "Không khả dụng")
        if status.selected:
            button.add_css_class("suggested-action")
        else:
            button.remove_css_class("suggested-action")
        button.update_property([Gtk.AccessibleProperty.LABEL], [f"{title}: {button.get_label()}"])
        button.set_tooltip_text(f"{title}: {status.label}. {status.detail}")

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
        for index, key in enumerate(sorted(entries, key=priority)):
            title, temperature, source = entries[key]
            title = {"sodimm": "RAM · SODIMM", "other": "Cảm biến phụ"}.get(key, title)
            if key not in self.sensor_cards:
                card = MetricCard(title)
                self.metrics.insert(card, index)
                self.sensor_cards[key] = card
            card = self.sensor_cards[key]
            if card.get_parent().get_index() != index:
                self.metrics.remove(card.get_parent())
                self.metrics.insert(card, index)
            description = (
                "Bộ xử lý" if "cpu" in key else "Đồ họa" if "gpu" in key
                else "Nhiệt độ RAM" if key == "sodimm" else "Nhiệt độ bổ sung" if key == "other"
                else ""
            )
            subtitle = " · ".join(part for part in (description, source) if part)
            card.update(
                f"{temperature:.0f} °C" if temperature is not None else "—",
                subtitle if temperature is not None else "Không có dữ liệu hợp lệ",
            )

    def _profile_status(
        self, state: SystemSnapshot, profile: str | None, selected: bool,
        *, preset: bool = False,
    ) -> ControlStatus:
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
        transport_available = self.power_client.available if daemon_manages_profile else self.profile_client.available
        if record_only:
            detail = "Chỉ lưu lựa chọn; không gửi lệnh phần cứng."
        elif profile and not daemon_manages_profile:
            detail = (
                "Profile này không thuộc power-profiles-daemon; dùng privileged "
                "helper với read-back 2,75 giây."
            )
            if not self.profile_client.available:
                reason = self.profile_client.unavailable_reason
                detail = reason if isinstance(reason, str) else "Privileged helper chưa khả dụng hoặc cần cập nhật."
            elif profile == "custom":
                detail = "Thermal profile firmware, không phải fan curve/manual RPM. Cần AC, BIOS auto và CPU/GPU ≤ 50 °C; chọn Tiết kiệm để hạ nhiệt trước."
        else:
            detail = (self.power_client.unavailable_reason if not transport_available else power_state.warning(profile)) or (
                "Đổi qua power-profiles-daemon và xác minh cả PPD lẫn Alienware "
                "platform profile; BIOS / EC vẫn kiểm soát quạt."
            )
        return control_status(
            selected=selected,
            busy=self._profile_change_busy(),
            block_reason=None if record_only else blocked,
            available=record_only or transport_available,
            detail=detail,
            selected_label="Đang chọn" if preset else "Đang dùng",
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
        self.poller.request(self._snapshot_ready, self._snapshot_failed)

    def _read_snapshot(self) -> DashboardSnapshot:
        return DashboardSnapshot(self.backend.snapshot(), self.resource_reader.read(), monotonic_at=time.monotonic())

    def _snapshot_ready(self, snapshot: DashboardSnapshot) -> None:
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
        sample_at = time.clock_gettime(HISTORY_CLOCK)
        target_at = sample_at - delivery_delay if fresh else sample_at
        last_sample = self.history_chart.history.samples[-1][0] if self.history_chart.history.samples else None
        if last_sample is not None and target_at <= last_sample:
            target_at = last_sample + 0.0001
        self.history_chart.history.append(snapshot if fresh else None, target_at)
        warnings = snapshot.hardware.warnings
        self.data_status_label.set_text(
            f"Cập nhật {snapshot.hardware.captured_at.astimezone():%H:%M:%S}"
            + (f"  ·  {len(warnings)} cảnh báo nguồn đọc" if warnings else "  ·  Dữ liệu mới")
        )
        self.data_status_label.set_tooltip_text("\n".join(warnings) if warnings else None)
        self.data_status_label.remove_css_class("warning")
        if warnings:
            self.data_status_label.add_css_class("warning")
        self._render(snapshot.hardware)
        if scroll_anchor is not None:
            self._restore_scroll_anchor(*scroll_anchor)

    def _snapshot_failed(self, error: str) -> None:
        self._snapshot_error = True
        self.history_chart.history.append(None, time.clock_gettime(HISTORY_CLOCK))
        self.data_status_label.set_text("Không cập nhật được · giá trị bên dưới có thể đã cũ")
        self.data_status_label.add_css_class("warning")
        self.banner.set_title("Không đọc được dữ liệu mới; chưa xác nhận trạng thái phần cứng")
        if self.last_snapshot is not None:
            self._render(self.last_snapshot)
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
        if self.fan_confirmation is not None:
            self.fan_confirmation.close()
            self.fan_confirmation = None
        self.fan_client.close()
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
        self.system_label.set_text(state.model or "Không rõ model")
        self.system_label.set_tooltip_text(f"BIOS {state.bios_version or '—'} · Kernel {state.kernel}")
        cap = state.capabilities
        power_state = self.power_client.refresh()
        self.banner.set_revealed(bool(
            self.snapshot_stale or cap.external_awccd_controller
            or self.fan_client.state.running or cap.control_state != ControlState.BIOS_AUTO
        ))
        if self.snapshot_stale:
            self.data_status_label.set_text("Không cập nhật được · giá trị bên dưới có thể đã cũ")
            self.data_status_label.add_css_class("warning")
            self.banner.set_title("Không đọc được dữ liệu mới; chưa xác nhận trạng thái phần cứng")
        elif cap.external_awccd_controller:
            self.banner.set_title("Xung đột controller: awccd đang ghi profile và fan boost")
        elif self.fan_client.state.running:
            self.banner.set_title(self.fan_client.state.message)
        elif cap.stable_manual_fan_control:
            self.banner.set_title("Manual fan control đã được xác minh")
        else:
            self.banner.set_title("Chế độ an toàn: BIOS / EC vẫn kiểm soát quạt")

        self._sync_sensor_cards(state)
        resources = self.resources
        cpu_clock = f"{resources.cpu_mhz / 1000:.2f} GHz" if resources.cpu_mhz is not None else "—"
        cpu_usage = f"{resources.cpu_percent:.0f} %" if resources.cpu_percent is not None else "—"
        self.cpu_usage_card.update(
            f"{cpu_clock} / {cpu_usage}",
            "Xung trung bình các luồng · tải toàn CPU" if resources.cpu_percent is not None
            else "Đang lấy mẫu tải CPU…" if resources.cpu_mhz is not None else "Không có dữ liệu hợp lệ",
        )
        gpu_clock = f"{resources.gpu_mhz:.0f} MHz" if resources.gpu_mhz is not None else "—"
        gpu_usage = f"{resources.gpu_percent:.0f} %" if resources.gpu_percent is not None else "—"
        self.gpu_usage_card.update(
            f"{gpu_clock} / {gpu_usage}",
            "NVIDIA GPU 0 · xung đồ họa / mức sử dụng" if resources.gpu_mhz is not None or resources.gpu_percent is not None
            else "Không có dữ liệu NVIDIA hợp lệ",
        )
        gib = 1024 ** 3
        ram_used = f"{resources.ram_used_bytes / gib:.1f}" if resources.ram_used_bytes is not None else "—"
        ram_total = f"{resources.ram_total_bytes / gib:.1f} GiB" if resources.ram_total_bytes is not None else "—"
        ram_percent = (
            f"{100 * resources.ram_used_bytes / resources.ram_total_bytes:.0f} % đang dùng · không tính cache khả dụng"
            if resources.ram_used_bytes is not None and resources.ram_total_bytes
            else "Không có dữ liệu bộ nhớ hợp lệ"
        )
        self.ram_card.update(f"{ram_used} / {ram_total}", ram_percent)
        display_fans = state.awcc_fans or state.fans
        running = sum(1 for fan in display_fans if (fan.rpm or 0) > 0)
        source = "AWCC WMI" if state.awcc_fans else "dell_smm"
        self.fans_card.update(
            f"{running} / {len(display_fans)}", f"Kênh có RPM > 0 · {source}"
        )
        current = state.profile.current or "—"
        self.profile_card.update(PROFILE_LABELS.get(current, current), state.profile.provider or "")
        if current != "—" and current != self._last_rendered_profile:
            self._last_rendered_profile = current
            if getattr(self.settings, "sync_profile_lighting", False):
                self.led_page.apply_profile_lighting(current)

        if power_state.available:
            active = power_state.active or "unknown"
            self.power_row.set_title(f"Chế độ nguồn: {active}")
            self.power_row.set_subtitle(
                f"Performance bị giới hạn: {power_state.performance_degraded}"
                if power_state.performance_degraded
                else "Mode chuẩn được đổi qua power-profiles-daemon D-Bus"
            )
        else:
            self.power_row.set_title("power-profiles-daemon không khả dụng")
            self.power_row.set_subtitle("Fallback sang privileged helper có read-back")

        for preset in PRESETS:
            title = PROFILE_LABELS.get(preset.profile, "Theo hệ thống")
            preset_active = (
                self.settings.preferred_preset == "auto"
                if preset.profile is None
                else preset.profile == state.profile.current
                and self.settings.preferred_preset != "auto"
            )
            status = self._profile_status(state, preset.profile, preset_active, preset=True)
            if preset.key not in self.preset_cards:
                button = Gtk.ToggleButton()
                card = self._control_card(title, PRESET_DESCRIPTIONS[preset.key], status, button, "Chọn chế độ")
                card.add_css_class("preset-card")
                button.connect("clicked", self._request_preset, preset)
                self.preset_box.insert(card, -1)
                card.get_parent().set_focusable(False)
                self.preset_cards[preset.key] = card
            self._update_control_card(self.preset_cards[preset.key], title, status, "Chọn chế độ")

        for profile in tuple(self.profile_cards):
            if profile not in state.profile.choices:
                card = self.profile_cards.pop(profile)
                self.profile_box.remove(card.get_parent())
        for profile in state.profile.choices:
            status = self._profile_status(state, profile, profile == state.profile.current)
            if profile not in self.profile_cards:
                button = Gtk.ToggleButton()
                card = self._control_card(PROFILE_LABELS.get(profile, profile), "", status, button, "Áp dụng profile")
                button.connect("clicked", self._request_profile, profile)
                self.profile_box.insert(card, -1)
                card.get_parent().set_focusable(False)
                self.profile_cards[profile] = card
            self._update_control_card(self.profile_cards[profile], PROFILE_LABELS.get(profile, profile), status, "Áp dụng profile")
        self.profile_empty.set_visible(not bool(state.profile.choices))

        fan_entries = []
        if state.awcc_fans:
            for fan in state.awcc_fans:
                boost = f"{fan.boost}/255" if fan.boost is not None else "—"
                rpm = fan.rpm if fan.rpm is not None else "—"
                fan_entries.append((("awcc", fan.channel), f"{fan.label} · {fan.channel}", f"Boost raw {boost}", f"{rpm} RPM"))
        else:
            for fan in state.fans:
                target = (
                    f" · target {fan.target_rpm} RPM"
                    if fan.target_rpm is not None
                    else ""
                )
                fan_entries.append((("dell", fan.channel), f"{fan.label} · dell_smm kênh {fan.channel}", f"{fan.control_label}{target}", f"{fan.rpm if fan.rpm is not None else '—'} RPM"))
        self._sync_rows(self.fan_list, self.fan_rows, fan_entries)
        for fan in state.awcc_fans:
            self.fan_rows[("awcc", fan.channel)][0].set_tooltip_text(
                f"AWCC kênh {fan.channel} · cảm biến {fan.temperature_channel or '—'} · fan_max tham chiếu {fan.max_rpm or '—'} RPM"
            )
        self._render_fan_controls(state)
        self._render_max_speed(state)

        self.control_row.remove_css_class("success")
        self.control_row.remove_css_class("warning")
        self.control_row.add_css_class(_status_css(cap.control_state))
        labels = {
            ControlState.BIOS_AUTO: "BIOS / EC đang kiểm soát",
            ControlState.MANUAL: "Driver báo manual — chưa xác minh độ ổn định",
            ControlState.MIXED: "Trạng thái điều khiển hỗn hợp",
            ControlState.UNKNOWN: "Không xác định được quyền điều khiển",
            ControlState.UNAVAILABLE: "Không có backend quạt",
        }
        self.control_row.set_title(
            "Controller bên ngoài đang hoạt động"
            if cap.external_awccd_controller
            else labels[cap.control_state]
        )
        self.control_row.set_subtitle(" ".join(cap.reasons))
        if self.fan_client.state.running:
            self.control_row.set_title("Phiên AWCC boost có watchdog — không phải SMM manual")
            self.control_row.set_subtitle(self.fan_client.state.message)

    def _max_speed_block_reason(self, state):
        if self._profile_change_busy() or self.fan_confirmation is not None:
            return "Chờ thao tác profile/quạt hiện tại kết thúc trước."
        if state is None or self.snapshot_stale:
            return "Chờ dữ liệu hệ thống mới trước khi yêu cầu Max Speed."
        if state.capabilities.external_awccd_controller:
            return "Controller bên ngoài đang hoạt động."
        if (sorted(f.channel for f in state.fans) != [1, 2, 3, 4]
                or any(f.pwm_enable != 2 for f in state.fans)):
            return "Cần đủ 4 kênh dell_smm đang BIOS-auto."
        return self.max_speed_client.unavailable_reason

    def _render_max_speed(self, state):
        reason = self._max_speed_block_reason(state)
        self.max_speed_button.set_sensitive(reason is None)
        detail = reason or "Gửi mức cao nhất một lần; BIOS có thể tự điều chỉnh lại."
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

    def _request_max_speed(self, _button):
        reason = self._max_speed_block_reason(self.last_snapshot)
        if reason:
            self.notify(reason)
            return
        if self.max_speed_client.request(self._max_speed_finished):
            self.notify("Đang yêu cầu mức quạt cao nhất một lần…")
            self._fan_changed()  # Cached render only, no extra sensor read.

    def _max_speed_finished(self, result):
        if not self.closed:
            self.notify(result.message)
            self._fan_changed()  # Acknowledgement only, no RPM verification.

    def _fan_changed(self):
        if not self.closed and self.last_snapshot is not None:
            # Keep controls immediately responsive; never perform a hardware read here.
            self._render(self.last_snapshot)

    def _fan_experimental_changed(self, toggle):
        if self.fan_client.state.running or self.fan_confirmation is not None:
            toggle.set_active(self.fan_client.experimental is True)
            return
        self._syncing_fan_slider = True
        for channel, slider in self.fan_sliders.items():
            self.fan_desired[channel] = 100
            slider.set_value(100)
        self._syncing_fan_slider = False
        self.fan_client.set_experimental(toggle.get_active())

    def _fan_start_profile_allowed(self, state):
        return state.profile.current in (("balanced", "performance")
                                        if self.fan_client.experimental is True else ("custom",))

    def _render_fan_controls(self, state):
        client = self.fan_client
        status = client.state
        self.recovery_button.set_visible(status.running)
        self.sections.get_page(self.fan_list.get_parent()).set_needs_attention(status.running)
        reason = client.unavailable_reason
        experimental = client.experimental is True
        custom = state.profile.current == "custom"
        self.fan_experimental_toggle.set_sensitive(not status.running and self.fan_confirmation is None)
        if status.running:
            self.fan_controls_toggle.set_active(True)
        self.fan_controls_toggle.set_label(
            "Điều khiển quạt · phiên đang hoạt động" if status.running else "Hiện điều khiển quạt nâng cao"
        )
        self.fan_controls_toggle.set_sensitive(not status.running)
        expanded = self.fan_controls_toggle.get_active()
        self.session_panel.set_visible(expanded)
        self.fan_summary.set_text(
            status.message if status.running else reason or (
                "THỬ NGHIỆM GIỚI HẠN · từ Balanced/Performance; helper tự quản lý Custom và phục hồi."
                if experimental else "Chọn Custom trong hồ sơ nhiệt để bắt đầu phiên điều khiển quạt.")
        )
        self.fan_start.set_sensitive(bool(self._fan_start_profile_allowed(state) and not self.snapshot_stale and not self._profile_change_busy()
                                          and reason is None and self.fan_confirmation is None))
        self.fan_stop.set_sensitive(status.running)
        for button, prominent in ((self.fan_start, self.fan_start.get_sensitive()),
                                  (self.fan_stop, status.running)):
            if prominent:
                button.add_css_class("suggested-action")
            else:
                button.remove_css_class("suggested-action")
        if status.running:
            detail = f"{status.message} · Còn {status.remaining:.0f} giây."
        else:
            detail = reason or status.message
            detail += (" THỬ NGHIỆM: chỉ các điểm lấy mẫu bước 10 và 255; quạt 3–4 không có raw 0. "
                       "Một kênh khác 100 mỗi lần, tối đa 60 giây; chưa kiểm chứng dài hạn/UI. "
                       "Bắt đầu từ Balanced/Performance; không tự chuyển Custom trước. Raw không phải % RPM."
                       if experimental else " Chọn Custom trước; raw 0–255, một kênh khác 100 mỗi lần. Chỉ 64/100 đã kiểm chứng RPM; raw không phải % RPM.")
        self.fan_session_label.set_text(detail)
        for channel in tuple(self.fan_sliders):
            if ("awcc", channel) not in self.fan_rows:
                del self.fan_sliders[channel]
                del self.fan_apply[channel]
                del self.fan_desired_labels[channel]
                self.fan_desired.pop(channel, None)
        for fan in state.awcc_fans:
            if fan.channel not in (1, 2, 3, 4):
                continue
            channel = fan.channel
            self.fan_rows[("awcc", channel)][0].controls_box.set_visible(expanded)
            if channel not in self.fan_sliders:
                slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 255, 1)
                slider.set_draw_value(True)
                slider.set_digits(0)
                slider.set_hexpand(True)
                slider.set_size_request(100, -1)
                slider.update_property(
                    [Gtk.AccessibleProperty.LABEL],
                    [f"{fan.label}, AWCC kênh {channel}: mức yêu cầu raw 0 đến 255"],
                )
                slider.add_mark(0, Gtk.PositionType.BOTTOM, "raw 0")
                slider.add_mark(255, Gtk.PositionType.BOTTOM, "raw 255")
                slider.set_value(100)
                slider.connect("value-changed", self._fan_slider_changed, channel)
                apply = Gtk.Button(label="Áp dụng")
                apply.set_valign(Gtk.Align.CENTER)
                apply.update_property([Gtk.AccessibleProperty.LABEL], [f"Áp dụng mức yêu cầu cho {fan.label}, kênh {channel}"])
                apply.connect("clicked", self._apply_fan, channel)
                box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                box.append(slider)
                box.append(apply)
                desired = Gtk.Label(label="Mức yêu cầu · raw 100 · chưa gửi", xalign=0, wrap=True)
                desired.add_css_class("dim-label")
                row = self.fan_rows[("awcc", channel)][0]
                row.controls_box.append(desired)
                row.controls_box.append(box)
                self.fan_sliders[channel] = slider
                self.fan_apply[channel] = apply
                self.fan_desired_labels[channel] = desired
                self.fan_desired[channel] = 100
            slider = self.fan_sliders[channel]
            lower = allowed_raw(channel)[0] if experimental else 0
            step = 10 if experimental else 1
            adjustment = slider.get_adjustment()
            if (adjustment.get_lower(), adjustment.get_step_increment()) != (lower, step):
                self._syncing_fan_slider = True
                slider.set_range(lower, 255)
                slider.set_increments(step, 50 if experimental else 10)
                slider.set_value(self.fan_desired[channel])
                slider.clear_marks()
                slider.add_mark(lower, Gtk.PositionType.BOTTOM, f"raw {lower}")
                slider.add_mark(255, Gtk.PositionType.BOTTOM, "raw 255")
                slider.update_property([Gtk.AccessibleProperty.LABEL],
                                       [f"{fan.label}, AWCC kênh {channel}: raw {lower} đến 255" +
                                        (", chỉ mức lấy mẫu; chưa chứng nhận production" if experimental else "")])
                self._syncing_fan_slider = False
            raw = self.fan_desired[channel]
            if status.pending and raw != status.levels[channel - 1]:
                phase = "đang chờ xác nhận"
            elif status.ready and raw == status.levels[channel - 1]:
                phase = "đã xác nhận trong phiên"
            else:
                phase = "chưa gửi"
            self.fan_desired_labels[channel].set_text(f"Mức yêu cầu · raw {raw} · {phase}")
            enabled = bool(custom and not self.snapshot_stale and status.ready
                           and not status.pending and reason is None)
            self.fan_sliders[channel].set_sensitive(enabled)
            self.fan_apply[channel].set_sensitive(enabled and time.monotonic() >= status.cooldown_until
                                                 and self.fan_desired[channel] != status.levels[channel - 1])
            self.fan_sliders[channel].set_tooltip_text(
                ("Thử nghiệm: raw bước 10 và 255; không nội suy các mức chưa thử. Quạt 3–4 không có raw 0. "
                 "Giữ watchdog/nhiệt độ/phục hồi; ba kênh khác giữ 100."
                 if experimental else "Raw 0–255, không phải % RPM; ngoài 64/100 chưa kiểm chứng. Quạt dừng/nóng sẽ khôi phục. Ba kênh khác giữ 100.")
                if enabled else reason or "Chỉ dùng trong phiên Custom đã được helper xác nhận."
            )

    def _fan_slider_changed(self, slider, channel):
        if self._syncing_fan_slider:
            return
        raw = min(255, max(0, int(round(slider.get_value()))))
        if self.fan_client.experimental is True:
            raw = min(allowed_raw(channel), key=lambda value: (abs(value - raw), -value))
        self._syncing_fan_slider = True
        slider.set_value(raw)
        self._syncing_fan_slider = False
        self.fan_desired[channel] = raw  # Selecting a value is NOT a hardware write.
        if self.last_snapshot is not None:
            self._render_fan_controls(self.last_snapshot)

    def _start_fans(self, _button):
        if self.snapshot_stale:
            self.notify("Dữ liệu phần cứng đã cũ; làm mới thành công trước khi bắt đầu phiên quạt.")
            return
        if (self.last_snapshot is None or not self._fan_start_profile_allowed(self.last_snapshot)
                or self._profile_change_busy()):
            self.notify("Chọn Balanced/Performance và chờ thao tác profile hoàn tất trước."
                        if self.fan_client.experimental is True else "Chọn Custom và chờ thao tác profile hoàn tất trước.")
            return
        reason = self.fan_client.unavailable_reason
        if reason:
            self.notify(reason)
            return
        if self.fan_confirmation is not None:
            return
        root = self.get_root()
        if root is None:
            self.notify("Chưa thể xác nhận phiên quạt khi cửa sổ chưa sẵn sàng.")
            return
        dialog = Adw.AlertDialog(
            heading="Bắt đầu THỬ NGHIỆM giới hạn?" if self.fan_client.experimental is True else "Bắt đầu phiên điều khiển quạt?",
            body=("Chưa chứng nhận production. Chỉ mức lấy mẫu bước 10 và 255; quạt 3–4 cấm raw 0. "
                  "Helper tự chuyển Custom rồi phục hồi Balanced/Performance. "
                  if self.fan_client.experimental is True else "Chỉ dùng trong Custom. ") +
                 "Tối đa 60 giây, một kênh khác 100. Raw không phải % RPM. "
                 "Máy từng khựng khi đổi profile. Theo dõi nhiệt độ và dùng Dừng và khôi phục khi cần.",
        )
        dialog.add_response("cancel", "Hủy")
        dialog.add_response("start", "Bắt đầu phiên")
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", self._fan_start_confirmed)
        self.fan_confirmation = dialog
        dialog.present(root)

    def _fan_start_confirmed(self, _dialog, response):
        self.fan_confirmation = None
        if response != "start":
            if self.last_snapshot is not None:
                self._render_fan_controls(self.last_snapshot)
            return
        if (self.closed or self.last_snapshot is None or not self._fan_start_profile_allowed(self.last_snapshot)
                or self.snapshot_stale or self._profile_change_busy() or not self.fan_client.available):
            self.notify("Điều kiện phiên quạt đã thay đổi; không bắt đầu.")
            return
        if self.fan_client.start():
            self._syncing_fan_slider = True
            for channel, slider in self.fan_sliders.items():
                self.fan_desired[channel] = 100
                slider.set_value(100)
                self.fan_desired_labels[channel].set_text("Mức yêu cầu · raw 100 · chưa gửi")
            self._syncing_fan_slider = False
        else:
            self.notify(self.fan_client.unavailable_reason or "Chưa thể bắt đầu phiên quạt.")

    def _apply_fan(self, _button, channel):
        if self.last_snapshot is None or self.last_snapshot.profile.current != "custom" or self.snapshot_stale:
            self.notify("Cần Custom và dữ liệu phần cứng mới trước khi gửi mức quạt.")
            return
        if not self.fan_client.available or not self.fan_client.state.ready:
            self.notify(self.fan_client.unavailable_reason or "Chưa có phiên quạt đã xác nhận.")
            return
        if self.fan_client.experimental is True and not valid_experimental_raw(channel, self.fan_desired.get(channel, 100)):
            self.notify("Mức raw chưa đạt lấy mẫu hoặc đã lỗi; không gửi lệnh.")
            return
        self.fan_client.set_boost(channel, self.fan_desired.get(channel, 100))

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
            self.notify(f"Đang yêu cầu profile {PROFILE_LABELS.get(profile, profile)}…")
            self.refresh()

    def _profile_finished(self, result: ClientResult | PowerProfileResult) -> None:
        self.notify(result.message)
        self.refresh()

    def _profile_change_busy(self) -> bool:
        return (self.profile_client.busy or self.power_client.busy
                or self.fan_client.state.running or self.max_speed_client.busy)

    def _set_profile(self, profile: str, callback) -> bool:
        if self.fan_client.state.running or self.max_speed_client.busy:
            self.notify("Chờ yêu cầu quạt kết thúc hoặc dừng và khôi phục phiên trước khi đổi profile.")
            return False
        if self.power_client.state.supports_platform_profile(profile):
            return self.power_client.set_platform_profile(profile, callback)
        return self.profile_client.set_profile(profile, callback)

    def _request_preset(self, _button: Gtk.Button, preset: Preset) -> None:
        state = self.last_snapshot
        title = PROFILE_LABELS.get(preset.profile, "Theo hệ thống")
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

    def _preset_finished(
        self,
        preset: Preset,
        result: ClientResult | PowerProfileResult,
    ) -> None:
        self.pending_preset = None
        if result.ok:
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

    def _sync_preference_rows(self) -> None:
        self._syncing_preferences = True
        self.color_row.set_selected([item[0] for item in ACCENT_OPTIONS].index(self.settings.accent_color))
        self.theme_row.set_selected([item[0] for item in THEME_OPTIONS].index(self.settings.theme))
        self.history_row.set_selected(HISTORY_OPTIONS.index(self.settings.history_seconds))
        self.animation_row.set_active(self.settings.animate_fans)
        if hasattr(self, "led_page") and hasattr(self.led_page, "sync_switch"):
            self.led_page.sync_switch.set_active(self.settings.sync_profile_lighting)
        self._syncing_preferences = False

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
        color_idx = self.color_row.get_selected()
        theme_idx = self.theme_row.get_selected()
        history_idx = self.history_row.get_selected()
        if (
            color_idx >= len(ACCENT_OPTIONS)
            or theme_idx >= len(THEME_OPTIONS)
            or history_idx >= len(HISTORY_OPTIONS)
        ):
            return
        selected = replace(
            self.settings,
            accent_color=ACCENT_OPTIONS[color_idx][0],
            theme=THEME_OPTIONS[theme_idx][0],
            history_seconds=HISTORY_OPTIONS[history_idx],
            animate_fans=self.animation_row.get_active(),
        )
        if selected == self.settings:
            return
        if self._save_settings(selected, "Đã lưu tùy chỉnh giao diện."):
            self._apply_preferences()
        self._sync_preference_rows()

    def _apply_preferences(self) -> None:
        self.style_manager.set_color_scheme({
            "system": Adw.ColorScheme.DEFAULT, "light": Adw.ColorScheme.FORCE_LIGHT,
            "dark": Adw.ColorScheme.FORCE_DARK,
        }[self.settings.theme])
        self.history_chart.history.seconds = self.settings.history_seconds
        self.history_chart.history.prune(time.clock_gettime(HISTORY_CLOCK))
        self._apply_colors()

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
        self.set_default_size(1080, 800)
        self.set_size_request(480, 520)

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        title = Adw.WindowTitle(title="Alienware Control Center", subtitle="Hiệu năng · Nhiệt độ · Quạt")
        header.set_title_widget(title)
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Làm mới dữ liệu")
        refresh.update_property([Gtk.AccessibleProperty.LABEL], ["Làm mới dữ liệu phần cứng"])
        header.pack_end(refresh)
        overlay = Adw.ToastOverlay()

        def notify(message: str) -> None:
            overlay.add_toast(Adw.Toast.new(message))

        dashboard = Dashboard(backend, notify)
        header.pack_start(dashboard.recovery_button)
        self.connect("close-request", lambda *_args: dashboard.close())
        refresh.connect("clicked", lambda _button: dashboard.refresh())
        overlay.set_child(dashboard)
        toolbar.add_top_bar(header)
        toolbar.add_top_bar(dashboard.navigation)
        toolbar.set_content(overlay)
        self.set_content(toolbar)
