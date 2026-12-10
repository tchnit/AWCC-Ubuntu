from __future__ import annotations

import json
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

from .backend import HardwareBackend
from .led_control import LedControlClient
from .led_draft import LedAppliedStore
from .ui import APP_ICON_NAME, CSS, MainWindow, register_app_icons


def restore_saved_led(store: LedAppliedStore | None = None, client: LedControlClient | None = None) -> int:
    """Replay saved last-applied LED hardware state headlessly (no GUI window)."""
    applied_store = store if store is not None else LedAppliedStore()
    locked = isinstance(applied_store, LedAppliedStore)
    if locked:
        try:
            applied_store.acquire_lock()
        except OSError as exc:
            print(f"Không lấy được khóa khôi phục LED: {exc}", file=sys.stderr)
            return 1
    try:
        if locked and applied_store.restore_blocked():
            print("Khôi phục LED tạm khóa vì lần ghi trước chưa lưu trạng thái.", file=sys.stderr)
            return 1
        try:
            saved = applied_store.load()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Không đọc được cấu hình LED đã lưu: {exc}", file=sys.stderr)
            return 1
        if saved is None or not saved.get("restore_on_boot", True):
            return 0
        led_client = client if client is not None else LedControlClient()
        ok, message = led_client.restore_saved(saved)
        if not ok:
            print(message, file=sys.stderr)
            return 1
        return 0
    finally:
        if locked:
            applied_store.release_write()


class AlienwareApplication(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="io.github.awcclinux.ControlCenter")

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        Gtk.Window.set_default_icon_name(APP_ICON_NAME)
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        display = Gdk.Display.get_default()
        register_app_icons(display)
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def do_activate(self) -> None:
        window = self.get_active_window()
        if window is None:
            window = MainWindow(self, HardwareBackend())
        window.present()


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if "--restore-led" in args:
        return restore_saved_led()
    Adw.init()
    return AlienwareApplication().run(sys.argv if argv is None else [sys.argv[0], *args])
