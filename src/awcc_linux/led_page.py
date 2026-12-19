"""Lighting design plus explicit, guarded one-frame hardware apply."""
from __future__ import annotations

import colorsys
import json
import math
import re
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from .i18n import t, t_message
from .led_animations import build_spatial_coordinates, compute_anim_frame, hsv_to_hex, lfx_wheel
from .led_control import LedControlClient, encode_ram_hex_dump
from .led_draft import (
    APPLIED_REGIONS,
    BABC_KEY_IDS,
    LedAppliedStore,
    LedDraftStore,
    default_hw_zone_configs,
)
from .led_visuals import (
    KEYBOARD_FUNCTIONS,
    KEYBOARD_GLYPHS,
    KEYBOARD_ICONS,
    KEYBOARD_ROWS,
    KEYBOARD_SUBLEGENDS,
    STADIUM_LAYOUT,
    STATIC_BASE_RULES,
    STATIC_FULL_CSS,
    SWATCH_COLORS,
    attach_stadium_arc_hitbox,
    build_hardware_model,
    make_alien_head_texture,
)


DYNAMIC_EFFECTS = (
    "Tĩnh (Static)",
    "Sóng cầu vồng (Rainbow Wave)",
    "Nhịp thở (Breathing)",
    "Đảo sắc quang phổ (Spectrum Cycle)",
    "Mắt thần quét ngang (Knight Rider)",
    "Sóng lan tỏa (Radial Ripple)",
    "Đèn rượt đuổi (Theater Chase)",
    "Mưa rơi (Raindrops)",
    "Đốm lửa (Fire Flame)",
)
# Indices in DYNAMIC_EFFECTS that use user-selected colors (Static, Breathing, Knight Rider).
DYNAMIC_COLOR_EFFECT_INDICES = frozenset({0, 2, 4})

DYNAMIC_EFFECTS_EN = (
    "Static",
    "Rainbow Wave",
    "Breathing",
    "Spectrum Cycle",
    "Knight Rider",
    "Radial Ripple",
    "Theater Chase",
    "Raindrops",
    "Fire Flame",
)

EFFECT_DIRECTIONS = (
    "Trái sang phải (Left to Right)",
    "Phải sang trái (Right to Left)",
    "Theo chiều kim đồng hồ (Clockwise)",
    "Ngược chiều kim đồng hồ (Counter-Clockwise)",
)

EFFECT_DIRECTIONS_EN = (
    "Left to Right",
    "Right to Left",
    "Clockwise",
    "Counter-Clockwise",
)

HARDWARE_EFFECT_MODES = (
    ("Nhịp thở (Breathing - Đơn sắc)", "breathing"),
    ("Đảo sắc 2 màu (Morph - Chuyển dần A sang B)", "morph"),
    ("Vòng lặp quang phổ (Spectrum Cycle - Toàn dải màu)", "spectrum"),
    ("Xung nhịp (Pulse - Nhấp nháy năng động)", "pulse"),
    ("Sóng cầu vồng vi điều khiển (Rainbow Wave)", "rainbow"),
)
HARDWARE_EFFECT_NAMES = tuple(name for name, _ in HARDWARE_EFFECT_MODES)
# Indices in HARDWARE_EFFECT_MODES that use user-selected colors (Breathing, Morph, Pulse).
HARDWARE_COLOR_EFFECT_INDICES = frozenset({0, 1, 3})

HARDWARE_EFFECT_MODES_EN = (
    ("Breathing (Single Color)", "breathing"),
    ("Color Morph (A to B)", "morph"),
    ("Spectrum Cycle (Full Spectrum)", "spectrum"),
    ("Pulse (Dynamic Flash)", "pulse"),
    ("Rainbow Wave (Hardware)", "rainbow"),
)
HARDWARE_EFFECT_NAMES_EN = tuple(name for name, _ in HARDWARE_EFFECT_MODES_EN)

HARDWARE_ZONES = (
    ("Logo Alien (Mặt sau laptop - Zone 1)", 1),
    ("Nút nguồn Alien (Mặt trước - Zone 0)", 0),
    ("Dải đèn viền Stadium (Mặt sau - Toàn bộ 10 LED)", "stadium"),
)

HARDWARE_ZONES_EN = (
    ("Alien Logo (Rear Lid - Zone 1)", 1),
    ("Power Button (Front Deck - Zone 0)", 0),
    ("Stadium Ring (Rear - 10 LEDs)", "stadium"),
)

HARDWARE_TEMPOS = (
    ("Tiêu chuẩn (100ms)", 100),
    ("Nhanh (60ms)", 60),
    ("Chậm (150ms)", 150),
)

HARDWARE_TEMPOS_EN = (
    ("Standard (100ms)", 100),
    ("Fast (60ms)", 60),
    ("Slow (150ms)", 150),
)


QUICK_COLOR_PRESETS = (
    ("Mẫu: Tím Alienware", ("#8D8BFF", 80)),
    ("Mẫu: Xanh Cyber Cyan", ("#00E5D0", 100)),
    ("Mẫu: Đỏ Chiến đấu", ("#FF0000", 100)),
    ("Mẫu: Trắng Tinh khiết", ("#FFFFFF", 80)),
    ("Mẫu: Tắt toàn bộ đèn (Dark)", ("#000000", 0)),
)

QUICK_COLOR_PRESETS_EN = (
    ("Preset: Alienware Violet", ("#8D8BFF", 80)),
    ("Preset: Cyber Cyan", ("#00E5D0", 100)),
    ("Preset: Battle Red", ("#FF0000", 100)),
    ("Preset: Pure White", ("#FFFFFF", 80)),
    ("Preset: Stealth Dark (Off)", ("#000000", 0)),
)

PROFILE_LIGHTING_PRESETS = {
    "quiet": {
        "name": "Yên tĩnh / Dịu nhẹ",
        "color": "#00E5D0",
        "brightness": 25,
        "effect": 2,
        "speed": 0.8,
        "direction": 0,
    },
    "balanced": {
        "name": "Cân bằng / Alienware Violet",
        "color": "#8D8BFF",
        "brightness": 80,
        "effect": 0,
        "speed": 1.0,
        "direction": 0,
    },
    "performance": {
        "name": "Hiệu năng / Đỏ Chiến trận",
        "color": "#FF0000",
        "brightness": 100,
        "effect": 0,
        "speed": 1.5,
        "direction": 0,
    },
    "low_power": {
        "name": "Tiết kiệm điện / Stealth Dark",
        "color": "#000000",
        "brightness": 0,
        "effect": 0,
        "speed": 1.0,
        "direction": 0,
    },
}


class LedPage(Gtk.Box):
    def __init__(self, draft_store=None, led_client=None, applied_store=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.draft_store = draft_store if draft_store is not None else LedDraftStore()
        self.applied_store = (
            applied_store if applied_store is not None
            else LedAppliedStore(self.draft_store.path.with_name("led-applied.json"))
        )
        self._pending_auto_regions = {}
        self.led_client = led_client if led_client is not None else LedControlClient()
        self._syncing_editor = False
        self._pending_applied_snapshot = None
        self._last_applied_state = None
        self.colors = {}
        self.selected = set()
        self.zone_buttons = {}
        self.swatch_colors = []
        self.region = "keyboard"
        self.region_effects = {
            "all": {"effect": 0, "speed": 1.0, "direction": 0},
            "keyboard": {"effect": 0, "speed": 1.0, "direction": 0},
            "power": {"effect": 0, "speed": 1.0, "direction": 0},
            "lid": {"effect": 0, "speed": 1.0, "direction": 0},
            "stadium": {"effect": 0, "speed": 1.0, "direction": 0},
        }
        self.hw_zone_configs = default_hw_zone_configs()
        self._last_streamed_kb_colors = None
        self._last_streamed_ch_colors = None
        self._stream_target: str | None = None
        self.provider = Gtk.CssProvider()
        self._last_lid_cache = None
        self._last_power_cache = None
        self._anim_timer_id = None
        self._anim_time = 0.0
        self._anim_speed = 1.0
        self._anim_effect_idx = 0
        self._anim_direction_idx = 0
        self._last_tick_time = None
        self._key_positions = {}
        self._stadium_positions = {}
        self._init_spatial_coordinates()
        self.current_language = "vi"
        self.connect("map", lambda *_: self._resume_animation())
        self.connect("unmap", lambda *_: self._stop_animation())
        self.add_css_class("led-studio")
        self.append(self._label("ALIENFX  /  LIGHTING CONTROL", "section-eyebrow"))
        heading = Gtk.Box(spacing=12)
        self.led_title_label = self._label("Điều khiển ánh sáng AlienFX", "title-2")
        heading.append(self.led_title_label)
        self.led_badge = self._label("ĐIỀU KHIỂN TRỰC TIẾP", "accent")
        self.led_badge.set_tooltip_text("Kết nối trực tiếp hệ thống đèn AlienFX trên laptop")
        self.led_badge.set_hexpand(True)
        self.led_badge.set_halign(Gtk.Align.END)
        heading.append(self.led_badge)
        self.append(heading)
        self.led_sub_label = self._label("Chọn vùng trên mô hình, phối màu và áp dụng trực tiếp lên hệ thống đèn AlienFX.", "dim-label")
        self.append(self.led_sub_label)

        regions = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                              max_children_per_line=5, min_children_per_line=1,
                              row_spacing=8, column_spacing=8)
        self.region_buttons = {}
        group = None
        for key, title in (("all", "Toàn bộ máy"), ("keyboard", "Bàn phím"),
                           ("power", "Nút nguồn"), ("lid", "Logo Alien"), ("stadium", "Stadium")):
            button = Gtk.ToggleButton(label=title)
            if group is not None:
                button.set_group(group)
            else:
                group = button
            button.connect("toggled", self._region_changed, key)
            self.region_buttons[key] = button
            regions.insert(button, -1)
        self.append(regions)
        self.append(build_hardware_model(self))

        selection = Gtk.Box(spacing=8)
        self.selection_label = self._label("", "dim-label")
        self.selection_label.set_hexpand(True)
        selection.append(self.selection_label)
        self.stealth_button = Gtk.Button(label="Tắt đèn (Dark)")
        self.stealth_button.set_tooltip_text("Tắt toàn bộ LED (màu đen #000000, độ sáng 0)")
        self.stealth_button.update_property([Gtk.AccessibleProperty.LABEL], ["Tắt toàn bộ LED, chế độ tối"])
        self.stealth_button.connect("clicked", self._blackout_all)
        selection.append(self.stealth_button)
        select_all = Gtk.Button(label="Chọn cả vùng")
        select_all.connect("clicked", lambda *_: self.select_region())
        self.select_all_btn = select_all
        selection.append(select_all)
        self.append(selection)

        editor = Adw.PreferencesGroup(
            title="Ánh sáng và hiệu ứng",
            description="Chọn mẫu có sẵn, hiệu ứng chuyển động hoặc phối màu tùy chỉnh cho vùng đã chọn.",
        )
        self.editor_group = editor

        self.effect_combo = Adw.ComboRow(
            title="Mẫu và hiệu ứng cho Bàn phím",
            subtitle="Chọn mẫu ánh sáng có sẵn hoặc hiệu ứng chuyển động thời gian thực",
        )
        self.effect_model = Gtk.StringList.new(
            [*DYNAMIC_EFFECTS, *(name for name, _ in QUICK_COLOR_PRESETS)]
        )
        self.effect_combo.set_model(self.effect_model)
        self.effect_combo.connect("notify::selected", self._effect_mode_changed)
        editor.add(self.effect_combo)

        row = Adw.ActionRow(
            title="Màu tùy chỉnh (HEX)",
            subtitle="Nhập mã màu 6 ký tự hex áp dụng cho vùng đang chọn",
        )
        self.custom_color_row = row
        self.hex_entry = Gtk.Entry(text="#8D8BFF", max_length=7, width_chars=8,
                                   valign=Gtk.Align.CENTER)
        self.hex_entry.update_property([Gtk.AccessibleProperty.LABEL], ["Màu LED dạng HEX"])
        self.hex_entry.connect("changed", self._color_changed)
        row.add_suffix(self.hex_entry)
        editor.add(row)

        swatches = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                               max_children_per_line=8, min_children_per_line=4,
                               row_spacing=6, column_spacing=6)
        self.swatches_box = swatches
        for color in SWATCH_COLORS:
            button = Gtk.Button(label="●", tooltip_text=color)
            button.add_css_class("led-swatch-" + color[1:])
            button.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
            self.swatch_colors.append(color)
            button.update_property([Gtk.AccessibleProperty.LABEL], ["Chọn màu " + color])
            button.connect("clicked", self._swatch_clicked, color)
            swatches.insert(button, -1)
        editor.add(swatches)

        brightness_row = Adw.ActionRow(
            title="Độ sáng đèn",
            subtitle="Điều chỉnh cường độ phát sáng AlienFX (0% – 100%)",
        )
        self.brightness_row = brightness_row
        self.brightness = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.brightness.set_value(80)
        self.brightness.set_draw_value(True)
        self.brightness.set_hexpand(True)
        self.brightness.set_size_request(200, -1)
        self.brightness.set_valign(Gtk.Align.CENTER)
        self.brightness.update_property([Gtk.AccessibleProperty.LABEL], ["Độ sáng LED AlienFX, phần trăm"])
        self.brightness.connect("value-changed", lambda *_: self._color_changed())
        brightness_row.add_suffix(self.brightness)
        editor.add(brightness_row)

        speed_row = Adw.ActionRow(title="Tốc độ hiệu ứng", subtitle="Điều chỉnh nhịp chuyển động (0.5x – 3.0x)")
        self.speed_row = speed_row
        self.speed_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.5, 3.0, 0.5)
        self.speed_scale.set_value(1.0)
        self.speed_scale.set_draw_value(True)
        self.speed_scale.set_hexpand(True)
        self.speed_scale.set_size_request(160, -1)
        self.speed_scale.update_property([Gtk.AccessibleProperty.LABEL], ["Tốc độ hiệu ứng LED"])
        self.speed_scale.connect("value-changed", self._anim_speed_changed)
        speed_row.add_suffix(self.speed_scale)
        editor.add(speed_row)

        self.direction_combo = Adw.ComboRow(title="Hướng chuyển động", subtitle="Chiều lan tỏa hiệu ứng ánh sáng")
        self.direction_model = Gtk.StringList.new(list(EFFECT_DIRECTIONS))
        self.direction_combo.set_model(self.direction_model)
        self.direction_combo.connect("notify::selected", self._anim_direction_changed)
        editor.add(self.direction_combo)

        anim_switch_row = Adw.ActionRow(
            title="Mô phỏng hiệu ứng chuyển động",
            subtitle="Hiển thị trực quan hướng di chuyển và nhịp điệu ánh sáng 30 FPS trên giao diện",
        )
        self.anim_switch_row = anim_switch_row
        self.anim_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.anim_switch.update_property([Gtk.AccessibleProperty.LABEL], ["Bật tắt mô phỏng hiệu ứng chuyển động"])
        self.anim_switch.connect("notify::active", self._anim_switch_toggled)
        anim_switch_row.add_suffix(self.anim_switch)
        anim_switch_row.set_activatable_widget(self.anim_switch)
        editor.add(anim_switch_row)

        stream_row = Adw.ActionRow(
            title="Truyền phát ra đèn thật (Live Streaming)",
            subtitle="Liên tục truyền các frame hoạt ảnh thời gian thực (30 FPS) ra toàn bộ máy",
        )
        self.stream_row = stream_row
        self.stream_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.stream_switch.update_property([Gtk.AccessibleProperty.LABEL], ["Bật tắt truyền phát trực tiếp ra đèn bàn phím thật"])
        self.stream_switch.connect("notify::active", self._stream_switch_toggled)
        stream_row.add_suffix(self.stream_switch)
        stream_row.set_activatable_widget(self.stream_switch)
        editor.add(stream_row)

        self.anim_status = self._label("Mô phỏng 30 FPS · Sẵn sàng áp dụng ra đèn thật", "dim-label")
        editor.add(self.anim_status)
        self.append(editor)

        # Hardware Autonomous Effects Menu (API-v4 Controller Engine - 0% CPU)
        hw_effects_group = Adw.PreferencesGroup(
            title="Hiệu ứng phần cứng vi điều khiển (0% CPU)",
            description="Chạy độc lập trên chip AlienFX x17 R1, tự duy trì kể cả khi đóng ứng dụng.",
        )
        self.hw_effects_group = hw_effects_group

        self.hw_effect_combo = Adw.ComboRow(
            title="Hiệu ứng vi điều khiển",
            subtitle="Chế độ chạy độc lập trong chip phần cứng AlienFX",
        )
        self.hw_effect_model = Gtk.StringList.new(list(HARDWARE_EFFECT_NAMES))
        self.hw_effect_combo.set_model(self.hw_effect_model)
        self.hw_effect_combo.connect("notify::selected", self._hw_effect_changed)
        hw_effects_group.add(self.hw_effect_combo)

        self.hw_zone_combo = Adw.ComboRow(
            title="Vùng đèn phần cứng",
            subtitle="Vùng hỗ trợ hiệu ứng chuyển động độc lập của chip x17 R1",
        )
        self.hw_zone_model = Gtk.StringList.new([name for name, _ in HARDWARE_ZONES])
        self.hw_zone_combo.set_model(self.hw_zone_model)
        self.hw_zone_combo.connect("notify::selected", self._hw_zone_changed)
        hw_effects_group.add(self.hw_zone_combo)

        self.hw_color_b_row = Adw.ActionRow(
            title="Màu chuyển sắc B (Đảo sắc Morph)",
            subtitle="Màu thứ hai khi chạy hiệu ứng chuyển sắc giữa 2 màu",
        )
        self.hw_color_b_entry = Gtk.Entry(
            text="#00E5D0", max_length=7, width_chars=8, valign=Gtk.Align.CENTER
        )
        self.hw_color_b_entry.update_property([Gtk.AccessibleProperty.LABEL], ["Màu chuyển sắc B dạng HEX"])
        self.hw_color_b_entry.connect("changed", self._hw_color_b_changed)
        self.hw_color_b_row.add_suffix(self.hw_color_b_entry)
        self.hw_color_b_row.set_visible(False)
        hw_effects_group.add(self.hw_color_b_row)

        self.hw_tempo_combo = Adw.ComboRow(
            title="Tốc độ nhịp chip",
            subtitle="Tần số chu kỳ xung của bộ tuần tự vi điều khiển",
        )
        self.hw_tempo_model = Gtk.StringList.new([label for label, _ in HARDWARE_TEMPOS])
        self.hw_tempo_combo.set_model(self.hw_tempo_model)
        self.hw_tempo_combo.connect("notify::selected", self._hw_tempo_changed)
        hw_effects_group.add(self.hw_tempo_combo)

        hw_apply_row = Adw.ActionRow(
            title="Nạp hiệu ứng vào chip",
            subtitle="Chạy hiệu ứng độc lập trực tiếp trên chip đèn",
        )
        self.hw_apply_row = hw_apply_row
        self.effect_button = Gtk.Button(label="Nạp vào chip", valign=Gtk.Align.CENTER)
        self.effect_button.add_css_class("suggested-action")
        self.effect_button.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Nạp hiệu ứng phần cứng vào chip LED x17 R1"])
        self.effect_button.connect("clicked", self._apply_hardware_effect)
        hw_apply_row.add_suffix(self.effect_button)
        hw_apply_row.set_activatable_widget(self.effect_button)
        hw_effects_group.add(hw_apply_row)

        self.hw_effect_status = self._label(
            "Sẵn sàng nạp hiệu ứng phần cứng vào vi điều khiển.", "dim-label"
        )
        hw_effects_group.add(self.hw_effect_status)
        self.append(hw_effects_group)

        # Advanced options, drafts, and profile thermal sync
        advanced_group = Adw.PreferencesGroup(
            title="Tùy chọn nâng cao và quản lý",
            description="Đồng bộ hồ sơ nhiệt, quản lý tệp bản nháp và khôi phục cài đặt gốc.",
        )
        self.advanced_group = advanced_group

        sync_row = Adw.ActionRow(
            title="Đồng bộ ánh sáng theo Profile",
            subtitle="Tự động chuyển màu sắc theo chế độ Yên tĩnh, Cân bằng hoặc Hiệu năng",
        )
        self.sync_row = sync_row
        self.sync_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.sync_switch.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Bật tắt đồng bộ ánh sáng theo hồ sơ nhiệt"])
        self.sync_switch.connect("notify::active", self._profile_sync_toggled)
        sync_row.add_suffix(self.sync_switch)
        sync_row.set_activatable_widget(self.sync_switch)
        advanced_group.add(sync_row)

        self.sync_status = self._label(
            "Chế độ đồng bộ: Tắt · Giữ nguyên thiết kế tùy chỉnh", "dim-label")
        advanced_group.add(self.sync_status)

        # Collapsible Draft Management
        draft_expander = Adw.ExpanderRow(
            title=t("led.draft_mgmt_title", self.current_language),
            subtitle=t("led.draft_mgmt_sub", self.current_language),
        )
        self.draft_expander = draft_expander

        name_row = Adw.ActionRow(title=t("led.draft_name", self.current_language))
        self.name_row = name_row
        self.draft_name = Gtk.Entry(
            text=t("led.draft_name_default", self.current_language),
            max_length=48, width_chars=16, valign=Gtk.Align.CENTER
        )
        self.draft_name.update_property(
            [Gtk.AccessibleProperty.LABEL],
            [t("led.draft_name_acc", self.current_language)],
        )
        self.draft_name.connect("changed", self._mark_draft_edited)
        name_row.add_suffix(self.draft_name)
        draft_expander.add_row(name_row)

        draft_actions_row = Adw.ActionRow(
            title=t("led.draft_actions", self.current_language),
            subtitle=t("led.draft_actions_sub", self.current_language),
        )
        self.draft_actions_row = draft_actions_row
        draft_buttons_box = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.load_button = Gtk.Button(
            label=t("led.load_saved", self.current_language),
            tooltip_text=t("led.load_saved_tooltip", self.current_language),
        )
        self.load_button.connect("clicked", self._load_draft)
        self.save_button = Gtk.Button(
            label=t("led.save_draft", self.current_language),
            tooltip_text=t("led.save_draft_tooltip", self.current_language),
        )
        self.save_button.add_css_class("suggested-action")
        self.save_button.connect("clicked", self._save_draft)
        draft_buttons_box.append(self.load_button)
        draft_buttons_box.append(self.save_button)
        draft_actions_row.add_suffix(draft_buttons_box)
        draft_expander.add_row(draft_actions_row)

        draft_status_row = Adw.ActionRow(title=t("led.storage_status", self.current_language))
        self.draft_status_row = draft_status_row
        self.draft_status = self._label(t("led.storage_status_initial", self.current_language), "dim-label")
        draft_status_row.add_suffix(self.draft_status)
        draft_expander.add_row(draft_status_row)

        advanced_group.add(draft_expander)

        # Volatile RAM HID Hex Packets Viewer (read-only offline encoding)
        ram_hex_expander = Adw.ExpanderRow(
            title=t("led.ram_hex_title", self.current_language),
            subtitle=t("led.ram_hex_sub", self.current_language),
        )
        self.ram_hex_expander = ram_hex_expander
        self.ram_hex_copy_button = Gtk.Button(
            label=t("led.ram_hex_copy", self.current_language),
            valign=Gtk.Align.CENTER,
        )
        self.ram_hex_copy_button.connect("clicked", self._copy_ram_hex)
        ram_hex_expander.add_suffix(self.ram_hex_copy_button)

        ram_hex_scroll = Gtk.ScrolledWindow(min_content_height=190, max_content_height=280)
        ram_hex_scroll.set_margin_top(6)
        ram_hex_scroll.set_margin_bottom(8)
        ram_hex_scroll.set_margin_start(8)
        ram_hex_scroll.set_margin_end(8)
        self.ram_hex_view = Gtk.TextView(
            editable=False,
            cursor_visible=False,
            monospace=True,
            wrap_mode=Gtk.WrapMode.NONE,
        )
        self.ram_hex_view.update_property(
            [Gtk.AccessibleProperty.LABEL], [t("led.ram_hex_title", self.current_language)])
        ram_hex_scroll.set_child(self.ram_hex_view)
        ram_hex_row = Adw.PreferencesRow(activatable=False, focusable=False)
        ram_hex_row.set_child(ram_hex_scroll)
        ram_hex_expander.add_row(ram_hex_row)
        advanced_group.add(ram_hex_expander)

        # Factory Reset
        reset_row = Adw.ActionRow(
            title=t("led.factory_reset", self.current_language),
            subtitle=t("led.factory_reset_sub", self.current_language),
        )
        self.reset_row = reset_row
        reset = Gtk.Button(
            label=t("led.reset_button", self.current_language),
            tooltip_text=t("led.reset_button_tooltip", self.current_language),
            valign=Gtk.Align.CENTER,
        )
        self.reset_button = reset
        reset.connect("clicked", self._reset)
        reset_row.add_suffix(reset)
        reset_row.set_activatable_widget(reset)
        advanced_group.add(reset_row)

        self.append(advanced_group)

        # General Hardware Controls (AlienFX Hardware Control)
        hardware = Adw.PreferencesGroup(
            title="Áp dụng ra phần cứng (AlienFX)",
            description="Áp dụng màu sắc lên hệ thống đèn của laptop.",
        )
        self.hardware_group = hardware

        auto_apply_row = Adw.ActionRow(
            title="Tự động áp dụng ra đèn thật",
            subtitle="Tự động đồng bộ ra phần cứng khi chọn màu nhanh, mẫu có sẵn hoặc chế độ tối",
        )
        self.auto_apply_row = auto_apply_row
        self.auto_apply_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.auto_apply_switch.set_active(True)
        self.auto_apply_switch.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Tự động áp dụng thiết kế ra đèn thật"])
        auto_apply_row.add_suffix(self.auto_apply_switch)
        auto_apply_row.set_activatable_widget(self.auto_apply_switch)
        hardware.add(auto_apply_row)

        restore_boot_row = Adw.ActionRow(
            title=t("led.restore_boot", self.current_language),
            subtitle=t("led.restore_boot_sub", self.current_language),
        )
        self.restore_boot_row = restore_boot_row
        self.restore_boot_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.restore_boot_switch.set_active(True)
        self.restore_boot_switch.update_property(
            [Gtk.AccessibleProperty.LABEL], [t("led.restore_boot", self.current_language)])
        self.restore_boot_switch.connect("notify::active", self._restore_boot_toggled)
        restore_boot_row.add_suffix(self.restore_boot_switch)
        restore_boot_row.set_activatable_widget(self.restore_boot_switch)
        hardware.add(restore_boot_row)

        apply_actions_row = Adw.ActionRow(
            title="Ghi cấu hình ra đèn thật",
            subtitle="Gửi màu tĩnh cho vùng chọn hoặc toàn bộ máy",
        )
        self.apply_actions_row = apply_actions_row
        apply_buttons_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, valign=Gtk.Align.CENTER)

        self.hardware_button = Gtk.Button(label="Gửi vùng chọn", valign=Gtk.Align.CENTER)
        self.hardware_button.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Gửi một frame màu hiện tại tới vùng LED đang chọn"])
        self.hardware_button.connect("clicked", self._apply_hardware_frame)
        apply_buttons_box.append(self.hardware_button)

        self.apply_all_button = Gtk.Button(label="Áp dụng tất cả", valign=Gtk.Align.CENTER)
        self.apply_all_button.add_css_class("suggested-action")
        self.apply_all_button.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Áp dụng toàn bộ thiết kế ánh sáng lên toàn bộ đèn của laptop"])
        self.apply_all_button.connect("clicked", self._apply_all_hardware)
        apply_buttons_box.append(self.apply_all_button)

        apply_actions_row.add_suffix(apply_buttons_box)
        hardware.add(apply_actions_row)

        self.hardware_status = self._label("Đang kiểm tra helper…", "dim-label")
        hardware.add(self.hardware_status)
        self.append(hardware)

        self._restore_saved_applied_ui()
        self.region_buttons["keyboard"].set_active(True)
        self._refresh_css()
        self._refresh_ram_hex_view()
        self._sync_hardware_control()

    def _t(self, msg: str | None) -> str:
        return t_message(msg, getattr(self, "current_language", "vi"))

    @staticmethod
    def _label(text, style):
        label = Gtk.Label(label=text, xalign=0, wrap=True)
        label.add_css_class(style)
        return label

    def _zone(self, key, text, title):
        button = Gtk.ToggleButton(label=text, tooltip_text=title)
        button.set_hexpand(True)
        button.add_css_class("led-zone")
        button.add_css_class("led-" + key)
        button.update_property([Gtk.AccessibleProperty.LABEL], [title])
        button.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        button.connect("toggled", self._zone_changed, key)
        self.zone_buttons[key] = button
        self.colors[key] = ("#8D8BFF", 80)
        return button

    _attach_stadium_arc_hitbox = staticmethod(attach_stadium_arc_hitbox)

    def _refresh_alien_logo(self, override_colors=None):
        colors = override_colors if override_colors is not None else self.colors
        color, brightness = colors.get("lid", ("#8D8BFF", 80))
        cache_key = (color, brightness)
        if getattr(self, "_last_lid_cache", None) == cache_key:
            return
        self._last_lid_cache = cache_key
        self.logo_preview.set_paintable(make_alien_head_texture(color, brightness, 36, ".82"))

    def _refresh_power_logo(self, override_colors=None):
        if not hasattr(self, "power_preview"):
            return
        colors = override_colors if override_colors is not None else self.colors
        color, brightness = colors.get("power", ("#8D8BFF", 80))
        cache_key = (color, brightness)
        if getattr(self, "_last_power_cache", None) == cache_key:
            return
        self._last_power_cache = cache_key
        self.power_preview.set_paintable(make_alien_head_texture(color, brightness, 22, ".85"))

    @staticmethod
    def _zone_to_region(key: str) -> str:
        if key.startswith("key-"):
            return "keyboard"
        if key.startswith("stadium-"):
            return "stadium"
        if key == "lid":
            return "lid"
        if key == "power":
            return "power"
        return "keyboard"

    def _region_label(self, reg=None) -> str:
        r = reg or self.region
        is_vi = getattr(self, "current_language", "vi") == "vi"
        if is_vi:
            labels = {
                "all": "Toàn bộ máy",
                "keyboard": "Bàn phím",
                "power": "Nút nguồn",
                "lid": "Logo Alien",
                "stadium": "Stadium",
            }
        else:
            labels = {
                "all": "Entire System",
                "keyboard": "Keyboard",
                "power": "Power Button",
                "lid": "Alien Logo",
                "stadium": "Stadium Ring",
            }
        return labels.get(r, r)

    def _region_keys(self):
        if self.region == "all":
            return list(self.zone_buttons.keys())
        return [key for key in self.zone_buttons if
                (key.startswith("key-") if self.region == "keyboard" else
                 key.startswith("stadium-") if self.region == "stadium" else key == self.region)]

    def _current_hw_zone_key(self) -> str:
        if self.region in ("power", "lid", "stadium"):
            return self.region
        zone_idx = self.hw_zone_combo.get_selected() if hasattr(self, "hw_zone_combo") else 0
        return {0: "lid", 1: "power", 2: "stadium"}.get(zone_idx, "lid")

    def _sync_hw_zone_controls(self) -> None:
        if not hasattr(self, "hw_zone_configs"):
            return
        zkey = self._current_hw_zone_key()
        cfg = self.hw_zone_configs.get(zkey, {"effect": 0, "tempo": 0, "color_b": "#00E5D0"})
        syncing = self._syncing_editor
        self._syncing_editor = True
        try:
            if hasattr(self, "hw_effect_combo"):
                self.hw_effect_combo.set_selected(cfg["effect"])
            if hasattr(self, "hw_color_b_row"):
                self.hw_color_b_row.set_visible(cfg["effect"] == 1)
            if hasattr(self, "hw_tempo_combo"):
                self.hw_tempo_combo.set_selected(cfg["tempo"])
            if hasattr(self, "hw_color_b_entry"):
                self.hw_color_b_entry.set_text(cfg["color_b"])
                self.hw_color_b_entry.remove_css_class("error")
        finally:
            self._syncing_editor = syncing
        self._sync_color_controls_visibility()

    def _effect_requires_color(self) -> bool:
        if self.region in ("power", "lid", "stadium"):
            hw_idx = (
                self.hw_effect_combo.get_selected()
                if hasattr(self, "hw_effect_combo")
                else self.hw_zone_configs.get(self.region, {}).get("effect", 0)
            )
            return hw_idx in HARDWARE_COLOR_EFFECT_INDICES
        eff_idx = (
            self.effect_combo.get_selected()
            if hasattr(self, "effect_combo")
            else self._anim_effect_idx
        )
        return eff_idx in DYNAMIC_COLOR_EFFECT_INDICES or eff_idx >= len(DYNAMIC_EFFECTS)

    def _sync_color_controls_visibility(self) -> None:
        show_color = self._effect_requires_color()
        if hasattr(self, "custom_color_row"):
            self.custom_color_row.set_visible(show_color)
        if hasattr(self, "swatches_box"):
            self.swatches_box.set_visible(show_color)
        show_motion = self.region in ("keyboard", "all") and self._anim_effect_idx > 0
        if hasattr(self, "speed_row"):
            self.speed_row.set_visible(show_motion)
        if hasattr(self, "direction_combo"):
            self.direction_combo.set_visible(show_motion)

    def _region_changed(self, button, region):
        if button.get_active():
            if region != self.region and hasattr(self, "stream_switch") and self.stream_switch.get_active():
                keep_kb_stream = (
                    self._stream_target == "keyboard"
                    and region in ("keyboard", "power", "lid", "stadium")
                )
                if not keep_kb_stream:
                    self._disable_stream_silently()
                    self._stop_streams()
            self.region = region
            if hasattr(self, "hw_zone_combo"):
                syncing = self._syncing_editor
                self._syncing_editor = True
                try:
                    if region == "power":
                        self.hw_zone_combo.set_selected(1)
                    elif region == "lid":
                        self.hw_zone_combo.set_selected(0)
                    elif region == "stadium":
                        self.hw_zone_combo.set_selected(2)
                finally:
                    self._syncing_editor = syncing
                self._sync_hw_zone_controls()
            if self.zone_buttons:
                self.select_region()
            if hasattr(self, "hardware_button"):
                self._sync_hardware_control()
            self._sync_region_effects_ui()

    def _sync_region_effects_ui(self):
        reg = self.region
        is_vi = getattr(self, "current_language", "vi") == "vi"
        cfg = self.region_effects.get(reg, {"effect": 0, "speed": 1.0, "direction": 0})
        self._syncing_editor = True
        try:
            if hasattr(self, "effect_combo"):
                self.effect_combo.set_selected(cfg["effect"])
            if hasattr(self, "speed_scale"):
                self.speed_scale.set_value(cfg["speed"])
            if hasattr(self, "direction_combo"):
                self.direction_combo.set_selected(cfg["direction"])
            self._anim_effect_idx = cfg["effect"]
            self._anim_speed = cfg["speed"]
            self._anim_direction_idx = cfg["direction"]
        finally:
            self._syncing_editor = False

        lbl = self._region_label()
        if hasattr(self, "hw_effects_group"):
            self.hw_effects_group.set_visible(reg in ("power", "lid", "stadium", "all"))
            if reg in ("power", "lid", "stadium"):
                if is_vi:
                    self.hw_effects_group.set_title(f"Hiệu ứng phần cứng vi điều khiển · {lbl}")
                    self.hw_effects_group.set_description(
                        f"Chạy độc lập trên chip AlienFX cho {lbl} (0% CPU, tự duy trì kể cả khi đóng app)"
                    )
                else:
                    self.hw_effects_group.set_title(f"Hardware Microcontroller Effects · {lbl}")
                    self.hw_effects_group.set_description(
                        f"Autonomous AlienFX hardware playback for {lbl} (0% CPU, persists after exit)"
                    )
            else:
                self.hw_effects_group.set_title(
                    "Hiệu ứng phần cứng vi điều khiển (0% CPU)" if is_vi else "Hardware Effects (0% CPU)"
                )
                self.hw_effects_group.set_description(
                    "Chạy độc lập trên chip AlienFX x17 R1, tự duy trì kể cả khi đóng ứng dụng."
                    if is_vi else "Runs autonomously on AlienFX chip, persists even after closing app."
                )

        if hasattr(self, "hw_zone_combo"):
            self.hw_zone_combo.set_visible(reg == "all")

        show_sw_effects = reg in ("keyboard", "all")
        for attr in ("effect_combo", "anim_switch_row", "stream_row", "anim_status"):
            if hasattr(self, attr):
                getattr(self, attr).set_visible(show_sw_effects)

        if hasattr(self, "effect_combo"):
            if is_vi:
                self.effect_combo.set_title(f"Mẫu và hiệu ứng cho {lbl}")
                self.effect_combo.set_subtitle(f"Chọn mẫu ánh sáng có sẵn hoặc hiệu ứng cho {lbl}")
            else:
                self.effect_combo.set_title(f"Presets and Effects for {lbl}")
                self.effect_combo.set_subtitle(f"Choose a preset or animation effect for {lbl}")

        if hasattr(self, "stream_row"):
            if reg == "all":
                self.stream_row.set_title(
                    "Truyền phát ra Toàn bộ máy (Live Streaming)" if is_vi else "Live Stream to Entire System"
                )
                self.stream_row.set_subtitle(
                    "Liên tục truyền các frame hoạt ảnh thời gian thực (30 FPS) ra toàn bộ máy"
                    if is_vi else "Continuously stream real-time animation frames (30 FPS) to hardware"
                )
            else:
                self.stream_row.set_title(
                    f"Truyền phát ra {lbl} (Live Streaming)" if is_vi else f"Live Stream to {lbl}"
                )
                self.stream_row.set_subtitle(
                    f"Liên tục truyền các frame hoạt ảnh thời gian thực (30 FPS) ra {lbl}"
                    if is_vi else f"Continuously stream real-time animation frames (30 FPS) to {lbl}"
                )

        if hasattr(self, "hardware_button"):
            if reg == "all":
                self.hardware_button.set_label("Gửi toàn bộ máy" if is_vi else "Apply All Zones")
            else:
                self.hardware_button.set_label(
                    f"Gửi màu tĩnh vào {lbl}" if is_vi else f"Apply Static to {lbl}"
                )
        self._sync_color_controls_visibility()

        if hasattr(self, "anim_status"):
            eff_name = self.effect_model.get_string(cfg["effect"]) if hasattr(self, "effect_model") else ("Hiệu ứng" if is_vi else "Effect")
            if cfg["effect"] == 0:
                self.anim_status.set_text(
                    f"Mô phỏng 30 FPS ({lbl}) · Màu tĩnh · Sẵn sàng áp dụng ra đèn thật"
                    if is_vi else f"30 FPS Simulation ({lbl}) · Static Color · Ready to apply to hardware"
                )
            else:
                streaming = hasattr(self, "stream_switch") and self.stream_switch.get_active()
                if is_vi:
                    prefix = "Đang truyền phát" if streaming else "Mô phỏng"
                    self.anim_status.set_text(f"{prefix} ({lbl}): {eff_name} (30 FPS)")
                else:
                    prefix = "Live streaming" if streaming else "Simulating"
                    self.anim_status.set_text(f"{prefix} ({lbl}): {eff_name} (30 FPS)")


        if hasattr(self, "effect_button"):
            if reg == "power":
                self.effect_button.set_label("Nạp vào Nút nguồn" if is_vi else "Flash to Power Button")
            elif reg == "lid":
                self.effect_button.set_label("Nạp vào Logo Alien" if is_vi else "Flash to Alien Logo")
            elif reg == "stadium":
                self.effect_button.set_label("Nạp vào Stadium" if is_vi else "Flash to Stadium Ring")
            else:
                zone_idx = self.hw_zone_combo.get_selected() if hasattr(self, "hw_zone_combo") else 0
                if zone_idx == 0:
                    self.effect_button.set_label("Nạp vào Logo Alien" if is_vi else "Flash to Alien Logo")
                elif zone_idx == 1:
                    self.effect_button.set_label("Nạp vào Nút nguồn" if is_vi else "Flash to Power Button")
                else:
                    self.effect_button.set_label("Nạp vào Stadium" if is_vi else "Flash to Stadium Ring")

    def _all_hardware_frames(self):
        colors = self.colors
        has_anim = (self._anim_effect_idx != 0 or
                    any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values()))
        if has_anim and hasattr(self, "anim_switch") and self.anim_switch.get_active():
            base_hex = self.hex_entry.get_text() if not self.hex_entry.has_css_class("error") else "#8D8BFF"
            colors = self._compute_anim_frame(
                t=self._anim_time, base_colors=self.colors, base_hex=base_hex
            )

        def rgb(key):
            value, brightness = colors[key]
            return [round(int(value[index:index + 2], 16) * brightness / 100)
                    for index in (1, 3, 5)]

        kb_colors = [[led_id, *rgb(f"key-{row}-{index}")]
                     for row, ids in enumerate(BABC_KEY_IDS)
                     for index, led_id in enumerate(ids) if led_id is not None]

        ch_colors = [[0, *rgb("power")], [1, *rgb("lid")]]
        ch_colors.extend([zone, *rgb(f"stadium-{zone}")] for zone in range(10, 20))
        return kb_colors, ch_colors

    def _hardware_frame(self, region=None):
        region = region or self.region
        colors = self.colors
        has_anim = (self._anim_effect_idx != 0 or
                    any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values()))
        if has_anim and hasattr(self, "anim_switch") and self.anim_switch.get_active():
            base_hex = self.hex_entry.get_text() if not self.hex_entry.has_css_class("error") else "#8D8BFF"
            colors = self._compute_anim_frame(
                t=self._anim_time, base_colors=self.colors, base_hex=base_hex, region=region
            )

        def rgb(key):
            value, brightness = colors[key]
            return [round(int(value[index:index + 2], 16) * brightness / 100)
                    for index in (1, 3, 5)]

        if region == "keyboard":
            return "keyboard", [[led_id, *rgb(f"key-{row}-{index}")]
                                for row, ids in enumerate(BABC_KEY_IDS)
                                for index, led_id in enumerate(ids) if led_id is not None]
        if region == "power":
            return "chassis", [[0, *rgb("power")]]
        if region == "lid":
            return "chassis", [[1, *rgb("lid")]]
        if region == "stadium":
            return "chassis", [[z, *rgb(f"stadium-{z}")] for z in range(10, 20)]
        if region == "all":
            return "chassis", [[0, *rgb("power")], [1, *rgb("lid")],
                               *[[z, *rgb(f"stadium-{z}")] for z in range(10, 20)]]
        return None, None

    def _sync_hardware_control(self):
        def operation_reason(operation):
            checker = getattr(self.led_client, "operation_reason", None)
            reason = checker(operation) if checker else None
            return reason if isinstance(reason, str) else None

        if self.led_client.busy:
            if hasattr(self, "apply_all_button"):
                self.apply_all_button.set_sensitive(False)
            if hasattr(self, "hardware_button"):
                self.hardware_button.set_sensitive(False)
            if hasattr(self, "effect_button"):
                self.effect_button.set_sensitive(False)
            self.hardware_status.set_text(self._t("LED helper đang xử lý; vui lòng chờ…"))
            if hasattr(self, "hw_effect_status"):
                self.hw_effect_status.set_text(self._t("LED helper đang xử lý; vui lòng chờ…"))
            return

        kb_reason = self.led_client.unavailable_reason("keyboard")
        ch_reason = self.led_client.unavailable_reason("chassis")

        all_reason = operation_reason("all") or kb_reason or ch_reason
        can_apply_all = all_reason is None
        if hasattr(self, "stream_switch"):
            stream_reason = operation_reason("stream") or ((kb_reason or ch_reason) if self.region == "all" else (
                kb_reason if self.region == "keyboard" else ch_reason)
            )
            self.stream_switch.set_sensitive(stream_reason is None)
            self.stream_switch.set_tooltip_text(self._t(stream_reason) if stream_reason else None)
        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(can_apply_all)
            self.apply_all_button.set_tooltip_text(
                self._t(all_reason or "Ghi đồng thời toàn bộ Bàn phím, Nút nguồn, Logo và Stadium.")
            )

        target, _colors = self._hardware_frame()
        if target is None:
            region_reason = "Chọn một vùng cụ thể trên mô hình."
        else:
            region_reason = operation_reason(self.region) or self.led_client.unavailable_reason(target)
        if hasattr(self, "hardware_button"):
            self.hardware_button.set_sensitive(region_reason is None)
            reg_lbl = self._region_label()
            self.hardware_button.set_tooltip_text(
                self._t(region_reason) if region_reason else (
                    f"Gửi đúng một frame cho vùng {self.region}."
                    if getattr(self, "current_language", "vi") == "vi"
                    else f"Send a single frame to {reg_lbl}."
                )
            )

        zone_idx = self.hw_zone_combo.get_selected() if hasattr(self, "hw_zone_combo") else 0
        target_zone = self.region if self.region != "all" else (
            HARDWARE_ZONES[zone_idx][1] if 0 <= zone_idx < len(HARDWARE_ZONES) else 1
        )
        is_kb = (target_zone == "keyboard")
        active_reason = ("Bàn phím chỉ hỗ trợ một frame tĩnh hoặc mô phỏng phần mềm." if is_kb
                         else operation_reason("effect") or ch_reason)
        can_effect = active_reason is None
        if hasattr(self, "effect_button"):
            self.effect_button.set_sensitive(can_effect)
            hw_idx = self.hw_effect_combo.get_selected() if hasattr(self, "hw_effect_combo") else 0
            is_vi = getattr(self, "current_language", "vi") == "vi"
            names = HARDWARE_EFFECT_NAMES if is_vi else HARDWARE_EFFECT_NAMES_EN
            eff_label = names[hw_idx] if 0 <= hw_idx < len(names) else ("Hiệu ứng phần cứng" if is_vi else "Hardware Effect")
            effect_tip = (
                self._t(active_reason) if active_reason
                else (
                    f"Nạp vào {self._region_label()} chạy độc lập (0% CPU)."
                    if is_vi else
                    f"Flash to {self._region_label()} to run independently (0% CPU)."
                )
            )
            self.effect_button.set_tooltip_text(effect_tip)

        status_reason = region_reason or (all_reason if self.region == "all" else None)
        if status_reason:
            self.hardware_status.set_text(self._t(status_reason))
            if hasattr(self, "hw_effect_status"):
                self.hw_effect_status.set_text(self._t(active_reason or status_reason))
        else:
            self.hardware_status.set_text(self._t("Sẵn sàng áp dụng thiết kế lên đèn thật."))
            if hasattr(self, "hw_effect_status") and active_reason:
                self.hw_effect_status.set_text(self._t(active_reason))
            elif hasattr(self, "hw_effect_status") and not self.hw_effect_status.get_text().startswith("Đã nạp") and not self.hw_effect_status.get_text().startswith("Đang nạp") and not self.hw_effect_status.get_text().startswith("Successfully") and not self.hw_effect_status.get_text().startswith("Flashing"):
                self.hw_effect_status.set_text(self._t("Sẵn sàng nạp hiệu ứng phần cứng vào vi điều khiển."))

    def _capture_applied_snapshot(self) -> dict:
        return {
            "zones": {key: (val[0], val[1]) for key, val in self.colors.items()},
            "hw_zone_configs": {key: dict(cfg) for key, cfg in self.hw_zone_configs.items()},
            "region": self.region,
            "animated": bool(self.anim_switch.get_active()),
            "restore_on_boot": (
                self.restore_boot_switch.get_active()
                if hasattr(self, "restore_boot_switch") else True
            ),
        }

    def _snapshot_frame(self, snapshot, keyboard, chassis):
        if not snapshot["animated"]:
            return
        keyboard_keys = {led_id: f"key-{row}-{index}"
                         for row, ids in enumerate(BABC_KEY_IDS)
                         for index, led_id in enumerate(ids) if led_id is not None}
        chassis_keys = {0: "power", 1: "lid", **{zone: f"stadium-{zone}" for zone in range(10, 20)}}
        for frame, key_map in ((keyboard, keyboard_keys), (chassis, chassis_keys)):
            for zone, red, green, blue in frame:
                snapshot["zones"][key_map[zone]] = (f"#{red:02X}{green:02X}{blue:02X}", 100)

    def _restore_saved_applied_ui(self) -> None:
        if not hasattr(self, "applied_store"):
            return
        try:
            saved = self.applied_store.load(self.colors.keys())
        except (OSError, ValueError, json.JSONDecodeError):
            saved = None
        if saved is None:
            return
        self.colors = dict(saved["zones"])
        self.hw_zone_configs = {key: dict(cfg) for key, cfg in saved["hw_zone_configs"].items()}
        if hasattr(self, "restore_boot_switch"):
            syncing = self._syncing_editor
            self._syncing_editor = True
            try:
                self.restore_boot_switch.set_active(saved["restore_on_boot"])
            finally:
                self._syncing_editor = syncing
        self._last_applied_state = {
            "zones": dict(saved["zones"]),
            "chassis_effects": {key: dict(spec) for key, spec in saved["chassis_effects"].items()},
            "applied_regions": list(saved["applied_regions"]),
        }
        self._sync_hw_zone_controls()
        self._refresh_ram_hex_view()

    def _refresh_ram_hex_view(self) -> None:
        if not hasattr(self, "ram_hex_view"):
            return
        lang = getattr(self, "current_language", "vi")
        applied_state = getattr(self, "_last_applied_state", None)
        if applied_state is not None:
            zones = applied_state["zones"]
            effects = applied_state["chassis_effects"]
            applied = True
        else:
            zones = self.colors
            raw_effects = getattr(self.led_client, "_chassis_effects", None)
            effects = dict(raw_effects) if isinstance(raw_effects, dict) else {}
            applied = False
        try:
            text = encode_ram_hex_dump(zones, effects, lang=lang, applied=applied,
                                       applied_regions=applied_state.get("applied_regions", []) if applied else [])
        except (ValueError, KeyError, TypeError):
            return
        self.ram_hex_view.get_buffer().set_text(text)

    def _copy_ram_hex(self, *_args) -> None:
        if not hasattr(self, "ram_hex_view"):
            return
        buf = self.ram_hex_view.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        display = self.get_display() or Gdk.Display.get_default()
        if display is not None and text:
            display.get_clipboard().set(text)

    def _restore_boot_toggled(self, switch, _pspec) -> None:
        if self._syncing_editor or not hasattr(self, "applied_store"):
            return
        try:
            self.applied_store.set_restore_on_boot(
                switch.get_active(),
                fallback_zones=self.colors,
                fallback_hw_configs=self.hw_zone_configs,
                fallback_effects=getattr(self.led_client, "_chassis_effects", None),
            )
        except (OSError, ValueError, TypeError):
            self._syncing_editor = True
            try:
                switch.set_active(not switch.get_active())
            finally:
                self._syncing_editor = False
            self.hardware_status.set_text(self._t("Không lưu được tùy chọn khôi phục LED."))

    def _persist_applied_state(self, snapshot: dict) -> None:
        if not hasattr(self, "applied_store"):
            return False
        region = snapshot.get("region")
        previous = self._last_applied_state
        applied_regions = set(previous.get("applied_regions", ())) if previous else set()
        changed_regions = set(snapshot.get("applied_regions", ("keyboard", "power", "lid", "stadium") if region == "all" else (region,)))
        # The unacknowledged chassis step may have partially changed its zones.
        applied_regions.difference_update(snapshot.get("unconfirmed_regions", ()))
        applied_regions.update(changed_regions)
        if changed_regions != {"keyboard", "power", "lid", "stadium"}:
            zones = dict(previous["zones"]) if previous else dict(snapshot["zones"])
            for key, value in snapshot["zones"].items():
                if (("keyboard" in changed_regions and key.startswith("key-"))
                        or key in changed_regions
                        or ("stadium" in changed_regions and key.startswith("stadium-"))):
                    zones[key] = value
            snapshot = {**snapshot, "zones": zones}
        effects = getattr(self.led_client, "_chassis_effects", None)
        effects_copy = dict(previous["chassis_effects"]) if previous else {}
        current_effects = dict(effects) if isinstance(effects, dict) else {}
        for key in changed_regions.intersection({"power", "lid", "stadium"}):
            effects_copy.pop(key, None)
            if key in current_effects:
                effects_copy[key] = current_effects[key]
        self._last_applied_state = {
            "zones": dict(snapshot["zones"]),
            "chassis_effects": {k: dict(v) for k, v in effects_copy.items()},
            "applied_regions": sorted(applied_regions),
        }
        self._refresh_ram_hex_view()
        try:
            self.applied_store.save(
                snapshot["zones"],
                snapshot["hw_zone_configs"],
                chassis_effects=effects_copy,
                restore_on_boot=self.restore_boot_switch.get_active(),
                applied_regions=sorted(applied_regions),
            )
            return True
        except (OSError, ValueError, TypeError):
            return False

    def _begin_led_write(self):
        try:
            self.applied_store.begin_write()
            return True
        except (OSError, ValueError, TypeError):
            self.hardware_status.set_text(self._t("Không thể khóa khôi phục LED; chưa gửi lệnh."))
            return False

    def _apply_all_hardware(self, *_):
        if self.led_client.busy:
            return
        if not self._begin_led_write():
            return
        if self.region_effects.get("all", {}).get("effect", 0) > 0 and hasattr(self.led_client, "clear_chassis_effects"):
            self.led_client.clear_chassis_effects("all")
        kb_colors, ch_colors = self._all_hardware_frames()
        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(False)
        if hasattr(self, "hardware_button"):
            self.hardware_button.set_sensitive(False)
        if hasattr(self, "effect_button"):
            self.effect_button.set_sensitive(False)
        self.hardware_status.set_text(self._t("Đang áp dụng toàn bộ đèn trên máy…"))
        self._pending_applied_snapshot = self._capture_applied_snapshot()
        self._pending_applied_snapshot["region"] = "all"
        self._snapshot_frame(self._pending_applied_snapshot, kb_colors, ch_colors)
        if not self.led_client.request_all(kb_colors, ch_colors, self._hardware_finished):
            self._pending_applied_snapshot = None
            self.applied_store.release_write()
            self._sync_hardware_control()

    def _apply_hardware_effect(self, *_, region=None):
        region = region or self.region
        queued_config = self.hw_zone_configs.get(region, {}) if region != self.region else {}
        if self.led_client.busy or not hasattr(self.led_client, "request_effect"):
            return

        hw_idx = self.hw_effect_combo.get_selected() if hasattr(self, "hw_effect_combo") else None
        hw_idx = queued_config.get("effect", hw_idx)
        if hw_idx is not None and 0 <= hw_idx < len(HARDWARE_EFFECT_MODES):
            effect_type = HARDWARE_EFFECT_MODES[hw_idx][1]
            tempo_idx = self.hw_tempo_combo.get_selected() if hasattr(self, "hw_tempo_combo") else 0
            tempo_idx = queued_config.get("tempo", tempo_idx)
            tempo = HARDWARE_TEMPOS[tempo_idx][1] if 0 <= tempo_idx < len(HARDWARE_TEMPOS) else 100
            zone_idx = self.hw_zone_combo.get_selected() if hasattr(self, "hw_zone_combo") else 0
            if region == "power":
                zone = 0
            elif region == "lid":
                zone = 1
            elif region == "stadium":
                zone = "stadium"
            else:
                zone = HARDWARE_ZONES[zone_idx][1] if 0 <= zone_idx < len(HARDWARE_ZONES) else 1
            names = HARDWARE_EFFECT_NAMES if getattr(self, "current_language", "vi") == "vi" else HARDWARE_EFFECT_NAMES_EN
            eff_title = names[hw_idx]
        else:
            if self._anim_effect_idx == 0:
                self._anim_effect_idx = 2
                if hasattr(self, "effect_combo"):
                    self.effect_combo.set_selected(2)
                if hasattr(self, "anim_switch"):
                    self.anim_switch.set_active(True)
                self._start_animation()

            effect_map = {
                0: ("breathing", 80),
                1: ("rainbow", 100),      # Rainbow Wave -> Rainbow
                2: ("breathing", 80),     # Breathing
                3: ("spectrum", 120),     # Spectrum Cycle
                4: ("pulse", 80),         # Knight Rider -> Pulse
                5: ("morph", 100),        # Ripple -> Morph
                6: ("rainbow", 100),      # Theater Chase -> Rainbow
            }
            effect_type, tempo = effect_map.get(self._anim_effect_idx, ("breathing", 100))
            if region == "power":
                zone = 0
            elif region == "stadium":
                zone = "stadium"
            else:
                zone = 1
            eff_title = self.effect_model.get_string(self._anim_effect_idx) if hasattr(self, "effect_model") else effect_type

        if zone == 0:
            color_key = "power"
        elif zone == "stadium":
            color_key = "stadium-10"
        else:
            color_key = "lid"
        val, bri = self.colors.get(color_key, ("#8D8BFF", 80))
        color = [round(int(val[i:i+2], 16) * bri / 100) for i in (1, 3, 5)]

        color_b = [0, 229, 208]
        if hasattr(self, "hw_color_b_entry"):
            text = queued_config.get("color_b", self.hw_color_b_entry.get_text()).strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", text):
                color_b = [round(int(text[i:i+2], 16) * bri / 100) for i in (1, 3, 5)]
        if color_b == color:
            color_b = [0, 229, 208] if color != [0, 229, 208] else [255, 0, 128]

        if not self._begin_led_write():
            return

        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(False)
        if hasattr(self, "hardware_button"):
            self.hardware_button.set_sensitive(False)
        if hasattr(self, "effect_button"):
            self.effect_button.set_sensitive(False)

        msg = f"Đang nạp hiệu ứng {eff_title} vào chip phần cứng…"
        self.hardware_status.set_text(self._t(msg))
        if hasattr(self, "hw_effect_status"):
            self.hw_effect_status.set_text(self._t(msg))

        self._pending_applied_snapshot = self._capture_applied_snapshot()
        self._pending_applied_snapshot["region"] = "power" if zone == 0 else "stadium" if zone == "stadium" else "lid"
        if not self.led_client.request_effect(zone, effect_type, color, color_b, tempo, self._hardware_finished):
            self._pending_applied_snapshot = None
            self.applied_store.release_write()
            self._sync_hardware_control()

    def _apply_hardware_frame(self, *_, region=None):
        region = region or self.region
        target, colors = self._hardware_frame(region)
        if target is None:
            self._sync_hardware_control()
            return
        if not self._begin_led_write():
            return
        if target == "chassis" and hasattr(self.led_client, "clear_chassis_effects"):
            self.led_client.clear_chassis_effects(region)
        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(False)
        self.hardware_button.set_sensitive(False)
        if hasattr(self, "effect_button"):
            self.effect_button.set_sensitive(False)
        self.hardware_status.set_text(self._t("Đang chờ xác thực và gửi một frame…"))
        self._pending_applied_snapshot = self._capture_applied_snapshot()
        self._pending_applied_snapshot["region"] = region
        if region == "all" and target == "chassis":
            self._pending_applied_snapshot["applied_regions"] = ("power", "lid", "stadium")
        self._snapshot_frame(self._pending_applied_snapshot, colors if target == "keyboard" else [],
                             colors if target == "chassis" else [])
        if not self.led_client.request(target, colors, self._hardware_finished):
            self._pending_applied_snapshot = None
            self.applied_store.release_write()
            self._sync_hardware_control()

    def _hardware_finished(self, result):
        snapshot = getattr(self, "_pending_applied_snapshot", None)
        self._pending_applied_snapshot = None
        saved = True
        partial = getattr(result, "applied_regions", ())
        if snapshot is not None and (result.ok or partial):
            if partial and not result.ok:
                snapshot["applied_regions"] = partial
                if snapshot.get("region") == "all":
                    snapshot["unconfirmed_regions"] = set(APPLIED_REGIONS) - set(partial)
            saved = self._persist_applied_state(snapshot)
            changed = set(snapshot.get("applied_regions", ("keyboard", "power", "lid", "stadium") if snapshot.get("region") == "all" else (snapshot.get("region"),)))
            complete = changed == {"keyboard", "power", "lid", "stadium"}
            if saved and result.ok and (not self.applied_store.was_pending or complete):
                try:
                    self.applied_store.finish_write()
                except OSError:
                    saved = False
        self.applied_store.release_write()
        self._sync_hardware_control()
        message = result.message if saved else "Không lưu được trạng thái LED; khôi phục khi đăng nhập đã khóa."
        self.hardware_status.set_text(self._t(message))
        if hasattr(self, "hw_effect_status"):
            self.hw_effect_status.set_text(self._t(message))
        for region in self._pending_auto_regions:
            GLib.idle_add(lambda target=region: self._auto_apply_if_enabled(region=target))
        self._pending_auto_regions.clear()

    def _auto_apply_if_enabled(self, all_zones=False, region=None):
        region = "all" if all_zones else region or self.region
        if not hasattr(self, "auto_apply_switch") or not self.auto_apply_switch.get_active():
            return
        if hasattr(self, "stream_switch") and self.stream_switch.get_active():
            if self._stream_target != "keyboard" or region in ("keyboard", "all"):
                return
        if self.led_client.busy:
            self._pending_auto_regions[region] = True
            return
        if region in ("power", "lid", "stadium") and self.region_effects[region]["effect"] > 0:
            if not self.led_client.unavailable_reason("chassis"):
                self._apply_hardware_effect(region=region)
                return
        if region == "all":
            if self.led_client.unavailable_reason("keyboard") or self.led_client.unavailable_reason("chassis"):
                return
            self._apply_all_hardware()
        else:
            target = "keyboard" if region == "keyboard" else "chassis" if region in ("power", "lid", "stadium") else None
            if not target or self.led_client.unavailable_reason(target):
                return
            self._apply_hardware_frame(region=region)

    def set_language(self, lang: str) -> None:
        self.current_language = lang
        is_vi = lang == "vi"

        if hasattr(self, "led_title_label"):
            self.led_title_label.set_text(t("led.title", lang))
        if hasattr(self, "led_badge"):
            self.led_badge.set_text(t("led.badge", lang))
            self.led_badge.set_tooltip_text(t("led.badge_tooltip", lang))
        if hasattr(self, "led_sub_label"):
            self.led_sub_label.set_text(t("led.subtitle", lang))

        region_titles = {
            "vi": {"all": "Toàn bộ máy", "keyboard": "Bàn phím", "power": "Nút nguồn", "lid": "Logo Alien", "stadium": "Stadium"},
            "en": {"all": "Entire System", "keyboard": "Keyboard", "power": "Power Button", "lid": "Alien Logo", "stadium": "Stadium Ring"},
        }
        for key, btn in getattr(self, "region_buttons", {}).items():
            btn.set_label(region_titles.get(lang, region_titles["vi"]).get(key, btn.get_label()))

        if hasattr(self, "keyboard_info_note"):
            self.keyboard_info_note.set_text(t("led.keyboard_note", lang))
        if hasattr(self, "stealth_button"):
            self.stealth_button.set_label(t("led.stealth", lang))
            self.stealth_button.set_tooltip_text(t("led.stealth_tooltip", lang))
        if hasattr(self, "select_all_btn"):
            self.select_all_btn.set_label(t("led.select_all", lang))

        # Update Combo Models in-place
        syncing = self._syncing_editor
        self._syncing_editor = True
        try:
            if hasattr(self, "hw_effect_model"):
                hw_effects = HARDWARE_EFFECT_NAMES if is_vi else HARDWARE_EFFECT_NAMES_EN
                self.hw_effect_model.splice(0, self.hw_effect_model.get_n_items(), list(hw_effects))
            if hasattr(self, "hw_zone_model"):
                hw_zones = HARDWARE_ZONES if is_vi else HARDWARE_ZONES_EN
                self.hw_zone_model.splice(0, self.hw_zone_model.get_n_items(), [name for name, _ in hw_zones])
            if hasattr(self, "hw_tempo_model"):
                hw_tempos = HARDWARE_TEMPOS if is_vi else HARDWARE_TEMPOS_EN
                self.hw_tempo_model.splice(0, self.hw_tempo_model.get_n_items(), [label for label, _ in hw_tempos])
            if hasattr(self, "effect_model"):
                prev_eff = self.effect_combo.get_selected()
                dyn_effects = DYNAMIC_EFFECTS if is_vi else DYNAMIC_EFFECTS_EN
                color_presets = QUICK_COLOR_PRESETS if is_vi else QUICK_COLOR_PRESETS_EN
                self.effect_model.splice(
                    0,
                    self.effect_model.get_n_items(),
                    [*dyn_effects, *(name for name, _ in color_presets)],
                )
                if prev_eff < self.effect_model.get_n_items():
                    self.effect_combo.set_selected(prev_eff)
            if hasattr(self, "direction_model"):
                directions = EFFECT_DIRECTIONS if is_vi else EFFECT_DIRECTIONS_EN
                self.direction_model.splice(0, self.direction_model.get_n_items(), list(directions))
        finally:
            self._syncing_editor = syncing

        self.editor_group.set_title(t("led.editor_group", lang))
        self.editor_group.set_description(t("led.editor_group_desc", lang))
        self.custom_color_row.set_title(t("led.custom_color", lang))
        self.custom_color_row.set_subtitle(t("led.custom_color_sub", lang))
        self.brightness_row.set_title(t("led.brightness", lang))
        self.brightness_row.set_subtitle(t("led.brightness_sub", lang))
        self.hardware_group.set_title(t("led.hardware_group", lang))
        self.hardware_group.set_description(t("led.hardware_group_desc", lang))
        self.auto_apply_row.set_title(t("led.auto_apply", lang))
        self.auto_apply_row.set_subtitle(t("led.auto_apply_sub", lang))
        if hasattr(self, "restore_boot_row"):
            self.restore_boot_row.set_title(t("led.restore_boot", lang))
            self.restore_boot_row.set_subtitle(t("led.restore_boot_sub", lang))
            self.restore_boot_switch.update_property(
                [Gtk.AccessibleProperty.LABEL], [t("led.restore_boot", lang)])
        self.apply_actions_row.set_title(t("led.apply_actions_title", lang))
        self.apply_actions_row.set_subtitle(t("led.apply_actions_sub", lang))
        self.apply_all_button.set_label(t("led.apply_all", lang))
        self.hw_effects_group.set_title(t("led.hw_effects_group", lang))
        self.hw_effects_group.set_description(t("led.hw_effects_group_desc", lang))
        self.hw_effect_combo.set_title(t("led.hw_effect", lang))
        self.hw_effect_combo.set_subtitle(t("led.hw_effect_sub", lang))
        self.hw_zone_combo.set_title(t("led.hw_zone", lang))
        self.hw_zone_combo.set_subtitle(t("led.hw_zone_sub", lang))
        if hasattr(self, "hw_color_b_row"):
            self.hw_color_b_row.set_title(t("led.hw_color_b", lang))
            self.hw_color_b_row.set_subtitle(t("led.hw_color_b_sub", lang))
        self.hw_tempo_combo.set_title(t("led.hw_tempo", lang))
        self.hw_tempo_combo.set_subtitle(t("led.hw_tempo_sub", lang))
        self.hw_apply_row.set_title(t("led.hw_apply_title", lang))
        self.hw_apply_row.set_subtitle(t("led.hw_apply_sub", lang))
        self.speed_row.set_title(t("led.anim_speed", lang))
        self.speed_row.set_subtitle(t("led.anim_speed_sub", lang))
        self.direction_combo.set_title(t("led.anim_direction", lang))
        self.direction_combo.set_subtitle(t("led.anim_direction_sub", lang))
        if hasattr(self, "anim_switch_row"):
            self.anim_switch_row.set_title(t("led.anim_sim_title", lang))
            self.anim_switch_row.set_subtitle(t("led.anim_sim_sub", lang))
        if hasattr(self, "stream_row"):
            self.stream_row.set_title(t("led.live_stream_title", lang))
            self.stream_row.set_subtitle(t("led.live_stream_sub", lang))
        self.advanced_group.set_title(t("led.advanced_options", lang))
        self.advanced_group.set_description(t("led.advanced_options_desc", lang))
        self.sync_row.set_title(t("led.sync_profile_title", lang))
        self.sync_row.set_subtitle(t("led.sync_profile_sub", lang))
        self.draft_expander.set_title(t("led.draft_mgmt_title", lang))
        self.draft_expander.set_subtitle(t("led.draft_mgmt_sub", lang))
        self.name_row.set_title(t("led.draft_name", lang))
        if hasattr(self, "draft_name"):
            if self.draft_name.get_text() in ("Thiết kế của tôi", "My Custom Draft"):
                self.draft_name.set_text(t("led.draft_name_default", lang))
            self.draft_name.update_property(
                [Gtk.AccessibleProperty.LABEL],
                [t("led.draft_name_acc", lang)],
            )
        self.draft_actions_row.set_title(t("led.draft_actions", lang))
        self.draft_actions_row.set_subtitle(t("led.draft_actions_sub", lang))
        self.load_button.set_label(t("led.load_saved", lang))
        self.load_button.set_tooltip_text(t("led.load_saved_tooltip", lang))
        self.save_button.set_label(t("led.save_draft", lang))
        self.save_button.set_tooltip_text(t("led.save_draft_tooltip", lang))
        self.draft_status_row.set_title(t("led.storage_status", lang))
        if hasattr(self, "ram_hex_expander"):
            self.ram_hex_expander.set_title(t("led.ram_hex_title", lang))
            self.ram_hex_expander.set_subtitle(t("led.ram_hex_sub", lang))
            self.ram_hex_copy_button.set_label(t("led.ram_hex_copy", lang))
            self.ram_hex_view.update_property(
                [Gtk.AccessibleProperty.LABEL], [t("led.ram_hex_title", lang)])
            self._refresh_ram_hex_view()
        self.reset_row.set_title(t("led.factory_reset", lang))
        self.reset_row.set_subtitle(t("led.factory_reset_sub", lang))
        self.reset_button.set_label(t("led.reset_button", lang))
        self.reset_button.set_tooltip_text(t("led.reset_button_tooltip", lang))

        # Status labels translation
        if hasattr(self, "hardware_status"):
            self.hardware_status.set_text(t_message(self.hardware_status.get_text(), lang))
        if hasattr(self, "hw_effect_status"):
            self.hw_effect_status.set_text(t_message(self.hw_effect_status.get_text(), lang))
        if hasattr(self, "anim_status"):
            self.anim_status.set_text(t_message(self.anim_status.get_text(), lang))
        if hasattr(self, "draft_status"):
            self.draft_status.set_text(t_message(self.draft_status.get_text(), lang))
        if hasattr(self, "sync_status"):
            self.sync_status.set_text(t_message(self.sync_status.get_text(), lang))
        if hasattr(self, "selection_label"):
            count = len(self.selected)
            if not is_vi:
                self.selection_label.set_text(f"{count} {'parts' if count != 1 else 'part'} selected")
            else:
                self.selection_label.set_text(f"Đang chọn {count} phần")

        self._sync_region_effects_ui()

    def select_region(self):
        keys = set(self._region_keys())
        for key, button in self.zone_buttons.items():
            button.set_active(key in keys)

    def _zone_changed(self, button, key):
        if button.get_active():
            self.selected.add(key)
        else:
            self.selected.discard(key)
        if hasattr(self, "selection_label"):
            count = len(self.selected)
            if getattr(self, "current_language", "vi") == "en":
                self.selection_label.set_text(f"{count} {'parts' if count != 1 else 'part'} selected")
            else:
                self.selection_label.set_text(f"Đang chọn {count} phần")

    def _color_changed(self, *_):
        if self._syncing_editor:
            return
        value = self.hex_entry.get_text()
        valid = re.fullmatch(r"#[0-9a-fA-F]{6}", value) is not None
        (self.hex_entry.remove_css_class if valid else self.hex_entry.add_css_class)("error")
        if not valid:
            return
        for key in self.selected:
            self.colors[key] = (value.upper(), int(self.brightness.get_value()))
        if hasattr(self, "effect_combo") and self.effect_combo.get_selected() >= len(DYNAMIC_EFFECTS):
            syncing = self._syncing_editor
            self._syncing_editor = True
            try:
                self.effect_combo.set_selected(0)
            finally:
                self._syncing_editor = syncing
        self._refresh_css()
        if self.selected:
            self._mark_draft_edited()

    def _swatch_clicked(self, _button, color):
        self.hex_entry.set_text(color)
        self._color_changed()  # Same swatch must also apply to a new selection.
        self._auto_apply_if_enabled()

    def _mark_draft_edited(self, *_):
        if not self._syncing_editor and hasattr(self, "draft_status"):
            self.draft_status.set_text(self._t("Có thay đổi chưa lưu vào hồ sơ"))

    def _save_draft(self, *_):
        if self.hex_entry.has_css_class("error"):
            self.draft_status.set_text(self._t("Hãy sửa màu HEX không hợp lệ trước khi lưu."))
            return
        try:
            self.draft_store.save(
                self.draft_name.get_text(),
                self.colors,
                effect=self._anim_effect_idx,
                speed=self._anim_speed,
                direction=self._anim_direction_idx,
            )
        except (OSError, ValueError, UnicodeError) as exc:
            self.draft_status.set_text(self._t(f"Không lưu được bản nháp: {exc}"))
            return
        self.draft_status.set_text(self._t("Đã lưu cấu hình ánh sáng vào máy"))

    def _load_draft(self, *_):
        try:
            record = self.draft_store.load(self.colors)
        except (OSError, ValueError, UnicodeError) as exc:
            self.draft_status.set_text(self._t(f"Không mở được bản nháp: {exc}"))
            return
        self._stop_animation_silently()
        if hasattr(self.led_client, "clear_chassis_effects"):
            self.led_client.clear_chassis_effects("all")
        colors = record.colors if hasattr(record, "colors") else record[1]
        name = record.name if hasattr(record, "name") else record[0]
        effect = getattr(record, "effect", 0)
        speed = getattr(record, "speed", 1.0)
        direction = getattr(record, "direction", 0)
        self.colors = colors
        self._anim_effect_idx = effect
        self._anim_speed = speed
        self._anim_direction_idx = direction
        for reg in self.region_effects:
            self.region_effects[reg]["effect"] = effect
            self.region_effects[reg]["speed"] = speed
            self.region_effects[reg]["direction"] = direction
        self._syncing_editor = True
        try:
            self.draft_name.set_text(name)
            color, brightness = colors[next(iter(sorted(self.selected or colors)))]
            self.hex_entry.set_text(color)
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(brightness)
            if hasattr(self, "speed_scale"):
                self.speed_scale.set_value(speed)
            if hasattr(self, "direction_combo"):
                self.direction_combo.set_selected(direction)
            if hasattr(self, "effect_combo"):
                self.effect_combo.set_selected(effect)
            if hasattr(self, "anim_switch"):
                self.anim_switch.set_active(effect != 0)
        finally:
            self._syncing_editor = False
        self._sync_color_controls_visibility()
        self._refresh_css()
        if effect != 0:
            self._start_animation()
        self.draft_status.set_text(self._t("Đã mở cấu hình ánh sáng đã lưu"))

    def capture_lighting_state(self) -> dict:
        return {
            "colors": dict(self.colors),
            "region_effects": {reg: dict(cfg) for reg, cfg in self.region_effects.items()},
            "effect_combo_idx": self.effect_combo.get_selected() if hasattr(self, "effect_combo") else 0,
        }

    def restore_lighting_state(self, saved: dict) -> None:
        if not isinstance(saved, dict) or not saved.get("colors"):
            return
        syncing = self._syncing_editor
        self._syncing_editor = True
        try:
            self._stop_animation()
            for key, value in saved["colors"].items():
                if key in self.colors:
                    self.colors[key] = value
            saved_effects = saved.get("region_effects") or {}
            for reg, cfg in self.region_effects.items():
                if reg in saved_effects:
                    cfg.update(saved_effects[reg])
            active_cfg = self.region_effects.get(self.region, {"effect": 0, "speed": 1.0, "direction": 0})
            self._anim_effect_idx = active_cfg["effect"]
            self._anim_speed = active_cfg["speed"]
            self._anim_direction_idx = active_cfg["direction"]
            if hasattr(self, "speed_scale"):
                self.speed_scale.set_value(self._anim_speed)
            if hasattr(self, "direction_combo"):
                self.direction_combo.set_selected(self._anim_direction_idx)
            if hasattr(self, "effect_combo"):
                saved_combo = saved.get("effect_combo_idx", self._anim_effect_idx)
                self.effect_combo.set_selected(
                    int(saved_combo) if 0 <= int(saved_combo) < self.effect_model.get_n_items() else self._anim_effect_idx
                )
            has_any_anim = any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values())
            if hasattr(self, "anim_switch"):
                self.anim_switch.set_active(has_any_anim)
            sample_key = next(iter(sorted(self.selected or self.colors)))
            color, brightness = self.colors[sample_key]
            self.hex_entry.set_text(color)
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(brightness)
        finally:
            self._syncing_editor = syncing
        self._sync_color_controls_visibility()
        self._refresh_css()
        if any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values()):
            self._start_animation()
        self._auto_apply_if_enabled(all_zones=True)

    def _blackout_all(self, *_):
        syncing = self._syncing_editor
        self._syncing_editor = True
        try:
            self._stop_animation()
            if hasattr(self.led_client, "clear_chassis_effects"):
                self.led_client.clear_chassis_effects("all")
            self._anim_effect_idx = 0
            for reg in self.region_effects:
                self.region_effects[reg]["effect"] = 0
                self.region_effects[reg]["speed"] = 1.0
                self.region_effects[reg]["direction"] = 0
            if hasattr(self, "effect_combo"):
                self.effect_combo.set_selected(len(DYNAMIC_EFFECTS) + len(QUICK_COLOR_PRESETS) - 1)
            if hasattr(self, "anim_switch"):
                self.anim_switch.set_active(False)
            for key in self.colors:
                self.colors[key] = ("#000000", 0)
            self.hex_entry.set_text("#000000")
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(0)
        finally:
            self._syncing_editor = syncing
        self._sync_color_controls_visibility()
        self._refresh_css()
        self._mark_draft_edited()
        self._auto_apply_if_enabled(all_zones=True)

    def _profile_sync_toggled(self, switch, _param):
        if switch.get_active():
            self.sync_status.set_text(self._t("Đang bật đồng bộ · Sẽ tự chuyển màu khi đổi Profile"))
        else:
            self.sync_status.set_text(self._t("Chế độ đồng bộ: Tắt · Giữ nguyên thiết kế tùy chỉnh"))

    def apply_profile_lighting(self, profile: str):
        if not hasattr(self, "sync_switch") or not self.sync_switch.get_active():
            return
        key = profile.lower().replace("-", "_") if profile else "balanced"
        if key in ("gmode", "full_speed"):
            key = "performance"
        preset = PROFILE_LIGHTING_PRESETS.get(key)
        if not preset:
            return
        self._stop_animation_silently()
        if hasattr(self.led_client, "clear_chassis_effects"):
            self.led_client.clear_chassis_effects("all")
        for zone in self.colors:
            self.colors[zone] = (preset["color"], preset["brightness"])
        self._syncing_editor = True
        self._anim_effect_idx = preset["effect"]
        self._anim_speed = preset["speed"]
        self._anim_direction_idx = preset["direction"]
        for reg in self.region_effects:
            self.region_effects[reg]["effect"] = preset["effect"]
            self.region_effects[reg]["speed"] = preset["speed"]
            self.region_effects[reg]["direction"] = preset["direction"]
        try:
            self.hex_entry.set_text(preset["color"])
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(preset["brightness"])
            if hasattr(self, "speed_scale"):
                self.speed_scale.set_value(preset["speed"])
            if hasattr(self, "direction_combo"):
                self.direction_combo.set_selected(preset["direction"])
            if hasattr(self, "effect_combo"):
                self.effect_combo.set_selected(preset["effect"])
            if hasattr(self, "anim_switch"):
                self.anim_switch.set_active(preset["effect"] != 0)
        finally:
            self._syncing_editor = False
        self._sync_color_controls_visibility()
        self._refresh_css()
        if preset["effect"] != 0:
            self._start_animation()
        if hasattr(self, "sync_status"):
            pname = self._t(preset["name"])
            self.sync_status.set_text(self._t(f"Đang đồng bộ theo hồ sơ: {pname} · AlienFX"))
        self._auto_apply_if_enabled(all_zones=True)

    def _init_spatial_coordinates(self):
        self._key_positions, self._stadium_positions = build_spatial_coordinates(KEYBOARD_ROWS)

    def _apply_color_preset(self, preset_index: int) -> None:
        if not 0 <= preset_index < len(QUICK_COLOR_PRESETS):
            return
        _name, (hex_code, bri) = QUICK_COLOR_PRESETS[preset_index]
        self._stop_animation_silently()
        if hasattr(self.led_client, "clear_chassis_effects"):
            self.led_client.clear_chassis_effects("all")
        for key in self.colors:
            self.colors[key] = ("#000000", 0) if hex_code == "#000000" else (hex_code, bri)
        syncing = self._syncing_editor
        self._syncing_editor = True
        self._anim_effect_idx = 0
        for reg in self.region_effects:
            self.region_effects[reg]["effect"] = 0
        try:
            self.hex_entry.set_text(hex_code)
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(bri)
            if hasattr(self, "anim_switch"):
                self.anim_switch.set_active(False)
        finally:
            self._syncing_editor = syncing
        self._sync_color_controls_visibility()
        self._refresh_css()
        self._mark_draft_edited()
        self._auto_apply_if_enabled(all_zones=True)

    def _effect_mode_changed(self, combo, _param):
        if self._syncing_editor:
            return
        idx = combo.get_selected()
        if idx >= len(DYNAMIC_EFFECTS):
            self._apply_color_preset(idx - len(DYNAMIC_EFFECTS))
            return
        self._anim_effect_idx = idx

        if self.region == "all":
            for reg in self.region_effects:
                self.region_effects[reg]["effect"] = idx
                self.region_effects[reg]["speed"] = self._anim_speed
                self.region_effects[reg]["direction"] = self._anim_direction_idx
        else:
            self.region_effects[self.region]["effect"] = idx
            self.region_effects[self.region]["speed"] = self._anim_speed
            self.region_effects[self.region]["direction"] = self._anim_direction_idx
            self.region_effects["all"]["effect"] = 0

        has_any_anim = any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values())
        if not has_any_anim and idx == 0:
            if hasattr(self, "anim_switch") and self.anim_switch.get_active():
                self.anim_switch.set_active(False)
            self._stop_animation()
        else:
            if hasattr(self, "anim_switch") and not self.anim_switch.get_active():
                self.anim_switch.set_active(True)
            self._start_animation()

        if self.region == "all" and hasattr(self, "hw_effect_combo"):
            if idx == 2:    # Breathing
                self.hw_effect_combo.set_selected(0)
            elif idx == 1:  # Rainbow Wave
                self.hw_effect_combo.set_selected(4)
            elif idx == 3:  # Spectrum Cycle
                self.hw_effect_combo.set_selected(2)
            elif idx == 4:  # Knight Rider -> Pulse
                self.hw_effect_combo.set_selected(3)
        if hasattr(self, "effect_button"):
            self._sync_hardware_control()
        self._sync_color_controls_visibility()
        if not self._syncing_editor:
            self._auto_apply_if_enabled(all_zones=(self.region == "all"))

    def _hw_effect_changed(self, combo, _param):
        idx = combo.get_selected()
        if hasattr(self, "hw_color_b_row"):
            self.hw_color_b_row.set_visible(idx == 1)
        if not self._syncing_editor and hasattr(self, "hw_zone_configs"):
            self.hw_zone_configs[self._current_hw_zone_key()]["effect"] = idx
        self._sync_color_controls_visibility()
        self._sync_hardware_control()

    def _hw_zone_changed(self, combo, _param):
        if not self._syncing_editor:
            self._sync_hw_zone_controls()
        self._sync_region_effects_ui()
        self._sync_hardware_control()

    def _hw_tempo_changed(self, combo, _param):
        if not self._syncing_editor and hasattr(self, "hw_zone_configs"):
            self.hw_zone_configs[self._current_hw_zone_key()]["tempo"] = combo.get_selected()
        self._sync_hardware_control()

    def _hw_color_b_changed(self, entry):
        text = entry.get_text().strip()
        if re.fullmatch(r"#[0-9a-fA-F]{6}", text):
            entry.remove_css_class("error")
            if not self._syncing_editor and hasattr(self, "hw_zone_configs"):
                self.hw_zone_configs[self._current_hw_zone_key()]["color_b"] = text.upper()
        else:
            entry.add_css_class("error")

    def _anim_speed_changed(self, scale):
        if self._syncing_editor:
            return
        val = scale.get_value()
        self._anim_speed = val
        if self.region == "all":
            for reg in self.region_effects:
                self.region_effects[reg]["speed"] = val
        else:
            self.region_effects[self.region]["speed"] = val

    def _anim_direction_changed(self, combo, _param):
        if self._syncing_editor:
            return
        idx = combo.get_selected()
        self._anim_direction_idx = idx
        if self.region == "all":
            for reg in self.region_effects:
                self.region_effects[reg]["direction"] = idx
        else:
            self.region_effects[self.region]["direction"] = idx

    def _anim_switch_toggled(self, switch, _param):
        if switch.get_active():
            if self._anim_effect_idx == 0:
                self.effect_combo.set_selected(1)
            else:
                self._start_animation()
        else:
            if hasattr(self, "stream_switch") and self.stream_switch.get_active():
                self.stream_switch.set_active(False)
            self._stop_animation()
            if self._anim_effect_idx != 0:
                self.effect_combo.set_selected(0)

    def _stop_streams(self):
        if hasattr(self.led_client, "stop_keyboard_stream"):
            self.led_client.stop_keyboard_stream()
        if hasattr(self.led_client, "stop_chassis_stream"):
            self.led_client.stop_chassis_stream()
        self._last_streamed_kb_colors = None
        self._last_streamed_ch_colors = None
        self._stream_target = None

    def _disable_stream_silently(self):
        if not hasattr(self, "stream_switch") or not self.stream_switch.get_active():
            return
        syncing = self._syncing_editor
        self._syncing_editor = True
        try:
            self.stream_switch.set_active(False)
        finally:
            self._syncing_editor = syncing

    def _stop_animation_silently(self):
        syncing = self._syncing_editor
        self._syncing_editor = True
        try:
            self._stop_animation()
        finally:
            self._syncing_editor = syncing

    def _stream_switch_toggled(self, switch, _param):
        if switch.get_active():
            if not self.anim_switch.get_active():
                self.anim_switch.set_active(True)
            if self._anim_effect_idx == 0:
                self.effect_combo.set_selected(1)
            target = self.region
            can_kb = target in ("all", "keyboard") and hasattr(self.led_client, "start_keyboard_stream") and self.led_client.start_keyboard_stream()
            can_ch = target in ("power", "lid", "stadium") or (target == "all" and can_kb)
            can_ch = can_ch and hasattr(self.led_client, "start_chassis_stream") and self.led_client.start_chassis_stream()
            if (can_kb if target == "keyboard" else can_kb and can_ch if target == "all" else can_ch):
                self._stream_target = target
                if hasattr(self, "anim_status"):
                    eff_name = self.effect_model.get_string(self._anim_effect_idx)
                    lbl = self._region_label()
                    is_en = getattr(self, "current_language", "vi") == "en"
                    if is_en:
                        self.anim_status.set_text(f"Connecting ({lbl}): {eff_name}")
                    else:
                        self.anim_status.set_text(f"Đang kết nối ({lbl}): {eff_name}")
            else:
                self._disable_stream_silently()
                if hasattr(self, "anim_status"):
                    self.anim_status.set_text(self._t("Không thể mở phiên truyền phát đèn."))
        else:
            self._stop_streams()
            if hasattr(self, "anim_status"):
                eff_name = self.effect_model.get_string(self._anim_effect_idx)
                lbl = self._region_label()
                is_en = getattr(self, "current_language", "vi") == "en"
                if is_en:
                    self.anim_status.set_text(f"Running simulation ({lbl}): {eff_name} (30 FPS)")
                else:
                    self.anim_status.set_text(f"Đang chạy mô phỏng ({lbl}): {eff_name} (30 FPS)")
            if not self._syncing_editor:
                self._auto_apply_if_enabled(all_zones=True)

    def _start_animation(self):
        if self._anim_timer_id is not None:
            return
        self._last_tick_time = time.monotonic()
        self._anim_timer_id = GLib.timeout_add(33, self._animation_tick)
        if hasattr(self, "anim_status"):
            eff_name = self.effect_model.get_string(self._anim_effect_idx)
            lbl = self._region_label()
            streaming = hasattr(self, "stream_switch") and self.stream_switch.get_active()
            is_en = getattr(self, "current_language", "vi") == "en"
            if streaming:
                prefix = "Connecting" if is_en else "Đang kết nối"
            else:
                prefix = "Running simulation" if is_en else "Đang chạy mô phỏng"
            self.anim_status.set_text(f"{prefix} ({lbl}): {eff_name} (30 FPS)")

    def _resume_animation(self):
        has_anim = (self._anim_effect_idx != 0 or
                    any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values()))
        if (hasattr(self, "anim_switch") and self.anim_switch.get_active() and has_anim):
            self._start_animation()

    def _stop_animation(self):
        if hasattr(self, "stream_switch") and self.stream_switch.get_active():
            self.stream_switch.set_active(False)
        self._stop_streams()
        if self._anim_timer_id is not None:
            GLib.source_remove(self._anim_timer_id)
            self._anim_timer_id = None
        self._refresh_css()
        if hasattr(self, "anim_status"):
            self.anim_status.set_text(self._t("Mô phỏng dừng · Đang hiển thị màu tĩnh"))

    def _animation_tick(self):
        now = time.monotonic()
        delta = now - (self._last_tick_time or now)
        self._last_tick_time = now
        self._anim_time += delta

        has_any_anim = (self._anim_effect_idx > 0 or
                        any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values()))
        if not has_any_anim:
            self._stop_animation()
            return GLib.SOURCE_REMOVE

        base_hex = self.hex_entry.get_text() if not self.hex_entry.has_css_class("error") else "#8D8BFF"
        frame_colors = self._compute_anim_frame(
            t=self._anim_time, base_colors=self.colors, base_hex=base_hex
        )
        if self.get_mapped():
            self._refresh_css(frame_colors)

        if hasattr(self, "stream_switch") and self.stream_switch.get_active():
            target = self._stream_target or self.region
            status = self.led_client.stream_status(target)
            if status == "failed":
                self._stop_streams()
                self._disable_stream_silently()
                self.anim_status.set_text(self._t("Không thể mở phiên truyền phát đèn."))
                return GLib.SOURCE_CONTINUE
            if status != "ready":
                return GLib.SOURCE_CONTINUE
            stream_eff = self.region_effects.get(target, {}).get("effect", self._anim_effect_idx)
            eff_name = self.effect_model.get_string(stream_eff)
            prefix = "Live streaming" if getattr(self, "current_language", "vi") == "en" else "Đang truyền phát trực tiếp"
            self.anim_status.set_text(f"{prefix} ({self._region_label(target)}): {eff_name} (30 FPS)")
            kb_colors = self._babc_colors_from_frame(frame_colors)
            ch_colors = self._chassis_colors_from_frame(frame_colors)
            if target == "power":
                ch_colors = ch_colors[:1]
            elif target == "lid":
                ch_colors = ch_colors[1:2]
            elif target == "stadium":
                ch_colors = ch_colors[2:]

            kb_anim = (self.region_effects.get("all", {}).get("effect", 0) > 0 or
                       self.region_effects.get("keyboard", {}).get("effect", 0) > 0)
            ch_anim = (self.region_effects.get("all", {}).get("effect", 0) > 0 or
                       any(self.region_effects.get(r, {}).get("effect", 0) > 0 for r in ("power", "lid", "stadium")))

            if target in ("all", "keyboard") and hasattr(self.led_client, "send_keyboard_stream_frame"):
                if kb_anim or kb_colors != self._last_streamed_kb_colors:
                    if self.led_client.send_keyboard_stream_frame(kb_colors):
                        self._last_streamed_kb_colors = kb_colors
                    else:
                        self._disable_stream_silently()
                        self.anim_status.set_text(self._t("Không thể gửi frame bàn phím; đã dừng truyền phát."))
                        return GLib.SOURCE_CONTINUE

            if target in ("all", "power", "lid", "stadium") and hasattr(self.led_client, "send_chassis_stream_frame"):
                if ch_anim or ch_colors != self._last_streamed_ch_colors:
                    if self.led_client.send_chassis_stream_frame(ch_colors):
                        self._last_streamed_ch_colors = ch_colors
                    else:
                        self._disable_stream_silently()
                        self.anim_status.set_text(self._t("Không thể gửi frame khung máy; đã dừng truyền phát."))
                        return GLib.SOURCE_CONTINUE

        return GLib.SOURCE_CONTINUE

    def _babc_colors_from_frame(self, frame_colors):
        def rgb(key):
            color, bri = frame_colors.get(key, ("#000000", 0))
            scale = bri / 100.0
            return [
                round(int(color[1:3], 16) * scale),
                round(int(color[3:5], 16) * scale),
                round(int(color[5:7], 16) * scale),
            ]
        return [[led_id, *rgb(f"key-{row}-{index}")]
                for row, ids in enumerate(BABC_KEY_IDS)
                for index, led_id in enumerate(ids) if led_id is not None]

    def _chassis_colors_from_frame(self, frame_colors):
        def rgb(key):
            color, bri = frame_colors.get(key, ("#000000", 0))
            scale = bri / 100.0
            return [
                round(int(color[1:3], 16) * scale),
                round(int(color[3:5], 16) * scale),
                round(int(color[5:7], 16) * scale),
            ]
        ch_colors = [[0, *rgb("power")], [1, *rgb("lid")]]
        ch_colors.extend([zone, *rgb(f"stadium-{zone}")] for zone in range(10, 20))
        return ch_colors

    def _compute_anim_frame(
        self,
        effect_idx=None,
        t=0.0,
        speed=1.0,
        direction_idx=0,
        base_colors=None,
        base_hex="#8D8BFF",
        region=None,
    ):
        return compute_anim_frame(
            list(self.zone_buttons.keys()),
            self._key_positions,
            self._stadium_positions,
            self.region_effects,
            base_colors if base_colors is not None else self.colors,
            active_region=self.region,
            effect_idx=effect_idx,
            t=t,
            speed=speed,
            direction_idx=direction_idx,
            base_hex=base_hex,
            region=region,
        )

    def _refresh_css(self, override_colors=None):
        colors = override_colors if override_colors is not None else self.colors
        snapshot = tuple(colors.items())
        if getattr(self, "_last_css_snapshot", None) != snapshot:
            rules = [STATIC_FULL_CSS]
            for key, (color, brightness) in snapshot:
                if key == "stadium-17":
                    rules.append(
                        f".led-stadium-17 {{"
                        f"background: transparent;"
                        f"border-left: 7px solid alpha({color}, {brightness / 100 * .92});"
                        f"border-top: 7px solid alpha({color}, {brightness / 100 * .92});"
                        f"border-bottom: 7px solid alpha({color}, {brightness / 100 * .92});"
                        f"border-right: none;"
                        f"outline: none; box-shadow: none;"
                        f"min-width: 61px; min-height: 0; padding: 0;"
                        f"}}"
                    )
                elif key == "stadium-12":
                    rules.append(
                        f".led-stadium-12 {{"
                        f"background: transparent;"
                        f"border-right: 7px solid alpha({color}, {brightness / 100 * .92});"
                        f"border-top: 7px solid alpha({color}, {brightness / 100 * .92});"
                        f"border-bottom: 7px solid alpha({color}, {brightness / 100 * .92});"
                        f"border-left: none;"
                        f"outline: none; box-shadow: none;"
                        f"min-width: 61px; min-height: 0; padding: 0;"
                        f"}}"
                    )
                elif key.startswith("stadium-"):
                    rules.append(
                        f".led-{key} {{"
                        f"background: alpha({color}, {brightness / 100 * .92});"
                        f"border-top: 1.5px solid transparent;"
                        f"border-bottom: 1.5px solid transparent;"
                        f"min-width: 0; min-height: 0; padding: 0;"
                        f"}}"
                    )
                elif key == "lid":
                    rules.append(
                        f".led-lid {{background: alpha({color}, .10); border: 1px solid alpha({color}, .25);"
                        f"box-shadow: 0 0 18px alpha({color}, {brightness / 100 * .75});}}"
                    )
                elif key == "power":
                    rules.append(
                        f".led-power {{background: #0c0e14; border: 1.5px solid alpha({color}, .7);"
                        f"box-shadow: 0 0 14px alpha({color}, {brightness / 100 * .85}); min-width: 34px; min-height: 34px; padding: 2px;}}"
                    )
                else:
                    rules.append(
                        f".led-{key} {{background: alpha({color}, {brightness / 100 * .65});"
                        f"border: 1px solid alpha({color}, .6); color: @window_fg_color; padding: 4px 0; min-width: 0; min-height: 22px;}}"
                    )
            css_data = "\n".join(rules)
            if hasattr(self.provider, "load_from_string"):
                self.provider.load_from_string(css_data)
            else:
                self.provider.load_from_data(css_data.encode())
            self._last_css_snapshot = snapshot
        if hasattr(self, "logo_preview"):
            self._refresh_alien_logo(override_colors)
        if hasattr(self, "power_preview"):
            self._refresh_power_logo(override_colors)
        if override_colors is None and getattr(self, "_last_applied_state", None) is None:
            self._refresh_ram_hex_view()

    def _reset(self, *_):
        syncing = self._syncing_editor
        self._syncing_editor = True
        try:
            self._stop_animation()
            if hasattr(self.led_client, "clear_chassis_effects"):
                self.led_client.clear_chassis_effects("all")
            self._anim_effect_idx = 0
            for reg in self.region_effects:
                self.region_effects[reg]["effect"] = 0
                self.region_effects[reg]["speed"] = 1.0
                self.region_effects[reg]["direction"] = 0
            if hasattr(self, "hw_zone_configs"):
                for zcfg in self.hw_zone_configs.values():
                    zcfg["effect"] = 0
                    zcfg["tempo"] = 0
                    zcfg["color_b"] = "#00E5D0"
            if hasattr(self, "effect_combo"):
                self.effect_combo.set_selected(0)
            if hasattr(self, "hw_effect_combo"):
                self.hw_effect_combo.set_selected(0)
            if hasattr(self, "hw_tempo_combo"):
                self.hw_tempo_combo.set_selected(0)
            if hasattr(self, "hw_color_b_entry"):
                self.hw_color_b_entry.set_text("#00E5D0")
                self.hw_color_b_entry.remove_css_class("error")
            if hasattr(self, "anim_switch"):
                self.anim_switch.set_active(False)
            self._last_lid_cache = None
            self._last_power_cache = None
            for key in self.colors:
                self.colors[key] = ("#8D8BFF", 80)
            self.hex_entry.set_text("#8D8BFF")
            self.brightness.set_value(80)
        finally:
            self._syncing_editor = syncing
        self._sync_color_controls_visibility()
        self._refresh_css()
        self._mark_draft_edited()

    def close(self):
        self._stop_animation_silently()
        self.led_client.close()
        self.applied_store.release_write()
