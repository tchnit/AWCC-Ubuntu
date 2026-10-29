"""Unprivileged client for the fixed one-shot SMM command only."""
import json
from pathlib import Path
import subprocess
import threading

from gi.repository import GLib

from .fan_integrity import protected
from .max_speed import OPERATION
from .privileged import ClientResult

HELPER = Path("/usr/libexec/awcc-max-speed-helper")
LIBRARY = Path("/usr/lib/alienware-control-center/awcc_linux")
WRAPPER = """#!/usr/bin/python3 -I
import sys

sys.path.insert(0, "/usr/lib/alienware-control-center")

from awcc_linux.max_speed import main

raise SystemExit(main())
"""


class MaxSpeedClient:
    def __init__(self):
        self.busy = False
        self.closed = False

    @property
    def unavailable_reason(self):
        try:
            for directory in (HELPER.parent, LIBRARY, LIBRARY.parent):
                if not protected(directory, directory=True):
                    return "Thư mục helper Max Speed không được root bảo vệ."
            if not protected(HELPER) or not HELPER.stat().st_mode & 0o111 or HELPER.read_text() != WRAPPER:
                return "Helper Max Speed chưa được cài đúng bản."
            for name in ("__init__.py", "max_speed.py", "profile_recovery.py"):
                path = LIBRARY / name
                if not protected(path) or path.read_bytes() != Path(__file__).with_name(name).read_bytes():
                    return "Helper Max Speed cần đồng bộ với ứng dụng."
        except OSError:
            return "Cần cài helper Max Speed riêng; chưa gửi được lệnh."
        return None

    @staticmethod
    def parse_result(code, output, errors):
        try:
            result = json.loads(output)
            written = result["written"]
            if (set(result) != {"ok", "operation", "value", "written", "error"}
                    or result["operation"] != OPERATION or type(result["value"]) is not int
                    or result["value"] != 255 or type(result["ok"]) is not bool
                    or type(written) is not list or any(type(i) is not int for i in written)
                    or written not in [list(range(1, count + 1)) for count in range(5)]
                    or type(result["error"]) is not str):
                raise ValueError("ack mismatch")
            if code == 0 and result["ok"] and written == [1, 2, 3, 4] and not result["error"]:
                return ClientResult(True, "Đã gửi yêu cầu mức cao nhất một lần tới 4 quạt. Không hậu kiểm RPM; BIOS có thể tự điều chỉnh lại.")
            if code != 0 and not result["ok"] and result["error"]:
                return ClientResult(False, f"Không gửi đủ yêu cầu; đã ghi kênh {written}: {result['error']}. Không tự thử lại.")
        except (ValueError, KeyError, TypeError):
            pass
        return ClientResult(False, "Không nhận được xác nhận ghi hợp lệ; không tự thử lại. " + errors[:300])

    def request(self, callback):
        if self.closed or self.busy:
            return False
        reason = self.unavailable_reason
        if reason:
            callback(ClientResult(False, reason))
            return False
        self.busy = True

        def worker():
            try:
                child = subprocess.Popen(["pkexec", str(HELPER), "max-once"], stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, text=True, start_new_session=True)
                try:
                    output, errors = child.communicate(timeout=15)
                except subprocess.TimeoutExpired:
                    GLib.idle_add(self._notice, callback, ClientResult(False, "Helper đang chờ hoặc chưa kết thúc; không gửi thêm và không hủy tiến trình ghi."))
                    output, errors = child.communicate()  # Never kill an in-kernel SMM writer.
                result = self.parse_result(child.returncode, output, errors)
            except OSError as exc:
                result = ClientResult(False, f"Không chạy được helper Max Speed: {exc}")
            GLib.idle_add(self._finish, callback, result)

        threading.Thread(target=worker, name="awcc-max-once", daemon=True).start()
        return True

    def _notice(self, callback, result):
        if not self.closed:
            callback(result)
        return False

    def _finish(self, callback, result):
        self.busy = False
        return self._notice(callback, result)

    def close(self):
        self.closed = True  # Leave any already-started privileged writer alone.
