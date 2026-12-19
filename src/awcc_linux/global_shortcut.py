"""Application-lifetime X11 passive key grabs on a dedicated event connection."""
import ctypes as C
import logging
import struct

from gi.repository import GLib

log = logging.getLogger(__name__)


class _Cookie(C.Structure):
    _fields_ = [("sequence", C.c_uint)]


class GlobalShortcut:
    def __init__(self, display, keyvals, activate):
        self.activate = activate
        self.connection = None
        self.source = None
        self.keymap_timer = None
        self.display = display
        self.keyvals = tuple(keyvals)
        self.mapped = set()
        self.grabbed = set()
        self.down = set()
        self.last_release = None
        if not hasattr(display, "get_xrootwindow"):
            # GdkX11 installs the backend-specific Python methods on import.
            try:
                from gi.repository import GdkX11
            except (ImportError, ValueError):
                return
            if not isinstance(display, GdkX11.X11Display):
                return
        self.lib = C.CDLL("libxcb.so.1")
        pointer = C.c_void_p
        signatures = {
            "xcb_connect": (pointer, [C.c_char_p, pointer]),
            "xcb_get_file_descriptor": (C.c_int, [pointer]),
            "xcb_connection_has_error": (C.c_int, [pointer]),
            "xcb_grab_key_checked": (_Cookie, [pointer, C.c_uint8, C.c_uint32, C.c_uint16,
                                               C.c_uint8, C.c_uint8, C.c_uint8]),
            "xcb_ungrab_key_checked": (_Cookie, [pointer, C.c_uint8, C.c_uint32, C.c_uint16]),
            "xcb_request_check": (pointer, [pointer, _Cookie]),
            "xcb_poll_for_event": (pointer, [pointer]),
            "xcb_disconnect": (None, [pointer]),
        }
        for name, (result, args) in signatures.items():
            fn = getattr(self.lib, name)
            fn.restype, fn.argtypes = result, args
        self.free = C.CDLL(None).free
        self.free.argtypes, self.free.restype = [pointer], None
        conn = self.connection = self.lib.xcb_connect(display.get_name().encode(), None)
        if not conn or self.lib.xcb_connection_has_error(conn):
            self.close()
            return
        self._sync_keymap()
        # GDK consumes XKB map notifications on its own connection, even while hidden.
        self.keymap_timer = GLib.timeout_add_seconds(5, self._sync_keymap)
        self.source = GLib.unix_fd_add_full(
            GLib.PRIORITY_DEFAULT, self.lib.xcb_get_file_descriptor(conn),
            GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self._ready)

    def _sync_keymap(self):
        codes = {key.keycode for val in self.keyvals for key in self.display.map_keyval(val).keys
                 if key.level == 0}
        root = self.display.get_xrootwindow()
        for code in self.mapped - codes:
            self.down.discard(code)
            self.grabbed.discard(code)
            if self.last_release and self.last_release[0] == code:
                self.last_release = None
            for modifiers in (0, 2, 16, 18):
                cookie = self.lib.xcb_ungrab_key_checked(self.connection, code, root, modifiers)
                error = self.lib.xcb_request_check(self.connection, cookie)
                if error:
                    self.free(error)
        for code in codes - self.mapped:
            # Bare shortcut, including Caps Lock and Num Lock on Ubuntu X11.
            for modifiers in (0, 2, 16, 18):
                cookie = self.lib.xcb_grab_key_checked(self.connection, 0, root,
                                                       modifiers, code, 1, 1)
                error = self.lib.xcb_request_check(self.connection, cookie)
                if error:
                    self.free(error)
                    log.warning("Global shortcut unavailable for keycode %d, modifiers %d", code, modifiers)
                else:
                    self.grabbed.add(code)
        self.mapped = codes
        return GLib.SOURCE_CONTINUE

    def _ready(self, _fd, condition):
        if not condition & (GLib.IO_HUP | GLib.IO_ERR):
            while event := self.lib.xcb_poll_for_event(self.connection):
                # First eight bytes of an X11 key event: type, keycode, sequence, time.
                kind, code, _, timestamp = struct.unpack("=BBHI", C.string_at(event, 8))
                self.free(event)
                self._key(kind, code, timestamp)
            if not self.lib.xcb_connection_has_error(self.connection):
                return GLib.SOURCE_CONTINUE
        self.source = None
        self.close()
        return GLib.SOURCE_REMOVE

    def _key(self, kind, code, timestamp):
        if kind == 34:  # X11 MappingNotify
            self._sync_keymap()
            return
        if kind == 2 and self.connection:
            self._sync_keymap()
        if code not in self.grabbed:
            return
        if kind == 3:  # KeyRelease
            self.down.discard(code)
            self.last_release = (code, timestamp)
        elif kind == 2 and code not in self.down:  # KeyPress
            self.down.add(code)
            # Core X11 auto-repeat sends release/press with the same timestamp.
            if self.last_release != (code, timestamp):
                self.activate()

    def close(self):
        if self.keymap_timer is not None:
            GLib.source_remove(self.keymap_timer)
            self.keymap_timer = None
        if self.source is not None:
            GLib.source_remove(self.source)
            self.source = None
        if self.connection:
            self.lib.xcb_disconnect(self.connection)
            self.connection = None
