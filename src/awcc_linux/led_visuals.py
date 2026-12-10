"""Alienware x17 R1 SVG/CSS visual model builder for the AlienFX LED page."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from .led_draft import BABC_KEY_IDS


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

KEYBOARD_GLYPHS = {"Enter": "↵", "←": "◀", "↑": "▲", "↓": "▼", "→": "▶"}
KEYBOARD_ICONS = {
    "Vol+": "audio-volume-high-symbolic",
    "Vol−": "audio-volume-low-symbolic",
    "Mute": "audio-volume-muted-symbolic",
    "Mic": "microphone-sensitivity-muted-symbolic",
}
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

_LID_MARK_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="130" height="85" viewBox="0 0 130 85">'
    '<rect x="6" y="6" width="18" height="72" rx="3" ry="3" fill="none" stroke="rgba(255,255,255,0.72)" stroke-width="2.5" />'
    '<rect x="34" y="6" width="90" height="16" rx="3" ry="3" fill="none" stroke="rgba(255,255,255,0.72)" stroke-width="2.5" />'
    '<polygon points="120,20 96,78 74,78 98,20" fill="none" stroke="rgba(255,255,255,0.72)" stroke-width="2.5" stroke-linejoin="round" />'
    '</svg>'
)

_REAR_DECK_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="46" viewBox="0 0 720 46">'
    '<defs>'
    '<pattern id="hex" width="10" height="16" patternUnits="userSpaceOnUse">'
    '<polygon points="5,1 9,3 9,8 5,10 1,8 1,3" fill="#0b0d12" stroke="#252a36" stroke-width="0.8"/>'
    '<polygon points="10,9 14,11 14,16 10,18 6,16 6,11" fill="#0b0d12" stroke="#252a36" stroke-width="0.8"/>'
    '<polygon points="0,9 4,11 4,16 0,18 -4,16 -4,11" fill="#0b0d12" stroke="#252a36" stroke-width="0.8"/>'
    '</pattern>'
    '</defs>'
    '<rect x="0" y="0" width="720" height="46" fill="#0c0e14" rx="23"/>'
    '<rect x="18" y="9" width="226" height="28" fill="url(#hex)" rx="4"/>'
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
    '<rect x="476" y="9" width="226" height="28" fill="url(#hex)" rx="4"/>'
    '</svg>'
)

_TOP_GRILLE_SVG = (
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

_SPEAKER_SVG = (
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


def make_alien_head_texture(color: str, brightness: int, size: int, eye_opacity: str = ".82") -> Gdk.Texture:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 36 36">'
        f'<path fill="{color}" fill-opacity="{brightness / 100}" d="M18 2C28 2 31 12 28 21c-2 6-7 11-10 13-3-2-8-7-10-13C5 12 8 2 18 2Z"/>'
        f'<path fill="white" fill-opacity="{eye_opacity}" d="M10 18c3 0 5 1 7 4-4 1-6-1-7-4Zm16 0c-3 0-5 1-7 4 4 1 6-1 7-4Z"/>'
        '</svg>'
    ).encode()
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg))


def attach_stadium_arc_hitbox(button: Gtk.ToggleButton, zone_id: int) -> None:
    """Restrict click hitbox for curved end caps (ID 12 and 17) to the 7px border rim only."""
    ctrl = Gtk.GestureClick.new()
    ctrl.set_name("stadium_arc_hitbox")
    ctrl.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

    def on_press(gesture, _n_press, x, y):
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


def build_hardware_model(page) -> Gtk.Box:
    """Construct the x17 R1 rear lid/stadium and interior deck/85-key keyboard preview card."""
    priority = Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2
    model = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    model.add_css_class("metric-card")
    model.append(page._label("X17 R1  /  ALIENFX HARDWARE", "section-eyebrow"))

    rear = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    rear.add_css_class("led-rear-preview")
    rear.get_style_context().add_provider(page.provider, priority)
    page.rear_preview = rear

    lid_panel = Gtk.Overlay()
    lid_panel.set_size_request(720, 150)
    lid_panel.set_hexpand(False)
    lid_panel.set_halign(Gtk.Align.CENTER)
    lid_panel.set_valign(Gtk.Align.CENTER)
    lid_background = Gtk.Box()
    lid_background.add_css_class("led-rear-lid-panel")
    lid_background.get_style_context().add_provider(page.provider, priority)
    lid_panel.set_child(lid_background)

    mark_tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(_LID_MARK_SVG.encode()))
    mark = Gtk.Picture.new_for_paintable(mark_tex)
    mark.set_halign(Gtk.Align.END)
    mark.set_valign(Gtk.Align.END)
    mark.set_margin_end(24)
    mark.set_margin_bottom(10)
    mark.set_can_target(False)
    mark.set_focusable(False)
    mark.get_style_context().add_provider(page.provider, priority)
    page.rear_mark = mark
    lid_panel.add_overlay(mark)

    lid = page._zone("lid", "", "Logo Alien · ID 1")
    lid.set_size_request(58, 58)
    lid.set_hexpand(False)
    lid.set_halign(Gtk.Align.CENTER)
    lid.set_valign(Gtk.Align.CENTER)
    logo = Gtk.Picture()
    logo.set_size_request(36, 36)
    logo.set_can_shrink(False)
    logo.set_can_target(False)
    page.logo_preview = logo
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
    deck_background.get_style_context().add_provider(page.provider, priority)
    deck.set_child(deck_background)

    ports_tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(_REAR_DECK_SVG.encode()))
    ports = Gtk.Picture.new_for_paintable(ports_tex)
    ports.set_halign(Gtk.Align.CENTER)
    ports.set_valign(Gtk.Align.CENTER)
    ports.set_can_target(False)
    ports.set_focusable(False)
    ports.get_style_context().add_provider(page.provider, priority)
    page.rear_ports = ports
    deck.add_overlay(ports)

    stadium = Gtk.Grid(column_spacing=0, row_spacing=0)
    stadium.set_size_request(720, 46)
    stadium.set_halign(Gtk.Align.CENTER)
    stadium.set_valign(Gtk.Align.CENTER)
    page.stadium_grid = stadium
    for item in STADIUM_LAYOUT:
        zone, column, row = item[0], item[1], item[2]
        width = item[3] if len(item) > 3 else 1
        height = item[4] if len(item) > 4 else 1
        segment = page._zone(f"stadium-{zone}", "", f"Stadium ID {zone}")
        segment.add_css_class("led-stadium-segment")
        segment.add_css_class(f"led-stadium-{zone}")
        segment.set_hexpand(column in (1, 2, 3, 4))
        if column in (0, 5):
            segment.set_size_request(61, 46)
            attach_stadium_arc_hitbox(segment, zone)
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
    chassis_deck.get_style_context().add_provider(page.provider, priority)
    chassis_deck.set_size_request(780, -1)
    chassis_deck.set_hexpand(False)
    chassis_deck.set_halign(Gtk.Align.CENTER)
    page.chassis_deck = chassis_deck

    top_deck = Gtk.Overlay()
    top_deck.set_size_request(780, 44)
    top_deck.set_hexpand(False)
    top_deck.set_halign(Gtk.Align.CENTER)
    top_grille_pic = Gtk.Picture.new_for_paintable(
        Gdk.Texture.new_from_bytes(GLib.Bytes.new(_TOP_GRILLE_SVG.encode()))
    )
    top_grille_pic.set_can_target(False)
    top_grille_pic.set_focusable(False)
    top_deck.set_child(top_grille_pic)

    power = page._zone("power", "", "Đèn nút nguồn · Alien Head")
    power.set_size_request(34, 34)
    power.set_hexpand(False)
    power.set_halign(Gtk.Align.END)
    power.set_valign(Gtk.Align.CENTER)
    power.set_margin_end(46)
    power_pic = Gtk.Picture()
    power_pic.set_size_request(22, 22)
    power_pic.set_can_shrink(False)
    power_pic.set_can_target(False)
    page.power_preview = power_pic
    power.set_child(power_pic)
    top_deck.add_overlay(power)
    chassis_deck.append(top_deck)

    mid_deck = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    mid_deck.set_halign(Gtk.Align.CENTER)
    speaker_tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(_SPEAKER_SVG.encode()))
    left_speaker = Gtk.Picture.new_for_paintable(speaker_tex)
    left_speaker.set_can_target(False)
    left_speaker.set_focusable(False)
    mid_deck.append(left_speaker)

    keyboard = Gtk.Grid(column_homogeneous=True, column_spacing=1, row_spacing=5)
    page.keyboard_grid = keyboard
    keyboard.set_size_request(720, -1)
    keyboard.set_hexpand(False)
    keyboard.set_halign(Gtk.Align.CENTER)
    key_titles = {
        "⌫": "Backspace", "⊞": "Windows", "☰": "Menu",
        "Vol+": "Tăng âm lượng", "Vol−": "Giảm âm lượng",
        "Mute": "Tắt âm lượng", "Mic": "Tắt microphone",
        "←": "Mũi tên trái", "↑": "Mũi tên lên",
        "↓": "Mũi tên xuống", "→": "Mũi tên phải",
    }
    for row_index, row in enumerate(KEYBOARD_ROWS):
        column = 0
        for index, (key, width) in enumerate(row):
            title = key_titles.get(key, key)
            if key in KEYBOARD_FUNCTIONS:
                title = f"{key} · {KEYBOARD_FUNCTIONS[key][2]}"
            elif key in KEYBOARD_SUBLEGENDS:
                title = f"{key} · {KEYBOARD_SUBLEGENDS[key]}"
            led_id = BABC_KEY_IDS[row_index][index]
            mapping = (
                f"BABC ID {led_id}" if led_id is not None
                else "Không có LED độc lập" if key == "Space" else "BABC ID chưa xác minh"
            )
            button = page._zone(
                f"key-{row_index}-{index}",
                KEYBOARD_GLYPHS.get(key, key),
                f"Phím {title} · {mapping}",
            )
            if icon := KEYBOARD_ICONS.get(key):
                button.set_child(Gtk.Image.new_from_icon_name(icon))
            elif key in KEYBOARD_FUNCTIONS:
                icon, badge, _title = KEYBOARD_FUNCTIONS[key]
                face = Gtk.Box(
                    orientation=Gtk.Orientation.VERTICAL, spacing=0,
                    halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                )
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
                face = Gtk.Box(
                    orientation=Gtk.Orientation.VERTICAL, spacing=0,
                    halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                )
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

    touchpad_box = Gtk.Box(halign=Gtk.Align.CENTER)
    touchpad = Gtk.Box()
    touchpad.add_css_class("led-touchpad")
    touchpad.get_style_context().add_provider(page.provider, priority)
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

    page.keyboard_info_note = page._label(
        "X17 R1 · US / ANSI · 84 vùng LED BABC đã xác minh · Space không có LED",
        "dim-label",
    )
    model.append(page.keyboard_info_note)
    return model
