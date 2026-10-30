"""Unprivileged one-frame client for the reviewed LED helpers."""
from __future__ import annotations

import json
from pathlib import Path
import stat
import subprocess
import threading

from gi.repository import GLib

from .keyboard_led_helper import VERIFIED_IDS
from .privileged import ClientResult


LIBRARY = Path("/usr/lib/alienware-control-center/awcc_linux")
HELPERS = {
    "keyboard": (Path("/usr/libexec/awcc-keyboard-led-helper"), "keyboard_led_helper.py",
                 "apply-babc-frame"),
    "chassis": (Path("/usr/libexec/awcc-led-helper"), "led_helper.py", "apply-chassis-frame"),
}
WRAPPERS = {
    "keyboard": """#!/usr/bin/python3 -I
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "/usr/lib/alienware-control-center")
from awcc_linux.keyboard_led_helper import main

raise SystemExit(main())
""",
    "chassis": """#!/usr/bin/python3 -I
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "/usr/lib/alienware-control-center")
from awcc_linux.led_helper import main

raise SystemExit(main())
""",
}


def _protected(path: Path, *, directory=False) -> bool:
    metadata = path.lstat()
    kind = stat.S_ISDIR(metadata.st_mode) if directory else stat.S_ISREG(metadata.st_mode)
    return kind and metadata.st_uid == 0 and not metadata.st_mode & 0o022


class LedControlClient:
    def __init__(self):
        self.busy = False
        self.closed = False

    def unavailable_reason(self, target):
        try:
            helper, module, _command = HELPERS[target]
            for directory in (helper.parent, LIBRARY, LIBRARY.parent):
                if not _protected(directory, directory=True):
                    return "Thư mục LED helper không được root bảo vệ."
            installed = LIBRARY / module
            local = Path(__file__).with_name(module)
            if (not _protected(helper) or not helper.stat().st_mode & 0o111
                    or helper.read_text() != WRAPPERS[target]
                    or not _protected(installed) or installed.read_bytes() != local.read_bytes()):
                return "LED helper cần được cài lại để khớp ứng dụng."
        except (KeyError, OSError):
            return "LED helper cho vùng này chưa sẵn sàng."
        return None

    @staticmethod
    def parse_result(target, code, output, errors):
        try:
            result = json.loads(output)
            expected = "babc-keyboard-apply-frame" if target == "keyboard" else "chassis-apply-frame"
            if (set(result) != {"operation", "zones", "ack_count", "color_verified", "error", "transport"}
                    or result["operation"] != expected or type(result["zones"]) is not list
                    or not all(type(zone) is int for zone in result["zones"])
                    or type(result["ack_count"]) is not int
                    or result["color_verified"] is not False or type(result["error"]) is not str
                    or result["transport"] != ("api5-feature-report" if target == "keyboard"
                                                else "api4-control-session")):
                raise ValueError("ack mismatch")
            if ((target == "keyboard" and result["zones"] != list(VERIFIED_IDS))
                    or (target == "chassis" and result["zones"] not in
                        ([0], [1], list(range(10, 20))))):
                raise ValueError("zone mismatch")
            expected_ack = 12 if target == "keyboard" else 4 if result["zones"] in ([0], [1]) else 13
            if code == 0 and not result["error"] and result["ack_count"] == expected_ack:
                return ClientResult(True, "Đã gửi một frame; thiết bị không có read-back màu để xác minh trực tiếp.")
            if code != 0 and result["error"]:
                return ClientResult(False, f"Không gửi trọn frame: {result['error']} Không tự thử lại.")
        except (ValueError, KeyError, TypeError):
            pass
        return ClientResult(False, "Không nhận được xác nhận LED hợp lệ; không tự thử lại. " + errors[:300])

    def request(self, target, colors, callback):
        if self.closed or self.busy:
            return False
        reason = self.unavailable_reason(target)
        if reason:
            callback(ClientResult(False, reason))
            return False
        helper, _module, command = HELPERS[target]
        payload = json.dumps({"colors": colors}, separators=(",", ":"))
        self.busy = True

        def worker():
            try:
                child = subprocess.Popen(["pkexec", str(helper), command], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                         start_new_session=True)
                try:
                    output, errors = child.communicate(payload, timeout=15)
                except subprocess.TimeoutExpired:
                    GLib.idle_add(self._notice, callback, ClientResult(
                        False, "LED helper vẫn đang chờ; không gửi thêm và không hủy tiến trình ghi."))
                    output, errors = child.communicate()
                result = self.parse_result(target, child.returncode, output, errors)
            except OSError as exc:
                result = ClientResult(False, f"Không chạy được LED helper: {exc}")
            GLib.idle_add(self._finish, callback, result)

        threading.Thread(target=worker, name="awcc-led-frame", daemon=True).start()
        return True

    def _notice(self, callback, result):
        if not self.closed:
            callback(result)
        return False

    def _finish(self, callback, result):
        self.busy = False
        return self._notice(callback, result)

    def close(self):
        self.closed = True
