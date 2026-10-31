"""Lighting design plus explicit, guarded one-frame hardware apply."""
from __future__ import annotations

import colorsys
import math
import re
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from .i18n import t, t_message
from .led_control import LedControlClient
from .led_draft import LedDraftStore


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
    ("Bàn phím (Mặt trước - Toàn bộ 84 phím)", "keyboard"),
)

HARDWARE_ZONES_EN = (
    ("Alien Logo (Rear Lid - Zone 1)", 1),
    ("Power Button (Front Deck - Zone 0)", 0),
    ("Stadium Ring (Rear - 10 LEDs)", "stadium"),
    ("Keyboard (Front Deck - All 84 Keys)", "keyboard"),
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


def hsv_to_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return f"#{round(r * 255):02X}{round(g * 255):02X}{round(b * 255):02X}"


def lfx_wheel(pos: int) -> tuple[int, int, int]:
    """LightFX 256-step RGB color wheel from AlienFX SDK. Returns (r, g, b) in 0..255."""
    pos = int(pos) & 255
    if pos < 85:
        return (pos * 3, 255 - pos * 3, 0)
    elif pos < 170:
        p = pos - 85
        return (255 - p * 3, 0, p * 3)
    else:
        p = pos - 170
        return (0, p * 3, 255 - p * 3)


SWATCH_COLORS = ("#8D8BFF", "#62A0EA", "#57E389", "#FFAD66", "#FF647C", "#FFFFFF", "#00E5D0", "#000000")

STATIC_BASE_RULES = (
    ".led-zone:checked {outline: 2px solid @accent_color; outline-offset: 1px;}",
    ".led-zone:focus-visible {outline: 3px solid @window_fg_color;}",
    ".led-key {font-size: 10px; border-radius: 5px;}",
    ".led-rear-preview {padding: 8px;}",
    ".led-rear-lid-panel {background: linear-gradient(180deg, #f2f4f7 0%, #e2e5e9 60%, #d6dade 100%); border: 1px solid rgba(0, 0, 0, 0.16); border-bottom: 2px solid rgba(0, 0, 0, 0.28); border-radius: 14px 14px 0 0; box-shadow: 0 4px 14px rgba(0, 0, 0, 0.16);}",
    ".led-rear-deck {background: #0c0e14; border-radius: 23px; padding: 0; border: 1px solid rgba(255, 255, 255, 0.08); box-shadow: inset 0 2px 6px rgba(0, 0, 0, 0.7);}",
    ".led-stadium-segment {font-size: 0; border: none; min-width: 0; min-height: 0; padding: 0; border-radius: 0; margin: 0; background: rgba(255, 255, 255, 0.12); transition: all 120ms ease;}",
    ".led-stadium-segment:hover {background: rgba(255, 255, 255, 0.35);}",
    ".led-stadium-segment:checked {outline: none; border-top: 1.5px solid @accent_color; border-bottom: 1.5px solid @accent_color;}",
    ".led-stadium-17 {border-radius: 23px 0 0 23px; min-width: 61px; background: transparent; border-left: 7px solid rgba(255, 255, 255, 0.14); border-top: 7px solid rgba(255, 255, 255, 0.14); border-bottom: 7px solid rgba(255, 255, 255, 0.14); border-right: none; outline: none; box-shadow: none;}",
    ".led-stadium-17:hover {background: transparent; border-left-color: rgba(255, 255, 255, 0.5); border-top-color: rgba(255, 255, 255, 0.5); border-bottom-color: rgba(255, 255, 255, 0.5);}",
    ".led-stadium-17:checked {outline: none; background: transparent; border-left: 7px solid @accent_color; border-top: 7px solid @accent_color; border-bottom: 7px solid @accent_color; border-right: none; box-shadow: none;}",
    ".led-stadium-12 {border-radius: 0 23px 23px 0; min-width: 61px; background: transparent; border-right: 7px solid rgba(255, 255, 255, 0.14); border-top: 7px solid rgba(255, 255, 255, 0.14); border-bottom: 7px solid rgba(255, 255, 255, 0.14); border-left: none; outline: none; box-shadow: none;}",
    ".led-stadium-12:hover {background: transparent; border-right-color: rgba(255, 255, 255, 0.5); border-top-color: rgba(255, 255, 255, 0.5); border-bottom-color: rgba(255, 255, 255, 0.5);}",
    ".led-stadium-12:checked {outline: none; background: transparent; border-right: 7px solid @accent_color; border-top: 7px solid @accent_color; border-bottom: 7px solid @accent_color; border-left: none; box-shadow: none;}",
    ".led-lid {border-radius: 999px; min-width: 54px; min-height: 54px; padding: 2px; border: 1px solid transparent; background: transparent;}",
    ".led-chassis-deck {background: #0c0e14; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 14px; padding: 12px; box-shadow: inset 0 2px 10px rgba(0, 0, 0, 0.7);}",
    ".led-touchpad {background: linear-gradient(180deg, #181b24 0%, #0e1017 100%); border: 1.5px solid rgba(255, 255, 255, 0.12); border-radius: 8px; box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.7), 0 2px 8px rgba(0, 0, 0, 0.3); margin-top: 8px; margin-bottom: 4px;}",
    ".led-power {border-radius: 999px; min-width: 34px; min-height: 34px; padding: 2px; background: #0c0e14; border: 1.5px solid rgba(255, 255, 255, 0.16); box-shadow: 0 2px 6px rgba(0, 0, 0, 0.7);}",
    ".led-power:hover {border-color: rgba(255, 255, 255, 0.4);}",
    ".led-power:checked {outline: 2px solid @accent_color; outline-offset: 2px;}",
    ".led-sublegend {font-size: 7px; opacity: 0.75; font-weight: bold; margin-top: -1px;}",
    ".led-badge {font-size: 8px; opacity: 0.8; font-weight: bold;}",
)
STATIC_FULL_CSS = "\n".join(
    (*STATIC_BASE_RULES, *(f".led-swatch-{c[1:]} {{color: {c}; font-size: 24px;}}" for c in SWATCH_COLORS))
)

QUICK_PRESETS = (
    ("Tùy chỉnh (Custom)", None),
    ("Tím Alienware (Mặc định)", ("#8D8BFF", 80, 0, 1.0, 0)),
    ("Xanh Cyber Cyan", ("#00E5D0", 100, 0, 1.0, 0)),
    ("Đỏ Chiến đấu (Battle Red)", ("#FF0000", 100, 0, 1.0, 0)),
    ("Trắng Tinh khiết (Pure White)", ("#FFFFFF", 80, 0, 1.0, 0)),
    ("Tắt toàn bộ đèn (Stealth Dark)", ("#000000", 0, 0, 1.0, 0)),
    ("Sóng Cầu Vồng (Rainbow Wave)", ("#8D8BFF", 80, 1, 1.0, 0)),
    ("Nhịp thở Tím (Violet Breathing)", ("#8D8BFF", 80, 2, 1.0, 0)),
)

QUICK_PRESETS_EN = (
    ("Custom", None),
    ("Alienware Violet (Default)", ("#8D8BFF", 80, 0, 1.0, 0)),
    ("Cyber Cyan", ("#00E5D0", 100, 0, 1.0, 0)),
    ("Battle Red", ("#FF0000", 100, 0, 1.0, 0)),
    ("Pure White", ("#FFFFFF", 80, 0, 1.0, 0)),
    ("Stealth Dark (Off)", ("#000000", 0, 0, 1.0, 0)),
    ("Rainbow Wave", ("#8D8BFF", 80, 1, 1.0, 0)),
    ("Violet Breathing", ("#8D8BFF", 80, 2, 1.0, 0)),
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


# US ANSI 85-key form, measured in quarter-key units (64 per row).
KEYBOARD_ROWS = (
    tuple((key, 4) for key in ("Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Home End Del").split()),
    tuple((key, 4) for key in "` 1 2 3 4 5 6 7 8 9 0 - =".split()) + (("⌫", 8), ("Mic", 4)),
    (("Tab", 6),) + tuple((key, 4) for key in "Q W E R T Y U I O P [ ]".split()) + (("\\", 6), ("Vol+", 4)),
    (("Caps", 7),) + tuple((key, 4) for key in "A S D F G H J K L ; '".split()) + (("Enter", 9), ("Vol−", 4)),
    (("Shift", 9),) + tuple((key, 4) for key in "Z X C V B N M , . /".split()) + (("Shift", 7), ("↑", 4), ("Mute", 4)),
    (("Ctrl", 5), ("Fn", 4), ("⊞", 4), ("Alt", 4), ("Space", 20),
     ("Alt", 4), ("☰", 4), ("Ctrl", 7), ("←", 4), ("↓", 4), ("→", 4)),
)

# Photo-verified on this 0d62:babc keyboard. Space has no independent LED.
BABC_KEY_IDS = (
    tuple(range(16)),
    (*range(20, 33), 34, 19),
    (40, *range(42, 54), 55, 16),
    (60, *range(62, 73), 74, 18),
    (80, *range(83, 93), 94, 114, 17),
    (100, 101, 103, 104, None, 111, 109, 112, 133, 134, 135),
)

KEYBOARD_GLYPHS = {"Enter": "↵", "←": "◀", "↑": "▲", "↓": "▼", "→": "▶"}
KEYBOARD_ICONS = {"Vol+": "audio-volume-high-symbolic", "Vol−": "audio-volume-low-symbolic",
                  "Mute": "audio-volume-muted-symbolic", "Mic": "microphone-sensitivity-muted-symbolic"}
KEYBOARD_FUNCTIONS = {
    "Esc": ("system-lock-screen-symbolic", "", "Khóa chức năng Fn"),
    "F1": ("speedometer-symbolic", "", "Chế độ tốc độ tối đa"),
    "F2": ("", "A", "Macro A"), "F3": ("", "B", "Macro B"),
    "F4": ("", "C", "Macro C"), "F5": ("", "D", "Macro D"),
    "F6": ("", "E", "Macro E"),
    "F7": ("keyboard-brightness-symbolic", "", "Độ sáng bàn phím"),
    "F8": ("video-display-symbolic", "", "Màn hình ngoài"),
    "F9": ("bluetooth-symbolic", "", "Windows Connect / Bluetooth"),
    "F10": ("display-brightness-symbolic", "−", "Giảm độ sáng màn hình"),
    "F11": ("display-brightness-symbolic", "+", "Tăng độ sáng màn hình"),
    "F12": ("touchpad-disabled-symbolic", "T-PAD", "Bật hoặc tắt touchpad"),
}
KEYBOARD_SUBLEGENDS = {
    "Home": "PRT SCR",
    "End": "PAUSE",
    "Del": "INSERT",
    "↑": "PAGE UP",
    "↓": "PAGE DN",
}

# ID 10 starts top center-right, clockwise to ID 19 top center-left; IDs 12 & 17 form the outer arcs.
# Format: (zone_id, column, row, width, height)
STADIUM_LAYOUT = (
    (10, 3, 0, 1, 1), (11, 4, 0, 1, 1), (12, 5, 0, 1, 3),
    (13, 4, 2, 1, 1), (14, 3, 2, 1, 1), (15, 2, 2, 1, 1),
    (16, 1, 2, 1, 1), (17, 0, 0, 1, 3), (18, 1, 0, 1, 1),
    (19, 2, 0, 1, 1),
)


class LedPage(Gtk.Box):
    def __init__(self, draft_store=None, led_client=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.draft_store = draft_store if draft_store is not None else LedDraftStore()
        self.led_client = led_client if led_client is not None else LedControlClient()
        self._syncing_editor = False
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
        self._last_streamed_kb_colors = None
        self._last_streamed_ch_colors = None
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

        model = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        model.add_css_class("metric-card")
        model.append(self._label("X17 R1  /  ALIENFX HARDWARE", "section-eyebrow"))
        rear = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        rear.add_css_class("led-rear-preview")
        rear.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self.rear_preview = rear
        lid_panel = Gtk.Overlay()
        lid_panel.set_size_request(720, 150)
        lid_panel.set_hexpand(False)
        lid_panel.set_halign(Gtk.Align.CENTER)
        lid_panel.set_valign(Gtk.Align.CENTER)
        lid_background = Gtk.Box()
        lid_background.add_css_class("led-rear-lid-panel")
        lid_background.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        lid_panel.set_child(lid_background)
        mark_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="130" height="85" viewBox="0 0 130 85">'
            '<rect x="6" y="6" width="18" height="72" rx="3" ry="3" fill="none" stroke="rgba(255,255,255,0.72)" stroke-width="2.5" />'
            '<rect x="34" y="6" width="90" height="16" rx="3" ry="3" fill="none" stroke="rgba(255,255,255,0.72)" stroke-width="2.5" />'
            '<polygon points="120,20 96,78 74,78 98,20" fill="none" stroke="rgba(255,255,255,0.72)" stroke-width="2.5" stroke-linejoin="round" />'
            '</svg>'
        )
        mark_tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(mark_svg.encode()))
        mark = Gtk.Picture.new_for_paintable(mark_tex)
        mark.set_halign(Gtk.Align.END)
        mark.set_valign(Gtk.Align.END)
        mark.set_margin_end(24)
        mark.set_margin_bottom(10)
        mark.set_can_target(False)
        mark.set_focusable(False)
        mark.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self.rear_mark = mark
        lid_panel.add_overlay(mark)
        lid = self._zone("lid", "", "Logo Alien · ID 1")
        lid.set_size_request(58, 58)
        lid.set_hexpand(False)
        lid.set_halign(Gtk.Align.CENTER)
        lid.set_valign(Gtk.Align.CENTER)
        logo = Gtk.Picture()
        logo.set_size_request(36, 36)
        logo.set_can_shrink(False)
        logo.set_can_target(False)
        self.logo_preview = logo
        lid.set_child(logo)
        lid_panel.add_overlay(lid)
        rear.append(lid_panel)

        deck = Gtk.Overlay()
        deck.set_size_request(720, 46)
        deck.set_hexpand(False)
        deck.set_halign(Gtk.Align.CENTER)
        deck.set_valign(Gtk.Align.CENTER)
        deck_background = Gtk.Box()
        deck_background.add_css_class("led-rear-deck")
        deck_background.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        deck.set_child(deck_background)
        deck_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="46" viewBox="0 0 720 46">'
            '<defs>'
            '<pattern id="hex" width="10" height="16" patternUnits="userSpaceOnUse">'
            '<polygon points="5,1 9,3 9,8 5,10 1,8 1,3" fill="#0b0d12" stroke="#252a36" stroke-width="0.8"/>'
            '<polygon points="10,9 14,11 14,16 10,18 6,16 6,11" fill="#0b0d12" stroke="#252a36" stroke-width="0.8"/>'
            '<polygon points="0,9 4,11 4,16 0,18 -4,16 -4,11" fill="#0b0d12" stroke="#252a36" stroke-width="0.8"/>'
            '</pattern>'
            '</defs>'
            '<rect x="0" y="0" width="720" height="46" fill="#0c0e14" rx="23"/>'
            '<!-- Left Honeycomb Vents -->'
            '<rect x="18" y="9" width="226" height="28" fill="url(#hex)" rx="4"/>'
            '<!-- Center I/O Ports -->'
            '<g transform="translate(262, 10)">'
            '<circle cx="12" cy="13" r="5.5" fill="#06070a" stroke="#363c4a" stroke-width="1.2"/>'
            '<circle cx="12" cy="13" r="2.2" fill="#1c202a"/>'
            '<rect x="28" y="8" width="15" height="10" rx="3.5" fill="#06070a" stroke="#363c4a" stroke-width="1.2"/>'
            '<rect x="52" y="6" width="18" height="14" rx="2" fill="#06070a" stroke="#363c4a" stroke-width="1.2"/>'
            '<polygon points="56,6 66,6 65,10 57,10" fill="#181c26"/>'
            '<rect x="78" y="8" width="15" height="10" rx="3.5" fill="#06070a" stroke="#363c4a" stroke-width="1.2"/>'
            '<polygon points="102,7 120,7 122,12 119,19 103,19 100,12" fill="#06070a" stroke="#363c4a" stroke-width="1.2"/>'
            '<rect x="130" y="7" width="18" height="12" rx="1.5" fill="#06070a" stroke="#165bbb" stroke-width="1.2"/>'
            '<rect x="134" y="8" width="10" height="4" fill="#165bbb"/>'
            '<rect x="156" y="10" width="14" height="6" rx="1" fill="#06070a" stroke="#363c4a" stroke-width="1"/>'
            '<rect x="178" y="7" width="18" height="12" rx="1.5" fill="#06070a" stroke="#165bbb" stroke-width="1.2"/>'
            '<rect x="182" y="8" width="10" height="4" fill="#165bbb"/>'
            '</g>'
            '<!-- Right Honeycomb Vents -->'
            '<rect x="476" y="9" width="226" height="28" fill="url(#hex)" rx="4"/>'
            '</svg>'
        )
        ports_tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(deck_svg.encode()))
        ports = Gtk.Picture.new_for_paintable(ports_tex)
        ports.set_halign(Gtk.Align.CENTER)
        ports.set_valign(Gtk.Align.CENTER)
        ports.set_can_target(False)
        ports.set_focusable(False)
        ports.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self.rear_ports = ports
        deck.add_overlay(ports)
        stadium = Gtk.Grid(column_spacing=0, row_spacing=0)
        stadium.set_size_request(720, 46)
        stadium.set_halign(Gtk.Align.CENTER)
        stadium.set_valign(Gtk.Align.CENTER)
        self.stadium_grid = stadium
        for item in STADIUM_LAYOUT:
            zone, column, row = item[0], item[1], item[2]
            width = item[3] if len(item) > 3 else 1
            height = item[4] if len(item) > 4 else 1
            segment = self._zone(f"stadium-{zone}", "", f"Stadium ID {zone}")
            segment.add_css_class("led-stadium-segment")
            segment.add_css_class(f"led-stadium-{zone}")
            if column in (1, 2, 3, 4):
                segment.set_hexpand(True)
            else:
                segment.set_hexpand(False)
            if column in (0, 5):
                segment.set_size_request(61, 46)
                self._attach_stadium_arc_hitbox(segment, zone)
            else:
                segment.set_size_request(-1, 7)
            stadium.attach(segment, column, row, width, height)
        spacer = Gtk.Box()
        spacer.set_size_request(-1, 32)
        spacer.set_vexpand(True)
        spacer.set_can_target(False)
        spacer.set_focusable(False)
        stadium.attach(spacer, 1, 1, 4, 1)
        deck.add_overlay(stadium)
        rear.append(deck)
        rear_scroll = Gtk.ScrolledWindow()
        rear_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        rear_scroll.set_child(rear)
        rear_scroll.set_hexpand(True)
        model.append(rear_scroll)

        # Chassis Deck: authentic Alienware x17 R1 Dark Core interior
        chassis_deck = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        chassis_deck.add_css_class("led-chassis-deck")
        chassis_deck.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        chassis_deck.set_size_request(780, -1)
        chassis_deck.set_hexpand(False)
        chassis_deck.set_halign(Gtk.Align.CENTER)
        self.chassis_deck = chassis_deck

        # 1. Top Deck: Honeycomb hexagonal vent grille + Alien Head power button
        top_deck = Gtk.Overlay()
        top_deck.set_size_request(780, 44)
        top_deck.set_hexpand(False)
        top_deck.set_halign(Gtk.Align.CENTER)
        top_grille_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="780" height="44" viewBox="0 0 780 44">'
            '<defs>'
            '<pattern id="deck-hex" width="10" height="16" patternUnits="userSpaceOnUse">'
            '<polygon points="5,1 9,3 9,8 5,10 1,8 1,3" fill="#080a0f" stroke="#222733" stroke-width="0.8"/>'
            '<polygon points="10,9 14,11 14,16 10,18 6,16 6,11" fill="#080a0f" stroke="#222733" stroke-width="0.8"/>'
            '<polygon points="0,9 4,11 4,16 0,18 -4,16 -4,11" fill="#080a0f" stroke="#222733" stroke-width="0.8"/>'
            '</pattern>'
            '</defs>'
            '<rect x="0" y="0" width="780" height="44" rx="8" fill="#0c0e14"/>'
            '<rect x="12" y="6" width="756" height="32" fill="url(#deck-hex)" rx="4"/>'
            '<rect x="0" y="0" width="780" height="44" rx="8" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="1"/>'
            '</svg>'
        )
        top_grille_pic = Gtk.Picture.new_for_paintable(
            Gdk.Texture.new_from_bytes(GLib.Bytes.new(top_grille_svg.encode()))
        )
        top_grille_pic.set_can_target(False)
        top_grille_pic.set_focusable(False)
        top_deck.set_child(top_grille_pic)

        power = self._zone("power", "", "Đèn nút nguồn · Alien Head")
        power.set_size_request(34, 34)
        power.set_hexpand(False)
        power.set_halign(Gtk.Align.END)
        power.set_valign(Gtk.Align.CENTER)
        power.set_margin_end(46)
        power_pic = Gtk.Picture()
        power_pic.set_size_request(22, 22)
        power_pic.set_can_shrink(False)
        power_pic.set_can_target(False)
        self.power_preview = power_pic
        power.set_child(power_pic)
        top_deck.add_overlay(power)
        chassis_deck.append(top_deck)

        # 2. Middle Section: Left speaker grille + Keyboard + Right speaker grille
        mid_deck = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        mid_deck.set_halign(Gtk.Align.CENTER)

        speaker_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="22" height="246" viewBox="0 0 22 246">'
            '<defs>'
            '<pattern id="slats" width="22" height="6" patternUnits="userSpaceOnUse">'
            '<rect x="2" y="1" width="18" height="2" rx="1" fill="#08090d" stroke="#1e222c" stroke-width="0.6"/>'
            '</pattern>'
            '</defs>'
            '<rect x="0" y="0" width="22" height="246" rx="4" fill="#0d0f15"/>'
            '<rect x="1" y="4" width="20" height="238" fill="url(#slats)"/>'
            '<rect x="0" y="0" width="22" height="246" rx="4" fill="none" stroke="rgba(255,255,255,0.05)" stroke-width="0.8"/>'
            '</svg>'
        )
        speaker_tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(speaker_svg.encode()))
        left_speaker = Gtk.Picture.new_for_paintable(speaker_tex)
        left_speaker.set_can_target(False)
        left_speaker.set_focusable(False)
        mid_deck.append(left_speaker)

        keyboard = Gtk.Grid(column_homogeneous=True, column_spacing=1, row_spacing=5)
        self.keyboard_grid = keyboard
        keyboard.set_size_request(720, -1)
        keyboard.set_hexpand(False)
        keyboard.set_halign(Gtk.Align.CENTER)
        for row_index, row in enumerate(KEYBOARD_ROWS):
            column = 0
            for index, (key, width) in enumerate(row):
                title = {"⌫": "Backspace", "⊞": "Windows", "☰": "Menu",
                         "Vol+": "Tăng âm lượng", "Vol−": "Giảm âm lượng",
                         "Mute": "Tắt âm lượng", "Mic": "Tắt microphone",
                         "←": "Mũi tên trái", "↑": "Mũi tên lên",
                         "↓": "Mũi tên xuống", "→": "Mũi tên phải"}.get(key, key)
                if key in KEYBOARD_FUNCTIONS:
                    title = f"{key} · {KEYBOARD_FUNCTIONS[key][2]}"
                elif key in KEYBOARD_SUBLEGENDS:
                    title = f"{key} · {KEYBOARD_SUBLEGENDS[key]}"
                led_id = BABC_KEY_IDS[row_index][index]
                mapping = (f"BABC ID {led_id}" if led_id is not None else
                           "Không có LED độc lập" if key == "Space" else "BABC ID chưa xác minh")
                button = self._zone(f"key-{row_index}-{index}", KEYBOARD_GLYPHS.get(key, key),
                                    f"Phím {title} · {mapping}")
                if icon := KEYBOARD_ICONS.get(key):
                    button.set_child(Gtk.Image.new_from_icon_name(icon))
                elif key in KEYBOARD_FUNCTIONS:
                    icon, badge, _title = KEYBOARD_FUNCTIONS[key]
                    face = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0,
                                   halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
                    face.append(Gtk.Label(label=key))
                    detail = Gtk.Box(spacing=1, halign=Gtk.Align.CENTER)
                    if icon:
                        image = Gtk.Image.new_from_icon_name(icon)
                        image.set_pixel_size(9)
                        detail.append(image)
                    if badge:
                        lbl = Gtk.Label(label=badge)
                        lbl.add_css_class("led-badge")
                        detail.append(lbl)
                    face.append(detail)
                    button.set_child(face)
                elif key in KEYBOARD_SUBLEGENDS:
                    badge = KEYBOARD_SUBLEGENDS[key]
                    face = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0,
                                   halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
                    face.append(Gtk.Label(label=KEYBOARD_GLYPHS.get(key, key)))
                    sub = Gtk.Label(label=badge)
                    sub.add_css_class("led-sublegend")
                    face.append(sub)
                    button.set_child(face)
                button.add_css_class("led-key")
                button.set_margin_end(3)
                button.set_size_request(-1, 28 if row_index == 0 else 36)
                if row_index == 0:
                    button.set_margin_bottom(5)
                keyboard.attach(button, column, row_index, width, 1)
                column += width

        mid_deck.append(keyboard)

        right_speaker = Gtk.Picture.new_for_paintable(speaker_tex)
        right_speaker.set_can_target(False)
        right_speaker.set_focusable(False)
        mid_deck.append(right_speaker)
        chassis_deck.append(mid_deck)

        # 3. Bottom Deck: Centered Touchpad
        touchpad_box = Gtk.Box(halign=Gtk.Align.CENTER)
        touchpad = Gtk.Box()
        touchpad.add_css_class("led-touchpad")
        touchpad.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        touchpad.set_size_request(230, 130)
        touchpad.set_can_target(False)
        touchpad.set_focusable(False)
        touchpad_box.append(touchpad)
        chassis_deck.append(touchpad_box)

        keyboard_scroll = Gtk.ScrolledWindow()
        keyboard_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        keyboard_scroll.set_child(chassis_deck)
        keyboard_scroll.set_hexpand(True)
        model.append(keyboard_scroll)
        self.keyboard_info_note = self._label(
            "X17 R1 · US / ANSI · 84 vùng LED BABC đã xác minh · Space không có LED",
            "dim-label",
        )
        model.append(self.keyboard_info_note)
        self.append(model)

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
            title="Màu sắc và mẫu thiết kế",
            description="Chọn mẫu ánh sáng thiết lập sẵn hoặc phối màu tùy chỉnh cho vùng đã chọn.",
        )
        self.editor_group = editor

        # Quick Presets at the top of the color editor
        self.preset_combo = Adw.ComboRow(
            title="Mẫu ánh sáng có sẵn",
            subtitle="Cấu hình nhanh màu và hiệu ứng được thiết lập sẵn",
        )
        self.preset_model = Gtk.StringList.new([name for name, _ in QUICK_PRESETS])
        self.preset_combo.set_model(self.preset_model)
        self.preset_combo.connect("notify::selected", self._preset_selected)
        editor.add(self.preset_combo)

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
        self.append(editor)

        # General Hardware Controls (AlienFX Hardware Control)
        hardware = Adw.PreferencesGroup(
            title="Áp dụng ra phần cứng (AlienFX)",
            description="Đồng bộ thiết kế an toàn vào bộ nhớ RAM volatile 0xFFFF của laptop.",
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

        apply_actions_row = Adw.ActionRow(
            title="Ghi cấu hình ra đèn thật",
            subtitle="Áp dụng frame màu tĩnh an toàn vào RAM (0xFFFF) · Không ghi ROM flash",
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
            subtitle="Lưu vào RAM volatile slot FFFF · 0% CPU, chạy liên tục bằng chip",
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

        # Dynamic Software LED Effects Menu (AlienFX Live Effects)
        effects_group = Adw.PreferencesGroup(
            title="Hiệu ứng ánh sáng bàn phím (Animation)",
            description="Mô phỏng chuyển động thời gian thực 20 FPS trên ma trận 84 phím bàn phím.",
        )
        self.effects_group = effects_group

        self.effect_combo = Adw.ComboRow(
            title="Chế độ hiệu ứng phần mềm",
            subtitle="Chọn kiểu chuyển động ánh sáng tính toán thời gian thực",
        )
        self.effect_model = Gtk.StringList.new(list(DYNAMIC_EFFECTS))
        self.effect_combo.set_model(self.effect_model)
        self.effect_combo.connect("notify::selected", self._effect_mode_changed)
        effects_group.add(self.effect_combo)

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
        effects_group.add(speed_row)

        self.direction_combo = Adw.ComboRow(title="Hướng chuyển động", subtitle="Chiều lan tỏa hiệu ứng ánh sáng")
        self.direction_model = Gtk.StringList.new(list(EFFECT_DIRECTIONS))
        self.direction_combo.set_model(self.direction_model)
        self.direction_combo.connect("notify::selected", self._anim_direction_changed)
        effects_group.add(self.direction_combo)

        anim_switch_row = Adw.ActionRow(
            title="Mô phỏng hiệu ứng chuyển động",
            subtitle="Hiển thị trực quan hướng di chuyển và nhịp điệu ánh sáng 20 FPS trên giao diện",
        )
        self.anim_switch_row = anim_switch_row
        self.anim_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.anim_switch.update_property([Gtk.AccessibleProperty.LABEL], ["Bật tắt mô phỏng hiệu ứng chuyển động"])
        self.anim_switch.connect("notify::active", self._anim_switch_toggled)
        anim_switch_row.add_suffix(self.anim_switch)
        anim_switch_row.set_activatable_widget(self.anim_switch)
        effects_group.add(anim_switch_row)

        anim_sync_row = Adw.ActionRow(
            title="Đồng bộ frame ra toàn bộ máy",
            subtitle="Chụp frame chuyển động tức thời và ghi xuống toàn bộ 84 phím và 12 dải chassis",
        )
        self.anim_sync_row = anim_sync_row
        self.anim_sync_button = Gtk.Button(label="Ghi frame hiện tại", valign=Gtk.Align.CENTER)
        self.anim_sync_button.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Ghi frame chuyển động hiện tại ra toàn bộ đèn của laptop"])
        self.anim_sync_button.connect("clicked", self._apply_all_hardware)
        anim_sync_row.add_suffix(self.anim_sync_button)
        anim_sync_row.set_activatable_widget(self.anim_sync_button)
        effects_group.add(anim_sync_row)

        stream_row = Adw.ActionRow(
            title="Truyền phát ra đèn thật (Live Streaming)",
            subtitle="Liên tục truyền các frame hoạt ảnh thời gian thực (20 FPS) ra toàn bộ máy",
        )
        self.stream_row = stream_row
        self.stream_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.stream_switch.update_property([Gtk.AccessibleProperty.LABEL], ["Bật tắt truyền phát trực tiếp ra đèn bàn phím thật"])
        self.stream_switch.connect("notify::active", self._stream_switch_toggled)
        stream_row.add_suffix(self.stream_switch)
        stream_row.set_activatable_widget(self.stream_switch)
        effects_group.add(stream_row)

        self.anim_status = self._label("Mô phỏng 20 FPS · Sẵn sàng áp dụng ra đèn thật", "dim-label")
        effects_group.add(self.anim_status)
        self.append(effects_group)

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

        self.region_buttons["keyboard"].set_active(True)
        self._refresh_css()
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

    @staticmethod
    def _attach_stadium_arc_hitbox(button: Gtk.ToggleButton, zone_id: int) -> None:
        """Restrict click hitbox for curved end caps (ID 12 and 17) to the 7px border rim only.

        Prevents clicks in the hollow center (honeycomb vents) or outside the arc from toggling the zone.
        """
        ctrl = Gtk.GestureClick.new()
        ctrl.set_name("stadium_arc_hitbox")
        ctrl.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def on_press(gesture, _n_press, x, y):
            # Center of the semicircle in button local coordinates (width 61, height 46):
            # ID 12 (right arc): arc center at (38, 23)
            # ID 17 (left arc): arc center at (23, 23)
            if zone_id == 12:
                on_straight_strip = (y <= 7.5 or y >= 38.5) and (0 <= x <= 61.5)
                dx = x - 38.0
                dy = y - 23.0
                on_curved_rim = (dx >= 0 and 16.0 * 16.0 <= (dx * dx + dy * dy) <= 26.0 * 26.0)
            else:
                on_straight_strip = (y <= 7.5 or y >= 38.5) and (-0.5 <= x <= 61.0)
                dx = x - 23.0
                dy = y - 23.0
                on_curved_rim = (dx <= 0 and 16.0 * 16.0 <= (dx * dx + dy * dy) <= 26.0 * 26.0)

            if not (on_curved_rim or on_straight_strip):
                gesture.set_state(Gtk.EventSequenceState.CLAIMED)

        ctrl.connect("pressed", on_press)
        button.add_controller(ctrl)

    def _refresh_alien_logo(self, override_colors=None):
        colors = override_colors if override_colors is not None else self.colors
        color, brightness = colors.get("lid", ("#8D8BFF", 80))
        cache_key = (color, brightness)
        if getattr(self, "_last_lid_cache", None) == cache_key:
            return
        self._last_lid_cache = cache_key
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 36 36">'
               f'<path fill="{color}" fill-opacity="{brightness / 100}" d="M18 2C28 2 31 12 28 21c-2 6-7 11-10 13-3-2-8-7-10-13C5 12 8 2 18 2Z"/>'
               '<path fill="white" fill-opacity=".82" d="M10 18c3 0 5 1 7 4-4 1-6-1-7-4Zm16 0c-3 0-5 1-7 4 4 1 6-1 7-4Z"/>'
               '</svg>').encode()
        self.logo_preview.set_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg)))

    def _refresh_power_logo(self, override_colors=None):
        if not hasattr(self, "power_preview"):
            return
        colors = override_colors if override_colors is not None else self.colors
        color, brightness = colors.get("power", ("#8D8BFF", 80))
        cache_key = (color, brightness)
        if getattr(self, "_last_power_cache", None) == cache_key:
            return
        self._last_power_cache = cache_key
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 36 36">'
               f'<path fill="{color}" fill-opacity="{brightness / 100}" d="M18 2C28 2 31 12 28 21c-2 6-7 11-10 13-3-2-8-7-10-13C5 12 8 2 18 2Z"/>'
               '<path fill="white" fill-opacity=".85" d="M10 18c3 0 5 1 7 4-4 1-6-1-7-4Zm16 0c-3 0-5 1-7 4 4 1 6-1 7-4Z"/>'
               '</svg>').encode()
        self.power_preview.set_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg)))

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

    def _region_changed(self, button, region):
        if button.get_active():
            self.region = region
            if hasattr(self, "hw_zone_combo"):
                if region == "power":
                    self.hw_zone_combo.set_selected(1)
                elif region == "lid":
                    self.hw_zone_combo.set_selected(0)
                elif region == "stadium":
                    self.hw_zone_combo.set_selected(2)
                elif region == "keyboard":
                    self.hw_zone_combo.set_selected(3)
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

        if hasattr(self, "effects_group"):
            self.effects_group.set_visible(reg in ("keyboard", "all"))
            if reg == "keyboard":
                self.effects_group.set_title(
                    "Hiệu ứng ánh sáng bàn phím (Animation)" if is_vi else "Keyboard Lighting Effects (Animation)"
                )
                self.effects_group.set_description(
                    "Mô phỏng chuyển động thời gian thực 20 FPS trên ma trận 84 phím bàn phím."
                    if is_vi else "Real-time 20 FPS animation simulation across 84-key keyboard matrix."
                )
            else:
                self.effects_group.set_title(
                    f"Hiệu ứng chuyển động · {lbl}" if is_vi else f"Lighting Animation · {lbl}"
                )
                self.effects_group.set_description(
                    "Mô phỏng và truyền phát hiệu ứng 20 FPS đồng bộ lên toàn bộ máy (bàn phím, logo, stadium)."
                    if is_vi else "Simulate and stream 20 FPS animations synchronized across all lighting zones."
                )

        if hasattr(self, "effect_combo"):
            if is_vi:
                self.effect_combo.set_title(f"Hiệu ứng cho {lbl}")
                self.effect_combo.set_subtitle(f"Áp dụng trực tiếp vào {lbl}")
            else:
                self.effect_combo.set_title(f"Animation Effect for {lbl}")
                self.effect_combo.set_subtitle(f"Applied directly to {lbl}")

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

        if hasattr(self, "anim_sync_button"):
            self.anim_sync_button.set_label("Nạp toàn bộ máy" if is_vi else "Flash to Entire System")

        if hasattr(self, "hardware_button"):
            if reg == "all":
                self.hardware_button.set_label("Gửi toàn bộ máy" if is_vi else "Apply All Zones")
            else:
                self.hardware_button.set_label(
                    f"Gửi màu tĩnh vào {lbl}" if is_vi else f"Apply Static to {lbl}"
                )

        if hasattr(self, "anim_status"):
            eff_name = self.effect_model.get_string(cfg["effect"]) if hasattr(self, "effect_model") else ("Hiệu ứng" if is_vi else "Effect")
            if cfg["effect"] == 0:
                self.anim_status.set_text(
                    f"Mô phỏng 20 FPS ({lbl}) · Màu tĩnh · Sẵn sàng áp dụng ra đèn thật"
                    if is_vi else f"20 FPS Simulation ({lbl}) · Static Color · Ready to apply to hardware"
                )
            else:
                streaming = hasattr(self, "stream_switch") and self.stream_switch.get_active()
                if is_vi:
                    prefix = "Đang truyền phát" if streaming else "Mô phỏng"
                    self.anim_status.set_text(f"{prefix} ({lbl}): {eff_name} (20 FPS)")
                else:
                    prefix = "Live streaming" if streaming else "Simulating"
                    self.anim_status.set_text(f"{prefix} ({lbl}): {eff_name} (20 FPS)")


        if hasattr(self, "effect_button"):
            if reg == "power":
                self.effect_button.set_label("Nạp vào Nút nguồn" if is_vi else "Flash to Power Button")
            elif reg == "lid":
                self.effect_button.set_label("Nạp vào Logo Alien" if is_vi else "Flash to Alien Logo")
            elif reg == "keyboard":
                self.effect_button.set_label("Nạp vào Bàn phím" if is_vi else "Flash to Keyboard")
            elif reg == "stadium":
                self.effect_button.set_label("Nạp vào Stadium" if is_vi else "Flash to Stadium Ring")
            else:
                zone_idx = self.hw_zone_combo.get_selected() if hasattr(self, "hw_zone_combo") else 0
                if zone_idx == 0:
                    self.effect_button.set_label("Nạp vào Logo Alien" if is_vi else "Flash to Alien Logo")
                elif zone_idx == 1:
                    self.effect_button.set_label("Nạp vào Nút nguồn" if is_vi else "Flash to Power Button")
                elif zone_idx == 2:
                    self.effect_button.set_label("Nạp vào Stadium" if is_vi else "Flash to Stadium Ring")
                elif zone_idx == 3:
                    self.effect_button.set_label("Nạp vào Bàn phím" if is_vi else "Flash to Keyboard")
                else:
                    self.effect_button.set_label("Nạp toàn bộ máy" if is_vi else "Flash to Entire System")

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

    def _hardware_frame(self):
        colors = self.colors
        has_anim = (self._anim_effect_idx != 0 or
                    any(cfg.get("effect", 0) > 0 for cfg in self.region_effects.values()))
        if has_anim and hasattr(self, "anim_switch") and self.anim_switch.get_active():
            base_hex = self.hex_entry.get_text() if not self.hex_entry.has_css_class("error") else "#8D8BFF"
            colors = self._compute_anim_frame(
                t=self._anim_time, base_colors=self.colors, base_hex=base_hex, region=self.region
            )

        def rgb(key):
            value, brightness = colors[key]
            return [round(int(value[index:index + 2], 16) * brightness / 100)
                    for index in (1, 3, 5)]

        if self.region == "keyboard":
            return "keyboard", [[led_id, *rgb(f"key-{row}-{index}")]
                                for row, ids in enumerate(BABC_KEY_IDS)
                                for index, led_id in enumerate(ids) if led_id is not None]
        if self.region == "power":
            return "chassis", [[0, *rgb("power")], [1, *rgb("lid")],
                               *[[z, *rgb(f"stadium-{z}")] for z in range(10, 20)]]
        if self.region == "lid":
            return "chassis", [[1, *rgb("lid")], [0, *rgb("power")],
                               *[[z, *rgb(f"stadium-{z}")] for z in range(10, 20)]]
        if self.region == "stadium":
            return "chassis", [*[[z, *rgb(f"stadium-{z}")] for z in range(10, 20)],
                               [0, *rgb("power")], [1, *rgb("lid")]]
        if self.region == "all":
            ch_colors = [[0, *rgb("power")], [1, *rgb("lid")]]
            ch_colors.extend([zone, *rgb(f"stadium-{zone}")] for zone in range(10, 20))
            return "chassis", ch_colors
        return None, None

    def _sync_hardware_control(self):
        if self.led_client.busy:
            if hasattr(self, "apply_all_button"):
                self.apply_all_button.set_sensitive(False)
            if hasattr(self, "hardware_button"):
                self.hardware_button.set_sensitive(False)
            if hasattr(self, "effect_button"):
                self.effect_button.set_sensitive(False)
            if hasattr(self, "anim_sync_button"):
                self.anim_sync_button.set_sensitive(False)
            self.hardware_status.set_text(self._t("LED helper đang xử lý; vui lòng chờ…"))
            if hasattr(self, "hw_effect_status"):
                self.hw_effect_status.set_text(self._t("LED helper đang xử lý; vui lòng chờ…"))
            return

        kb_reason = self.led_client.unavailable_reason("keyboard")
        ch_reason = self.led_client.unavailable_reason("chassis")

        can_apply_all = (kb_reason is None and ch_reason is None)
        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(can_apply_all)
            self.apply_all_button.set_tooltip_text(
                self._t(kb_reason or ch_reason or "Ghi đồng thời toàn bộ Bàn phím, Nút nguồn, Logo và Stadium.")
            )
        if hasattr(self, "anim_sync_button"):
            self.anim_sync_button.set_sensitive(can_apply_all)
            self.anim_sync_button.set_tooltip_text(
                self._t(kb_reason or ch_reason or "Ghi frame chuyển động hiện tại ra toàn bộ đèn của laptop.")
            )

        target, _colors = self._hardware_frame()
        if target is None:
            region_reason = "Chọn một vùng cụ thể trên mô hình."
        else:
            region_reason = self.led_client.unavailable_reason(target)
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
        can_effect = (kb_reason is None if is_kb else ch_reason is None)
        active_reason = kb_reason if is_kb else ch_reason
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

        if kb_reason or ch_reason:
            self.hardware_status.set_text(self._t(kb_reason or ch_reason))
            if hasattr(self, "hw_effect_status"):
                self.hw_effect_status.set_text(self._t(ch_reason or "Chassis LED helper không khả dụng."))
        else:
            self.hardware_status.set_text(self._t("Sẵn sàng áp dụng thiết kế lên đèn thật."))
            if hasattr(self, "hw_effect_status") and not self.hw_effect_status.get_text().startswith("Đã nạp") and not self.hw_effect_status.get_text().startswith("Đang nạp") and not self.hw_effect_status.get_text().startswith("Successfully") and not self.hw_effect_status.get_text().startswith("Flashing"):
                self.hw_effect_status.set_text(self._t("Sẵn sàng nạp hiệu ứng phần cứng vào vi điều khiển."))

    def _apply_all_hardware(self, *_):
        if self.led_client.busy:
            return
        kb_colors, ch_colors = self._all_hardware_frames()
        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(False)
        if hasattr(self, "hardware_button"):
            self.hardware_button.set_sensitive(False)
        if hasattr(self, "effect_button"):
            self.effect_button.set_sensitive(False)
        if hasattr(self, "anim_sync_button"):
            self.anim_sync_button.set_sensitive(False)
        self.hardware_status.set_text(self._t("Đang áp dụng toàn bộ đèn trên máy…"))
        if not self.led_client.request_all(kb_colors, ch_colors, self._hardware_finished):
            self._sync_hardware_control()

    def _apply_hardware_effect(self, *_):
        if self.led_client.busy or not hasattr(self.led_client, "request_effect"):
            return

        hw_idx = self.hw_effect_combo.get_selected() if hasattr(self, "hw_effect_combo") else None
        if hw_idx is not None and 0 <= hw_idx < len(HARDWARE_EFFECT_MODES):
            effect_type = HARDWARE_EFFECT_MODES[hw_idx][1]
            tempo_idx = self.hw_tempo_combo.get_selected() if hasattr(self, "hw_tempo_combo") else 0
            tempo = HARDWARE_TEMPOS[tempo_idx][1] if 0 <= tempo_idx < len(HARDWARE_TEMPOS) else 100
            zone_idx = self.hw_zone_combo.get_selected() if hasattr(self, "hw_zone_combo") else 0
            if self.region == "power":
                zone = 0
            elif self.region == "lid":
                zone = 1
            elif self.region == "stadium":
                zone = "stadium"
            elif self.region == "all":
                zone = HARDWARE_ZONES[zone_idx][1] if 0 <= zone_idx < len(HARDWARE_ZONES) else 1
            else:
                zone = HARDWARE_ZONES[zone_idx][1] if 0 <= zone_idx < len(HARDWARE_ZONES) else "keyboard"
            eff_title = HARDWARE_EFFECT_NAMES[hw_idx]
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
            if self.region == "power":
                zone = 0
            elif self.region == "stadium":
                zone = "stadium"
            elif self.region == "lid":
                zone = 1
            else:
                zone = 1
            eff_title = self.effect_model.get_string(self._anim_effect_idx) if hasattr(self, "effect_model") else effect_type

        if zone == 0:
            color_key = "power"
        elif zone == "stadium":
            color_key = "stadium-10"
        elif zone == "keyboard":
            color_key = "key-0-0"
        else:
            color_key = "lid"
        val, bri = self.colors.get(color_key, ("#8D8BFF", 80))
        color = [round(int(val[i:i+2], 16) * bri / 100) for i in (1, 3, 5)]

        color_b = [0, 229, 208]
        if hasattr(self, "hw_color_b_entry"):
            text = self.hw_color_b_entry.get_text().strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", text):
                color_b = [round(int(text[i:i+2], 16) * bri / 100) for i in (1, 3, 5)]
        if color_b == color:
            color_b = [0, 229, 208] if color != [0, 229, 208] else [255, 0, 128]

        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(False)
        if hasattr(self, "hardware_button"):
            self.hardware_button.set_sensitive(False)
        if hasattr(self, "effect_button"):
            self.effect_button.set_sensitive(False)
        if hasattr(self, "anim_sync_button"):
            self.anim_sync_button.set_sensitive(False)

        msg = f"Đang nạp hiệu ứng {eff_title} vào chip phần cứng…" if zone != "keyboard" else "Đang nạp màu vào Bàn phím…"
        self.hardware_status.set_text(self._t(msg))
        if hasattr(self, "hw_effect_status"):
            self.hw_effect_status.set_text(self._t(msg))

        if not self.led_client.request_effect(zone, effect_type, color, color_b, tempo, self._hardware_finished):
            self._sync_hardware_control()

    def _apply_hardware_frame(self, *_):
        target, colors = self._hardware_frame()
        if target is None:
            self._sync_hardware_control()
            return
        if hasattr(self, "apply_all_button"):
            self.apply_all_button.set_sensitive(False)
        self.hardware_button.set_sensitive(False)
        if hasattr(self, "effect_button"):
            self.effect_button.set_sensitive(False)
        if hasattr(self, "anim_sync_button"):
            self.anim_sync_button.set_sensitive(False)
        self.hardware_status.set_text(self._t("Đang chờ xác thực và gửi một frame…"))
        if not self.led_client.request(target, colors, self._hardware_finished):
            self._sync_hardware_control()

    def _hardware_finished(self, result):
        self._sync_hardware_control()
        self.hardware_status.set_text(self._t(result.message))
        if hasattr(self, "hw_effect_status"):
            self.hw_effect_status.set_text(self._t(result.message))
        if getattr(self, "_pending_auto_apply", False):
            self._pending_auto_apply = False
            GLib.idle_add(lambda: self._auto_apply_if_enabled(all_zones=True))

    def _auto_apply_if_enabled(self, all_zones=False):
        if not hasattr(self, "auto_apply_switch") or not self.auto_apply_switch.get_active():
            return
        if self.led_client.busy:
            self._pending_auto_apply = True
            return
        if self._anim_effect_idx > 0:
            if not self.led_client.unavailable_reason("chassis"):
                self._apply_hardware_effect()
                return
        if all_zones or self.region == "all":
            if self.led_client.unavailable_reason("keyboard") or self.led_client.unavailable_reason("chassis"):
                return
            self._apply_all_hardware()
        else:
            target = "keyboard" if self.region == "keyboard" else "chassis" if self.region in ("power", "lid", "stadium") else None
            if not target or self.led_client.unavailable_reason(target):
                return
            self._apply_hardware_frame()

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
        if hasattr(self, "preset_model"):
            presets = QUICK_PRESETS if is_vi else QUICK_PRESETS_EN
            self.preset_model.splice(0, self.preset_model.get_n_items(), [name for name, _ in presets])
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
            dyn_effects = DYNAMIC_EFFECTS if is_vi else DYNAMIC_EFFECTS_EN
            self.effect_model.splice(0, self.effect_model.get_n_items(), list(dyn_effects))
        if hasattr(self, "direction_model"):
            directions = EFFECT_DIRECTIONS if is_vi else EFFECT_DIRECTIONS_EN
            self.direction_model.splice(0, self.direction_model.get_n_items(), list(directions))

        self.editor_group.set_title(t("led.editor_group", lang))
        self.editor_group.set_description(t("led.editor_group_desc", lang))
        self.preset_combo.set_title(t("led.preset_combo", lang))
        self.preset_combo.set_subtitle(t("led.preset_combo_sub", lang))
        self.custom_color_row.set_title(t("led.custom_color", lang))
        self.custom_color_row.set_subtitle(t("led.custom_color_sub", lang))
        self.brightness_row.set_title(t("led.brightness", lang))
        self.brightness_row.set_subtitle(t("led.brightness_sub", lang))
        self.hardware_group.set_title(t("led.hardware_group", lang))
        self.hardware_group.set_description(t("led.hardware_group_desc", lang))
        self.auto_apply_row.set_title(t("led.auto_apply", lang))
        self.auto_apply_row.set_subtitle(t("led.auto_apply_sub", lang))
        self.apply_actions_row.set_title(t("led.apply_actions_title", lang))
        self.apply_actions_row.set_subtitle(t("led.apply_actions_sub", lang))
        self.hardware_button.set_label(t("led.apply_selection", lang))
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
        self.effect_button.set_label(t("led.flash_chip", lang))
        self.effects_group.set_title(t("led.anim_group", lang))
        self.effects_group.set_description(t("led.anim_group_desc", lang))
        self.effect_combo.set_title(t("led.anim_effect", lang))
        self.speed_row.set_title(t("led.anim_speed", lang))
        self.speed_row.set_subtitle(t("led.anim_speed_sub", lang))
        self.direction_combo.set_title(t("led.anim_direction", lang))
        self.direction_combo.set_subtitle(t("led.anim_direction_sub", lang))
        if hasattr(self, "anim_switch_row"):
            self.anim_switch_row.set_title(t("led.anim_sim_title", lang))
            self.anim_switch_row.set_subtitle(t("led.anim_sim_sub", lang))
        if hasattr(self, "anim_sync_row"):
            self.anim_sync_row.set_title(t("led.anim_sync_title", lang))
            self.anim_sync_row.set_subtitle(t("led.anim_sync_sub", lang))
        if hasattr(self, "anim_sync_button"):
            self.anim_sync_button.set_label(t("led.anim_sync_button", lang))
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
        self._stop_animation()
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
        self._refresh_css()
        if effect != 0:
            self._start_animation()
        self.draft_status.set_text(self._t("Đã mở cấu hình ánh sáng đã lưu"))

    def _blackout_all(self, *_):
        self._stop_animation()
        self._anim_effect_idx = 0
        for reg in self.region_effects:
            self.region_effects[reg]["effect"] = 0
            self.region_effects[reg]["speed"] = 1.0
            self.region_effects[reg]["direction"] = 0
        if hasattr(self, "effect_combo"):
            self.effect_combo.set_selected(0)
        if hasattr(self, "anim_switch"):
            self.anim_switch.set_active(False)
        if hasattr(self, "preset_combo"):
            self.preset_combo.set_selected(5)  # Stealth Dark
        for key in self.colors:
            self.colors[key] = ("#000000", 0)
        self._syncing_editor = True
        try:
            self.hex_entry.set_text("#000000")
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(0)
        finally:
            self._syncing_editor = False
        self._refresh_css()
        self._mark_draft_edited()
        self._auto_apply_if_enabled(all_zones=True)

    def _preset_selected(self, combo, _param):
        if self._syncing_editor:
            return
        idx = combo.get_selected()
        if idx == 0 or idx >= len(QUICK_PRESETS):
            return
        name, config = QUICK_PRESETS[idx]
        if config is None:
            return
        hex_code, bri, effect_idx, speed, dir_idx = config
        self._stop_animation()
        for key in self.colors:
            if hex_code == "#000000":
                self.colors[key] = ("#000000", 0)
            else:
                self.colors[key] = (hex_code, bri)
        self._syncing_editor = True
        self._anim_effect_idx = effect_idx
        self._anim_speed = speed
        self._anim_direction_idx = dir_idx
        for reg in self.region_effects:
            self.region_effects[reg]["effect"] = effect_idx
            self.region_effects[reg]["speed"] = speed
            self.region_effects[reg]["direction"] = dir_idx
        try:
            self.hex_entry.set_text(hex_code)
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(bri)
            if hasattr(self, "speed_scale"):
                self.speed_scale.set_value(speed)
            if hasattr(self, "direction_combo"):
                self.direction_combo.set_selected(dir_idx)
            if hasattr(self, "effect_combo"):
                self.effect_combo.set_selected(effect_idx)
            if hasattr(self, "anim_switch"):
                self.anim_switch.set_active(effect_idx != 0)
        finally:
            self._syncing_editor = False
        self._refresh_css()
        if effect_idx != 0:
            self._start_animation()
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
        self._stop_animation()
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
        self._refresh_css()
        if preset["effect"] != 0:
            self._start_animation()
        if hasattr(self, "sync_status"):
            pname = self._t(preset["name"])
            self.sync_status.set_text(self._t(f"Đang đồng bộ theo hồ sơ: {pname} · AlienFX"))
        self._auto_apply_if_enabled(all_zones=True)

    def _init_spatial_coordinates(self):
        for r_idx, row in enumerate(KEYBOARD_ROWS):
            col = 0
            for k_idx, (_key, width) in enumerate(row):
                norm_x = 0.10 + ((col + width / 2.0) / 64.0) * 0.80
                norm_y = 0.35 + (r_idx / 5.0) * 0.40
                self._key_positions[f"key-{r_idx}-{k_idx}"] = (norm_x, norm_y)
                col += width

        # Real 2D spatial & perimeter geometry for x17 R1 rear Stadium Tron Ring.
        # (physical X across laptop, physical Y on rear deck, perimeter theta in [0, 1))
        # Clockwise starting from top center: 10 -> 11 -> 12 -> 13 -> 14 -> 15 -> 16 -> 17 -> 18 -> 19 -> 10
        stadium_geom = {
            10: (0.50, 0.05, 0.00),  # Top center
            11: (0.72, 0.05, 0.10),  # Top-right
            12: (0.92, 0.10, 0.20),  # Right curved end cap
            13: (0.72, 0.15, 0.30),  # Bottom-right
            14: (0.50, 0.15, 0.40),  # Bottom center
            15: (0.35, 0.15, 0.50),  # Bottom mid-left
            16: (0.20, 0.15, 0.60),  # Bottom-left
            17: (0.08, 0.10, 0.70),  # Left curved end cap
            18: (0.20, 0.05, 0.80),  # Top-left
            19: (0.35, 0.05, 0.90),  # Top mid-left
        }
        for zone_id, coords in stadium_geom.items():
            self._stadium_positions[f"stadium-{zone_id}"] = coords

    def _effect_mode_changed(self, combo, _param):
        if self._syncing_editor:
            return
        idx = combo.get_selected()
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

        if hasattr(self, "hw_effect_combo"):
            if idx == 2:    # Breathing
                self.hw_effect_combo.set_selected(0)
            elif idx == 1:  # Rainbow Wave -> Morph
                self.hw_effect_combo.set_selected(1)
            elif idx == 3:  # Spectrum Cycle
                self.hw_effect_combo.set_selected(2)
            elif idx == 4:  # Knight Rider -> Pulse
                self.hw_effect_combo.set_selected(3)
        if hasattr(self, "effect_button"):
            self._sync_hardware_control()
        if not self._syncing_editor:
            self._auto_apply_if_enabled(all_zones=(self.region == "all"))

    def _hw_effect_changed(self, combo, _param):
        idx = combo.get_selected()
        if hasattr(self, "hw_color_b_row"):
            self.hw_color_b_row.set_visible(idx == 1)
        self._sync_hardware_control()

    def _hw_zone_changed(self, combo, _param):
        self._sync_region_effects_ui()
        self._sync_hardware_control()

    def _hw_tempo_changed(self, combo, _param):
        self._sync_hardware_control()

    def _hw_color_b_changed(self, entry):
        text = entry.get_text().strip()
        if re.fullmatch(r"#[0-9a-fA-F]{6}", text):
            entry.remove_css_class("error")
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
            if self.effect_combo.get_selected() == 0:
                self.effect_combo.set_selected(1)
            else:
                self._start_animation()
        else:
            if hasattr(self, "stream_switch") and self.stream_switch.get_active():
                self.stream_switch.set_active(False)
            self._stop_animation()
            if self.effect_combo.get_selected() != 0:
                self.effect_combo.set_selected(0)

    def _stream_switch_toggled(self, switch, _param):
        if switch.get_active():
            if not self.anim_switch.get_active():
                self.anim_switch.set_active(True)
            if self.effect_combo.get_selected() == 0:
                self.effect_combo.set_selected(1)
            can_kb = hasattr(self.led_client, "start_keyboard_stream") and self.led_client.start_keyboard_stream()
            can_ch = hasattr(self.led_client, "start_chassis_stream") and self.led_client.start_chassis_stream()
            if can_kb or can_ch:
                if hasattr(self, "anim_status"):
                    eff_name = self.effect_model.get_string(self._anim_effect_idx)
                    lbl = self._region_label()
                    is_en = getattr(self, "current_language", "vi") == "en"
                    if is_en:
                        self.anim_status.set_text(f"Live streaming ({lbl}): {eff_name} (30 FPS)")
                    else:
                        self.anim_status.set_text(f"Đang truyền phát trực tiếp ({lbl}): {eff_name} (30 FPS)")
            else:
                switch.set_active(False)
                if hasattr(self, "anim_status"):
                    self.anim_status.set_text(self._t("Không thể mở phiên truyền phát đèn."))
        else:
            if hasattr(self.led_client, "stop_keyboard_stream"):
                self.led_client.stop_keyboard_stream()
            if hasattr(self.led_client, "stop_chassis_stream"):
                self.led_client.stop_chassis_stream()
            self._last_streamed_kb_colors = None
            self._last_streamed_ch_colors = None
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
                prefix = "Live streaming" if is_en else "Đang truyền phát trực tiếp"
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
        if hasattr(self.led_client, "stop_keyboard_stream"):
            self.led_client.stop_keyboard_stream()
        if hasattr(self.led_client, "stop_chassis_stream"):
            self.led_client.stop_chassis_stream()
        self._last_streamed_kb_colors = None
        self._last_streamed_ch_colors = None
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
        self._refresh_css(frame_colors)

        if hasattr(self, "stream_switch") and self.stream_switch.get_active():
            kb_colors = self._babc_colors_from_frame(frame_colors)
            ch_colors = self._chassis_colors_from_frame(frame_colors)

            kb_anim = (self.region_effects.get("all", {}).get("effect", 0) > 0 or
                       self.region_effects.get("keyboard", {}).get("effect", 0) > 0)
            ch_anim = (self.region_effects.get("all", {}).get("effect", 0) > 0 or
                       any(self.region_effects.get(r, {}).get("effect", 0) > 0 for r in ("power", "lid", "stadium")))

            if hasattr(self.led_client, "send_keyboard_stream_frame"):
                if kb_anim or kb_colors != self._last_streamed_kb_colors:
                    self.led_client.send_keyboard_stream_frame(kb_colors)
                    self._last_streamed_kb_colors = kb_colors

            if hasattr(self.led_client, "send_chassis_stream_frame"):
                if ch_anim or ch_colors != self._last_streamed_ch_colors:
                    self.led_client.send_chassis_stream_frame(ch_colors)
                    self._last_streamed_ch_colors = ch_colors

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
        colors_map = base_colors if base_colors is not None else self.colors
        frame = {}

        is_direct_call = effect_idx is not None
        target_region = region if region is not None else ("all" if is_direct_call else self.region)
        all_eff = self.region_effects.get("all", {}).get("effect", 0)

        for z in list(self.zone_buttons.keys()):
            if z == "key-5-4":  # Space key has no LED
                frame[z] = ("#000000", 0)
                continue

            static_color, static_bri = colors_map.get(z, (base_hex, 80))
            z_reg = self._zone_to_region(z)

            if is_direct_call:
                if target_region != "all" and z_reg != target_region:
                    frame[z] = (static_color, static_bri)
                    continue
                eff = effect_idx
                spd = speed
                dir_idx = direction_idx
            elif all_eff > 0:
                eff = all_eff
                spd = self.region_effects["all"]["speed"]
                dir_idx = self.region_effects["all"]["direction"]
            else:
                cfg = self.region_effects.get(z_reg, {"effect": 0, "speed": 1.0, "direction": 0})
                eff = cfg.get("effect", 0)
                spd = cfg.get("speed", 1.0)
                dir_idx = cfg.get("direction", 0)

            if eff == 0:
                frame[z] = (static_color, static_bri)
                continue

            if z in self._key_positions:
                kx, ky = self._key_positions[z]
                theta = kx
            elif z in self._stadium_positions:
                kx, ky, theta = self._stadium_positions[z]
            elif z == "lid":
                kx, ky, theta = 0.50, 0.20, 0.50
            else:  # power
                kx, ky, theta = 0.50, 0.25, 0.50

            dir_factor = -1.0 if dir_idx in (1, 3) else 1.0
            is_circular = dir_idx in (2, 3)

            if eff == 1:  # Rainbow Wave / Rainbow Cycle
                dir_mult = -1.0 if dir_idx in (1, 3) else 1.0
                j = int(t * spd * 100 * dir_mult) & 255
                if z_reg == "stadium":
                    # User's LightFX rainbow_cycle algorithm:
                    # 10 Stadium LEDs evenly spaced around 256-step wheel
                    st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                    pos = ((st_i * 256 // 10) + j) & 255
                elif is_circular:
                    phi = (math.atan2(ky - 0.45, kx - 0.50) / (2 * math.pi) + 0.5)
                    pos = (int(phi * 256) + j) & 255
                elif z_reg == "keyboard":
                    kx_norm = max(0.0, min(1.0, (kx - 0.10) / 0.80))
                    pos = (int(kx_norm * 256) + j) & 255
                elif z_reg == "lid":
                    pos = (128 + j) & 255
                else:  # power
                    pos = (64 + j) & 255
                r, g, b = lfx_wheel(pos)
                frame[z] = (f"#{r:02X}{g:02X}{b:02X}", static_bri)

            elif eff == 2:  # Breathing
                pulse = 0.5 - 0.5 * math.cos(2 * math.pi * t * 0.5 * spd)
                # Perceptual gamma smoothing for smooth organic breathing
                smooth_pulse = pulse ** 1.8
                bri = max(4, min(100, round(static_bri * (0.04 + 0.96 * smooth_pulse))))
                frame[z] = (static_color, bri)

            elif eff == 3:  # Spectrum Cycle
                dir_mult = -1.0 if dir_idx in (1, 3) else 1.0
                j = int(t * spd * 60 * dir_mult) & 255
                if z_reg == "stadium":
                    st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                    pos = ((st_i * 256 // 10) + j) & 255
                else:
                    pos = j
                r, g, b = lfx_wheel(pos)
                frame[z] = (f"#{r:02X}{g:02X}{b:02X}", static_bri)

            elif eff == 4:  # Knight Rider
                if z_reg == "stadium":
                    # Circular comet gliding smoothly around the stadium track
                    st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                    th = st_i / 10.0
                    pos = (t * 0.45 * spd * dir_factor) % 1.0
                    d = abs(th - pos)
                    dist = min(d, 1.0 - d)
                    intensity = math.exp(- (dist / 0.16) ** 2)
                    bri = max(4, min(100, round(static_bri * intensity)))
                    frame[z] = (base_hex, bri)
                else:
                    # Linear scanner sweeping left and right across physical X
                    center = 0.10 + 0.80 * (0.5 - 0.5 * math.cos(2 * math.pi * t * 0.45 * spd))
                    dist = abs(kx - center)
                    intensity = math.exp(- (dist / 0.20) ** 2)
                    bri = max(4, min(100, round(static_bri * intensity)))
                    frame[z] = (base_hex, bri)

            elif eff == 5:  # Radial Ripple
                dx = (kx - 0.50)
                dy = (ky - 0.45) * 1.5
                r = math.sqrt(dx * dx + dy * dy)
                wave = 0.5 + 0.5 * math.sin(r * 10.0 - t * 3.5 * spd * dir_factor)
                h = (r * 0.7 - t * 0.20 * spd * dir_factor) % 1.0
                bri = max(8, min(100, round(static_bri * (0.20 + 0.80 * (wave ** 2)))))
                frame[z] = (hsv_to_hex(h, 0.95, 1.0), bri)

            elif eff == 6:  # Theater Chase (from user's theaterChaseRainbow)
                dir_mult = -1.0 if dir_idx in (1, 3) else 1.0
                j = int(t * spd * 120 * dir_mult) & 255
                step = int(t * spd * 10 * dir_mult)
                if z_reg == "stadium":
                    st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                    idx_val = st_i
                elif z_reg == "keyboard":
                    idx_val = int(kx * 24)
                else:
                    idx_val = 0
                if (idx_val + step) % 3 == 0:
                    pos = ((idx_val * 256 // 10) + j) & 255
                    r, g, b = lfx_wheel(pos)
                    frame[z] = (f"#{r:02X}{g:02X}{b:02X}", static_bri)
                else:
                    frame[z] = ("#000000", max(4, round(static_bri * 0.08)))

            elif eff == 7:  # Raindrops
                wave1 = math.sin(kx * 7.0 + ky * 4.0 - t * 2.5 * spd)
                wave2 = math.cos(kx * 11.0 - ky * 5.0 + t * 2.0 * spd)
                wave3 = math.sin(kx * 4.0 + t * 3.0 * spd)
                intensity = max(0.0, (wave1 + wave2 + wave3) / 3.0)
                smooth_int = intensity ** 2.0
                bri = max(6, min(100, round(static_bri * (0.08 + 0.92 * smooth_int))))
                h = (kx * 0.35 + t * 0.12) % 1.0
                frame[z] = (hsv_to_hex(h, 0.80, 1.0), bri)

            elif eff == 8:  # Fire Flame
                if z_reg == "stadium":
                    flame_phase = math.sin(theta * 6.28 * 2.0 - t * spd * 3.5) * 0.25
                    heat = max(0.0, min(1.0, 0.65 + flame_phase))
                    hue = heat * 0.11
                    bri = max(8, min(100, round(static_bri * (0.35 + 0.65 * (heat ** 1.6)))))
                    frame[z] = (hsv_to_hex(hue, 1.0, 1.0), bri)
                else:
                    n1 = math.sin(kx * 9.0 + t * spd * 3.5) * 0.25
                    n2 = math.sin(kx * 19.0 - t * spd * 5.0) * 0.15
                    n3 = math.sin(ky * 10.0 - t * spd * 3.8) * 0.10
                    heat = max(0.0, min(1.0, (1.05 - ky) + n1 + n2 + n3))
                    hue = heat * 0.11  # Deep Red (0.0) -> Orange (0.05) -> Yellow (0.11)
                    bri = max(8, min(100, round(static_bri * (0.25 + 0.75 * (heat ** 1.6)))))
                    frame[z] = (hsv_to_hex(hue, 1.0, 1.0), bri)

            else:
                frame[z] = (static_color, static_bri)

        return frame

    def _refresh_css(self, override_colors=None):
        rules = [STATIC_FULL_CSS]
        colors = override_colors if override_colors is not None else self.colors
        for key, (color, brightness) in colors.items():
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
        if hasattr(self, "logo_preview"):
            self._refresh_alien_logo(override_colors)
        if hasattr(self, "power_preview"):
            self._refresh_power_logo(override_colors)

    def _reset(self, *_):
        self._stop_animation()
        if hasattr(self, "effect_combo"):
            self.effect_combo.set_selected(0)
        if hasattr(self, "hw_effect_combo"):
            self.hw_effect_combo.set_selected(0)
        if hasattr(self, "anim_switch"):
            self.anim_switch.set_active(False)
        if hasattr(self, "preset_combo"):
            self.preset_combo.set_selected(0)
        self._last_lid_cache = None
        self._last_power_cache = None
        for key in self.colors:
            self.colors[key] = ("#8D8BFF", 80)
        self.hex_entry.set_text("#8D8BFF")
        self.brightness.set_value(80)
        self._refresh_css()
        self._mark_draft_edited()

    def close(self):
        self._stop_animation()
        self.led_client.close()
