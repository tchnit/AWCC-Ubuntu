"""Native GTK 4 / Gio.DBus StatusNotifierItem system tray with Quick Switch menu."""
from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402


_SNI_PATH = "/StatusNotifierItem"
_MENU_PATH = "/MenuBar"

_SNI_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewToolTip"/>
    <signal name="NewStatus">
      <arg name="status" type="s"/>
    </signal>
    <signal name="XAyatanaNewLabel">
      <arg name="label" type="s"/>
      <arg name="guide" type="s"/>
    </signal>
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="XAyatanaLabel" type="s" access="read"/>
    <property name="XAyatanaLabelGuide" type="s" access="read"/>
  </interface>
</node>
"""

_DBUSMENU_XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <method name="GetLayout">
      <arg name="parentId" type="i" direction="in"/>
      <arg name="recursionDepth" type="i" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="revision" type="u" direction="out"/>
      <arg name="layout" type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="properties" type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg name="id" type="i" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg name="id" type="i" direction="in"/>
      <arg name="eventId" type="s" direction="in"/>
      <arg name="data" type="v" direction="in"/>
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="AboutToShow">
      <arg name="id" type="i" direction="in"/>
      <arg name="needUpdate" type="b" direction="out"/>
    </method>
    <signal name="LayoutUpdated">
      <arg name="revision" type="u"/>
      <arg name="parent" type="i"/>
    </signal>
    <property name="Version" type="u" access="read"/>
    <property name="Status" type="s" access="read"/>
  </interface>
</node>
"""

_ITEM_TOGGLE = 1
_ITEM_SEP_1 = 2
_ITEM_LOW_POWER = 10
_ITEM_QUIET = 11
_ITEM_BALANCED = 12
_ITEM_PERFORMANCE = 13
_ITEM_SEP_2 = 19
_ITEM_BOOST = 20
_ITEM_STEALTH_LED = 21
_ITEM_SEP_3 = 29
_ITEM_QUIT = 30

_PROFILE_IDS = {
    _ITEM_LOW_POWER: "low-power",
    _ITEM_QUIET: "quiet",
    _ITEM_BALANCED: "balanced",
    _ITEM_PERFORMANCE: "performance",
}


class TrayIndicator:
    """Session-bus StatusNotifierItem tray icon for Ubuntu AppIndicator."""

    def __init__(
        self,
        *,
        on_toggle_window: Callable[[], None],
        on_select_profile: Callable[[str], None],
        on_boost: Callable[[], None],
        on_stealth_led: Callable[[], None],
        on_quit: Callable[[], None],
        icon_name: str = "io.github.awcclinux.ControlCenter",
        lang: str = "vi",
    ) -> None:
        self._on_toggle_window = on_toggle_window
        self._on_select_profile = on_select_profile
        self._on_boost = on_boost
        self._on_stealth_led = on_stealth_led
        self._on_quit = on_quit
        self.icon_name = icon_name
        self.language = lang
        self.active_profile: str | None = None
        self.label_text: str = ""
        self.label_guide: str = "CPU 100% 99°C | GPU 100% 99°C"
        self.summary_text: str = "Alienware Control Center"
        self.active: bool = False
        self._revision: int = 1
        self._bus: Gio.DBusConnection | None = None
        self._sni_reg_id: int = 0
        self._menu_reg_id: int = 0

    def start(self) -> bool:
        if self.active:
            return True
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            has_watcher = bus.call_sync(
                "org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus",
                "NameHasOwner",
                GLib.Variant("(s)", ("org.kde.StatusNotifierWatcher",)),
                None,
                Gio.DBusCallFlags.NONE,
                1500,
                None,
            ).unpack()[0]
            if not has_watcher:
                return False
            self._bus = bus
            sni_info = Gio.DBusNodeInfo.new_for_xml(_SNI_XML).interfaces[0]
            menu_info = Gio.DBusNodeInfo.new_for_xml(_DBUSMENU_XML).interfaces[0]
            self._sni_reg_id = bus.register_object(
                _SNI_PATH, sni_info, self._handle_sni_call, self._handle_sni_prop, None
            )
            self._menu_reg_id = bus.register_object(
                _MENU_PATH, menu_info, self._handle_menu_call, self._handle_menu_prop, None
            )
            bus.call_sync(
                "org.kde.StatusNotifierWatcher",
                "/StatusNotifierWatcher",
                "org.kde.StatusNotifierWatcher",
                "RegisterStatusNotifierItem",
                GLib.Variant("(s)", (_SNI_PATH,)),
                None,
                Gio.DBusCallFlags.NONE,
                1500,
                None,
            )
            self.active = True
            return True
        except GLib.Error:
            self.stop()
            return False

    def stop(self) -> None:
        self.active = False
        if self._bus is not None:
            if self._sni_reg_id:
                self._bus.unregister_object(self._sni_reg_id)
            if self._menu_reg_id:
                self._bus.unregister_object(self._menu_reg_id)
        self._sni_reg_id = 0
        self._menu_reg_id = 0
        self._bus = None

    def update(
        self,
        *,
        label: str | None = None,
        summary: str | None = None,
        profile: str | None = None,
        lang: str | None = None,
    ) -> None:
        changed_menu = False
        changed_tip = False
        changed_label = False
        if lang is not None and lang != self.language:
            self.language = lang
            changed_menu = True
        if profile != self.active_profile:
            self.active_profile = profile
            changed_menu = True
        if label is not None and label != self.label_text:
            self.label_text = label
            changed_label = True
        if summary is not None and summary != self.summary_text:
            self.summary_text = summary
            changed_tip = True
        if not self.active or self._bus is None:
            return
        if changed_label:
            try:
                self._bus.emit_signal(
                    None,
                    _SNI_PATH,
                    "org.kde.StatusNotifierItem",
                    "XAyatanaNewLabel",
                    GLib.Variant("(ss)", (self.label_text, self.label_guide)),
                )
            except GLib.Error:
                pass
        if changed_tip:
            try:
                self._bus.emit_signal(None, _SNI_PATH, "org.kde.StatusNotifierItem", "NewToolTip", None)
            except GLib.Error:
                pass
        if changed_menu:
            self._revision += 1
            try:
                self._bus.emit_signal(
                    None,
                    _MENU_PATH,
                    "com.canonical.dbusmenu",
                    "LayoutUpdated",
                    GLib.Variant("(ui)", (self._revision, 0)),
                )
            except GLib.Error:
                pass

    def _menu_items(self) -> list[tuple[int, dict[str, GLib.Variant]]]:
        is_vi = self.language == "vi"

        def item(label: str, *, toggle: bool = False, checked: bool = False) -> dict[str, GLib.Variant]:
            props = {
                "label": GLib.Variant("s", label),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
            }
            if toggle:
                props["toggle-type"] = GLib.Variant("s", "radio")
                props["toggle-state"] = GLib.Variant("i", 1 if checked else 0)
            return props

        sep = {"type": GLib.Variant("s", "separator"), "visible": GLib.Variant("b", True)}
        return [
            (_ITEM_TOGGLE, item("Hiện / Ẩn cửa sổ" if is_vi else "Show / Hide Window")),
            (_ITEM_SEP_1, sep),
            (_ITEM_LOW_POWER, item("Tiết kiệm (Low Power)" if is_vi else "Battery Saver", toggle=True, checked=self.active_profile == "low-power")),
            (_ITEM_QUIET, item("Yên tĩnh (Quiet)" if is_vi else "Quiet", toggle=True, checked=self.active_profile == "quiet")),
            (_ITEM_BALANCED, item("Cân bằng (Balanced)" if is_vi else "Balanced", toggle=True, checked=self.active_profile == "balanced")),
            (_ITEM_PERFORMANCE, item("Hiệu năng (Performance)" if is_vi else "Performance", toggle=True, checked=self.active_profile == "performance")),
            (_ITEM_SEP_2, sep),
            (_ITEM_BOOST, item("⚡ BOOST / Max Speed")),
            (_ITEM_STEALTH_LED, item("Tắt đèn LED (Stealth)" if is_vi else "Stealth Dark LED")),
            (_ITEM_SEP_3, sep),
            (_ITEM_QUIT, item("Thoát ứng dụng" if is_vi else "Quit")),
        ]

    def _dispatch_action(self, item_id: int) -> None:
        if item_id == _ITEM_TOGGLE:
            GLib.idle_add(lambda: (self._on_toggle_window(), GLib.SOURCE_REMOVE)[1])
        elif item_id in _PROFILE_IDS:
            profile = _PROFILE_IDS[item_id]
            GLib.idle_add(lambda p=profile: (self._on_select_profile(p), GLib.SOURCE_REMOVE)[1])
        elif item_id == _ITEM_BOOST:
            GLib.idle_add(lambda: (self._on_boost(), GLib.SOURCE_REMOVE)[1])
        elif item_id == _ITEM_STEALTH_LED:
            GLib.idle_add(lambda: (self._on_stealth_led(), GLib.SOURCE_REMOVE)[1])
        elif item_id == _ITEM_QUIT:
            GLib.idle_add(lambda: (self._on_quit(), GLib.SOURCE_REMOVE)[1])

    def _handle_sni_call(self, _conn, _sender, _path, _iface, method, _params, invocation):
        if method in ("Activate", "SecondaryActivate"):
            self._dispatch_action(_ITEM_TOGGLE)
        invocation.return_value(None)

    def _handle_sni_prop(self, _conn, _sender, _path, _iface, prop):
        if prop == "Category":
            return GLib.Variant("s", "Hardware")
        if prop == "Id":
            return GLib.Variant("s", "alienware-control-center")
        if prop == "Title":
            return GLib.Variant("s", "Alienware Control Center")
        if prop == "Status":
            return GLib.Variant("s", "Active")
        if prop == "IconName":
            return GLib.Variant("s", self.icon_name)
        if prop == "ToolTip":
            return GLib.Variant("(sa(iiay)ss)", (self.icon_name, [], "Alienware Control Center", self.summary_text))
        if prop == "Menu":
            return GLib.Variant("o", _MENU_PATH)
        if prop == "ItemIsMenu":
            return GLib.Variant("b", False)
        if prop == "XAyatanaLabel":
            return GLib.Variant("s", self.label_text)
        if prop == "XAyatanaLabelGuide":
            return GLib.Variant("s", self.label_guide)
        return None

    def _handle_menu_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method == "GetLayout":
            children = [
                GLib.Variant("(ia{sv}av)", (item_id, props, []))
                for item_id, props in self._menu_items()
            ]
            root = (0, {"children-display": GLib.Variant("s", "submenu")}, children)
            invocation.return_value(GLib.Variant("(u(ia{sv}av))", (self._revision, root)))
        elif method == "GetGroupProperties":
            requested = set(params.unpack()[0])
            items = [(item_id, props) for item_id, props in self._menu_items() if item_id in requested]
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (items,)))
        elif method == "GetProperty":
            item_id, name = params.unpack()
            lookup = dict(self._menu_items())
            value = lookup.get(item_id, {}).get(name, GLib.Variant("s", ""))
            invocation.return_value(GLib.Variant("(v)", (value,)))
        elif method == "Event":
            item_id, event_id, _data, _ts = params.unpack()
            if event_id == "clicked":
                self._dispatch_action(item_id)
            invocation.return_value(None)
        elif method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
        else:
            invocation.return_value(None)

    def _handle_menu_prop(self, _conn, _sender, _path, _iface, prop):
        if prop == "Version":
            return GLib.Variant("u", 3)
        if prop == "Status":
            return GLib.Variant("s", "normal")
        return None
