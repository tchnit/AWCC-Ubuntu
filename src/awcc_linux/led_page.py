"""Local lighting design only: no hardware discovery, helpers or transport."""
from __future__ import annotations

import re

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from .led_draft import LedDraftStore


# US ANSI 85-key form, measured in quarter-key units (64 per row).
# Visual geometry only: these are not firmware LED IDs.
KEYBOARD_ROWS = (
    tuple((key, 4) for key in ("Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Home End Del").split()),
    tuple((key, 4) for key in "` 1 2 3 4 5 6 7 8 9 0 - =".split()) + (("⌫", 8), ("Vol+", 4)),
    (("Tab", 6),) + tuple((key, 4) for key in "Q W E R T Y U I O P [ ]".split()) + (("\\", 6), ("Vol−", 4)),
    (("Caps", 7),) + tuple((key, 4) for key in "A S D F G H J K L ; '".split()) + (("Enter", 9), ("Mute", 4)),
    (("Shift", 9),) + tuple((key, 4) for key in "Z X C V B N M , . /".split()) + (("Shift", 7), ("↑", 4), ("Mic", 4)),
    (("Ctrl", 5), ("Fn", 4), ("⊞", 4), ("Alt", 4), ("Space", 20),
     ("Alt", 4), ("☰", 4), ("Ctrl", 7), ("←", 4), ("↓", 4), ("→", 4)),
)

KEYBOARD_GLYPHS = {"Enter": "↵", "←": "◀", "↑": "▲", "↓": "▼", "→": "▶"}
KEYBOARD_ICONS = {"Vol+": "audio-volume-high-symbolic", "Vol−": "audio-volume-low-symbolic",
                  "Mute": "audio-volume-muted-symbolic", "Mic": "microphone-sensitivity-muted-symbolic"}
KEYBOARD_FUNCTIONS = {
    "Esc": ("system-lock-screen-symbolic", "", "Khóa chức năng"),
    "F1": ("speedometer-symbolic", "", "Chế độ tốc độ tối đa"),
    "F2": ("", "A", "Macro A"), "F3": ("", "B", "Macro B"),
    "F4": ("", "C", "Macro C"), "F5": ("", "D", "Macro D"),
    "F6": ("", "E", "Macro E"),
    "F7": ("keyboard-brightness-symbolic", "", "Độ sáng bàn phím"),
    "F8": ("video-display-symbolic", "", "Màn hình ngoài"),
    "F9": ("bluetooth-symbolic", "", "Windows Connect / Bluetooth"),
    "F10": ("display-brightness-symbolic", "−", "Giảm độ sáng màn hình"),
    "F11": ("display-brightness-symbolic", "+", "Tăng độ sáng màn hình"),
    "F12": ("touchpad-disabled-symbolic", "", "Bật hoặc tắt touchpad"),
}

# ID 10 starts at top center; IDs increase clockwise around the chassis Stadium.
STADIUM_LAYOUT = (
    (10, 2, 0), (11, 3, 0), (12, 4, 1), (13, 4, 2), (14, 3, 3),
    (15, 2, 3), (16, 1, 3), (17, 0, 2), (18, 0, 1), (19, 1, 0),
)


class LedPage(Gtk.Box):
    def __init__(self, draft_store=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.draft_store = draft_store if draft_store is not None else LedDraftStore()
        self._syncing_editor = False
        self.colors = {}
        self.selected = set()
        self.zone_buttons = {}
        self.swatch_colors = []
        self.region = "keyboard"
        self.provider = Gtk.CssProvider()
        self.add_css_class("led-studio")
        self.append(self._label("ALIENFX  /  LIGHTING STUDIO", "section-eyebrow"))
        heading = Gtk.Box(spacing=12)
        heading.append(self._label("Thiết kế ánh sáng", "title-2"))
        badge = self._label("CHỈ XEM TRƯỚC", "dim-label")
        badge.set_hexpand(True)
        badge.set_halign(Gtk.Align.END)
        heading.append(badge)
        self.append(heading)
        self.append(self._label("Chọn vùng trên mô hình, phối màu và xem thiết kế ngay tại đây.", "dim-label"))

        regions = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                              max_children_per_line=4, min_children_per_line=1,
                              row_spacing=8, column_spacing=8)
        self.region_buttons = {}
        group = None
        for key, title in (("keyboard", "Bàn phím"), ("power", "Nút nguồn"),
                           ("lid", "Logo Alien"), ("stadium", "Stadium")):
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
        model.append(self._label("X17 R1  /  COLOR PREVIEW", "section-eyebrow"))
        rear = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        rear.add_css_class("led-rear-preview")
        rear.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self.rear_preview = rear
        lid_panel = Gtk.Overlay()
        lid_panel.set_size_request(-1, 150)
        lid_background = Gtk.Box()
        lid_background.add_css_class("led-rear-lid-panel")
        lid_background.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        lid_panel.set_child(lid_background)
        mark = self._label("17", "led-rear-mark")
        mark.set_halign(Gtk.Align.END)
        mark.set_valign(Gtk.Align.END)
        mark.set_margin_end(24)
        mark.set_margin_bottom(10)
        mark.set_can_target(False)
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
        deck.set_size_request(-1, 104)
        deck_background = Gtk.Box()
        deck_background.add_css_class("led-rear-deck")
        deck_background.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        deck.set_child(deck_background)
        ports = self._label("⬡⬡  C · LAN · HDMI · USB  ⬡⬡", "led-rear-ports")
        ports.set_halign(Gtk.Align.CENTER)
        ports.set_valign(Gtk.Align.CENTER)
        ports.set_can_target(False)
        ports.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self.rear_ports = ports
        deck.add_overlay(ports)
        stadium = Gtk.Grid(column_homogeneous=True, row_homogeneous=True,
                           column_spacing=3, row_spacing=3)
        self.stadium_grid = stadium
        for zone, column, row in STADIUM_LAYOUT:
            segment = self._zone(f"stadium-{zone}", str(zone), f"Stadium ID {zone}")
            segment.add_css_class("led-stadium-segment")
            stadium.attach(segment, column, row, 1, 1)
        stadium.set_margin_start(5)
        stadium.set_margin_end(5)
        stadium.set_margin_top(4)
        stadium.set_margin_bottom(4)
        deck.add_overlay(stadium)
        rear.append(deck)
        model.append(rear)
        model.append(self._label("MẶT SAU · Logo ID 1 · Stadium ID 10 bắt đầu giữa viền trên, tăng theo chiều kim đồng hồ", "dim-label"))
        power = self._zone("power", "⏻", "Đèn nút nguồn")
        power.set_size_request(40, 36)
        power.set_halign(Gtk.Align.END)
        model.append(power)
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
                button = self._zone(f"key-{row_index}-{index}", KEYBOARD_GLYPHS.get(key, key),
                                    f"Phím {title}")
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
                        detail.append(Gtk.Label(label=badge))
                    face.append(detail)
                    button.set_child(face)
                button.add_css_class("led-key")
                button.set_margin_end(3)
                button.set_size_request(-1, 28 if row_index == 0 else 36)
                if row_index == 0:
                    button.set_margin_bottom(5)
                keyboard.attach(button, column, row_index, width, 1)
                column += width
        keyboard_scroll = Gtk.ScrolledWindow()
        keyboard_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        keyboard_scroll.set_child(keyboard)
        model.append(keyboard_scroll)
        model.append(self._label("X17 R1 · US / ANSI · 85 phím · không có Touchpad LED", "dim-label"))
        self.append(model)

        selection = Gtk.Box(spacing=8)
        self.selection_label = self._label("", "dim-label")
        self.selection_label.set_hexpand(True)
        selection.append(self.selection_label)
        select_all = Gtk.Button(label="Chọn cả vùng")
        select_all.connect("clicked", lambda *_: self.select_region())
        selection.append(select_all)
        self.append(selection)

        editor = Adw.PreferencesGroup(title="Màu và độ sáng")
        row = Adw.ActionRow(title="Màu HEX", subtitle="Áp dụng cho các phần đang chọn")
        self.hex_entry = Gtk.Entry(text="#8D8BFF", max_length=7, width_chars=8,
                                   valign=Gtk.Align.CENTER)
        self.hex_entry.update_property([Gtk.AccessibleProperty.LABEL], ["Màu LED dạng HEX"])
        self.hex_entry.connect("changed", self._color_changed)
        row.add_suffix(self.hex_entry)
        editor.add(row)
        swatches = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                               max_children_per_line=8, min_children_per_line=4,
                               row_spacing=6, column_spacing=6)
        for color in ("#8D8BFF", "#62A0EA", "#57E389", "#FFAD66", "#FF647C", "#FFFFFF", "#00E5D0", "#000000"):
            button = Gtk.Button(label="●", tooltip_text=color)
            button.add_css_class("led-swatch-" + color[1:])
            button.get_style_context().add_provider(self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
            self.swatch_colors.append(color)
            button.update_property([Gtk.AccessibleProperty.LABEL], ["Chọn màu " + color])
            button.connect("clicked", self._swatch_clicked, color)
            swatches.insert(button, -1)
        editor.add(swatches)
        self.brightness = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.brightness.set_value(80)
        self.brightness.set_draw_value(True)
        self.brightness.set_hexpand(True)
        self.brightness.update_property([Gtk.AccessibleProperty.LABEL], ["Độ sáng LED bản xem trước, phần trăm"])
        self.brightness.connect("value-changed", lambda *_: self._color_changed())
        editor.add(self.brightness)
        self.append(editor)
        footer = Gtk.Box(spacing=12)
        note = self._label("Màu tĩnh · chỉ chỉnh preview", "dim-label")
        note.set_hexpand(True)
        footer.append(note)
        reset = Gtk.Button(label="Đặt lại")
        reset.connect("clicked", self._reset)
        footer.append(reset)
        self.append(footer)
        drafts = Adw.PreferencesGroup(title="Bản nháp của bạn")
        name_row = Adw.ActionRow(title="Tên thiết kế")
        self.draft_name = Gtk.Entry(text="Thiết kế của tôi", max_length=48, width_chars=12,
                                    valign=Gtk.Align.CENTER)
        self.draft_name.update_property([Gtk.AccessibleProperty.LABEL], ["Tên bản nháp LED"])
        self.draft_name.connect("changed", self._mark_draft_edited)
        name_row.add_suffix(self.draft_name)
        drafts.add(name_row)
        actions = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                              min_children_per_line=1, max_children_per_line=2,
                              column_spacing=8, row_spacing=8, homogeneous=True)
        self.load_button = Gtk.Button(label="Mở bản đã lưu", tooltip_text="Thay thế preview bằng bản nháp đã lưu")
        self.load_button.connect("clicked", self._load_draft)
        self.save_button = Gtk.Button(label="Lưu bản nháp", tooltip_text="Lưu một bản nháp; thay thế bản đã lưu trước")
        self.save_button.add_css_class("suggested-action")
        self.save_button.connect("clicked", self._save_draft)
        actions.insert(self.load_button, -1)
        actions.insert(self.save_button, -1)
        drafts.add(actions)
        self.draft_status = self._label("Lưu trên máy này · không áp dụng lên LED thật", "dim-label")
        drafts.add(self.draft_status)
        self.append(drafts)
        self.region_buttons["keyboard"].set_active(True)
        self._refresh_css()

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

    def _refresh_alien_logo(self):
        color, brightness = self.colors["lid"]
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 36 36">'
               f'<path fill="{color}" fill-opacity="{brightness / 100}" d="M18 2C28 2 31 12 28 21c-2 6-7 11-10 13-3-2-8-7-10-13C5 12 8 2 18 2Z"/>'
               '<path fill="white" fill-opacity=".82" d="M10 18c3 0 5 1 7 4-4 1-6-1-7-4Zm16 0c-3 0-5 1-7 4 4 1 6-1 7-4Z"/>'
               '</svg>').encode()
        self.logo_preview.set_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg)))

    def _region_keys(self):
        return [key for key in self.zone_buttons if
                (key.startswith("key-") if self.region == "keyboard" else
                 key.startswith("stadium-") if self.region == "stadium" else key == self.region)]

    def _region_changed(self, button, region):
        if button.get_active():
            self.region = region
            if self.zone_buttons:
                self.select_region()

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
            self.selection_label.set_text(f"Đang chọn {len(self.selected)} phần")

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

    def _mark_draft_edited(self, *_):
        if not self._syncing_editor and hasattr(self, "draft_status"):
            self.draft_status.set_text("Có thay đổi chưa lưu · chỉ preview")

    def _save_draft(self, *_):
        if self.hex_entry.has_css_class("error"):
            self.draft_status.set_text("Hãy sửa màu HEX không hợp lệ trước khi lưu.")
            return
        try:
            self.draft_store.save(self.draft_name.get_text(), self.colors)
        except (OSError, ValueError, UnicodeError) as exc:
            self.draft_status.set_text(f"Không lưu được bản nháp: {exc}")
            return
        self.draft_status.set_text("Đã lưu bản nháp trên máy · không ghi LED thật")

    def _load_draft(self, *_):
        try:
            name, colors = self.draft_store.load(self.colors)
        except (OSError, ValueError, UnicodeError) as exc:
            self.draft_status.set_text(f"Không mở được bản nháp: {exc}")
            return
        self.colors = colors
        self._syncing_editor = True
        try:
            self.draft_name.set_text(name)
            color, brightness = colors[next(iter(sorted(self.selected or colors)))]
            self.hex_entry.set_text(color)
            self.hex_entry.remove_css_class("error")
            self.brightness.set_value(brightness)
        finally:
            self._syncing_editor = False
        self._refresh_css()
        self.draft_status.set_text("Đã mở bản nháp vào preview · không ghi LED thật")

    def _refresh_css(self):
        rules = [".led-zone:checked {outline: 2px solid @accent_color; outline-offset: 1px;}"
                 ".led-zone:focus-visible {outline: 3px solid @window_fg_color;}"
                 ".led-key {font-size: 10px; border-radius: 5px;}"
                 ".led-rear-preview {padding: 6px;}"
                 ".led-rear-lid-panel {background: linear-gradient(145deg, alpha(@window_fg_color, .14), alpha(@window_fg_color, .045)); border: 1px solid alpha(@window_fg_color, .22); border-radius: 18px 18px 7px 7px;}"
                 ".led-rear-mark {font-size: 54px; font-weight: 800; color: alpha(@window_fg_color, .10);}"
                 ".led-rear-deck {background: #11141a; border: 2px solid alpha(@accent_color, .45); border-radius: 20px; padding: 3px;}"
                 ".led-rear-ports {font-size: 9px; color: alpha(white, .48);}"
                 ".led-lid {border-radius: 999px; min-width: 54px; min-height: 54px; padding: 2px;}"]
        for color in self.swatch_colors:
            rules.append(f".led-swatch-{color[1:]} {{color: {color}; font-size: 24px;}}")
        for key, (color, brightness) in self.colors.items():
            rules.append(f".led-{key} {{background: alpha({color}, {brightness / 100 * .65});"
                         f"border: 1px solid alpha({color}, .6); color: @window_fg_color; padding: 4px 0; min-width: 0; min-height: 22px;}}")
        rules.append(".led-stadium-segment {font-size: 9px; border-radius: 8px; padding: 0; min-height: 12px;}")
        color, brightness = self.colors["lid"]
        rules.append(f".led-lid {{background: alpha({color}, .08); color: alpha({color}, {brightness / 100});}}")
        self.provider.load_from_data("\n".join(rules).encode())
        if hasattr(self, "logo_preview"):
            self._refresh_alien_logo()

    def _reset(self, *_):
        for key in self.colors:
            self.colors[key] = ("#8D8BFF", 80)
        self.hex_entry.set_text("#8D8BFF")
        self.brightness.set_value(80)
        self._refresh_css()
        self._mark_draft_edited()
