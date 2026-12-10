"""Unprivileged client for the fixed one-shot SMM command only."""
import json
import os
from pathlib import Path
import subprocess
import threading

from gi.repository import GLib

from .helper_integrity import protected
from .max_speed import HOLD_OPERATION, OPERATION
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
        self.holding = False
        self.permanent = False
        self.closed = False
        self._hold_lock = threading.Lock()
        self._hold_proc = None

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

    @staticmethod
    def parse_hold_result(code, output, errors):
        try:
            result = json.loads(output)
            written = result["written"]
            if (set(result) != {"ok", "operation", "value", "written", "cycles", "error"}
                    or result["operation"] != HOLD_OPERATION or type(result["value"]) is not int
                    or result["value"] != 255 or type(result["ok"]) is not bool
                    or type(result["cycles"]) is not int or result["cycles"] < 0
                    or type(written) is not list or any(type(i) is not int for i in written)
                    or written not in [list(range(1, count + 1)) for count in range(5)]
                    or type(result["error"]) is not str):
                raise ValueError("ack mismatch")
            if code == 0 and result["ok"] and written == [1, 2, 3, 4] and not result["error"]:
                return ClientResult(True, f"Đã dừng giữ Max Speed ({result['cycles']} chu kỳ). BIOS vẫn giữ auto.")
            if code != 0 and not result["ok"] and result["error"]:
                return ClientResult(False, f"Dừng giữ Max Speed ({result['error']}); kênh đã ghi: {written}.")
        except (ValueError, KeyError, TypeError):
            pass
        return ClientResult(False, "Phiên giữ Max Speed kết thúc không rõ xác nhận. " + errors[:300])

    def start_hold(self, callback):
        if self.closed or self.busy or self.holding:
            return False
        reason = self.unavailable_reason
        if reason:
            callback(ClientResult(False, reason))
            return False
        self.busy = True

        def worker():
            child = None
            last_line = ""
            errors = ""
            try:
                child = subprocess.Popen(
                    ["pkexec", str(HELPER), "max-hold"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=1,
                    start_new_session=True,
                )
                with self._hold_lock:
                    self._hold_proc = child
                    already_closed = self.closed
                if already_closed:
                    self.stop_hold()
                if child.stdout is not None:
                    for raw in child.stdout:
                        line = raw.strip()
                        if not line:
                            continue
                        try:
                            event = json.loads(line)
                        except ValueError:
                            last_line = line
                            continue
                        if isinstance(event, dict) and event.get("event") == "ready" and event.get("operation") == HOLD_OPERATION:
                            GLib.idle_add(
                                self._hold_started,
                                callback,
                                ClientResult(True, "Đã khóa giữ Max Speed 5 phút (lặp mỗi 3s). Bấm 1 lần để tắt hoặc giữ thêm 5s để khóa vĩnh viễn."),
                            )
                        elif isinstance(event, dict) and event.get("event") == "permanent" and event.get("operation") == HOLD_OPERATION:
                            GLib.idle_add(
                                self._hold_permanent,
                                callback,
                                ClientResult(True, "Đã khóa giữ Max Speed vĩnh viễn (lặp mỗi 3s). Bấm 1 lần để tắt khóa."),
                            )
                        else:
                            last_line = line
                if child.stderr is not None:
                    errors = child.stderr.read()
                child.wait()
                result = self.parse_hold_result(child.returncode, last_line, errors)
            except OSError as exc:
                result = ClientResult(False, f"Không mở được phiên giữ Max Speed. {exc}")
            finally:
                with self._hold_lock:
                    if self._hold_proc is child:
                        self._hold_proc = None
            GLib.idle_add(self._finish_hold, callback, result)

        threading.Thread(target=worker, name="awcc-max-hold", daemon=True).start()
        return True

    def lock_permanent(self):
        with self._hold_lock:
            proc = self._hold_proc
            holding = self.holding
        if not holding or self.permanent or proc is None or proc.poll() is not None:
            return False
        try:
            if proc.stdin:
                proc.stdin.write("PERMANENT\n")
                proc.stdin.flush()
                return True
        except (OSError, ValueError):
            return False
        return False

    def stop_hold(self):
        with self._hold_lock:
            proc = self._hold_proc
        if proc is None or proc.poll() is not None:
            return False
        try:
            if proc.stdin:
                proc.stdin.write("STOP\n")
                proc.stdin.flush()
                proc.stdin.close()
        except (OSError, ValueError):
            return False
        return True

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

    def _hold_started(self, callback, result):
        self.busy = False
        self.holding = not self.closed
        self.permanent = False
        return self._notice(callback, result)

    def _hold_permanent(self, callback, result):
        if not self.closed and self.holding:
            self.permanent = True
        return self._notice(callback, result)

    def _finish_hold(self, callback, result):
        self.busy = False
        self.holding = False
        self.permanent = False
        return self._notice(callback, result)

    def _finish(self, callback, result):
        self.busy = False
        return self._notice(callback, result)

    def close(self):
        with self._hold_lock:
            self.closed = True
        self.stop_hold()  # Leave any already-started privileged writer alone.
