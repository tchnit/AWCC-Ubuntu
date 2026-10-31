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


class KeyboardStreamSession:
    def __init__(self, helper_path=None):
        self.helper_path = helper_path or HELPERS["keyboard"][0]
        self._proc = None
        self._lock = threading.Lock()
        self._closed = True

    def is_active(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None and not self._closed

    def start(self) -> bool:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                self._closed = False
                return True
            try:
                self._proc = subprocess.Popen(
                    ["pkexec", str(self.helper_path), "stream-babc-frames"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=1,
                    start_new_session=True,
                )
                self._closed = False
                return True
            except OSError:
                self._proc = None
                self._closed = True
                return False

    def send_frame(self, colors) -> bool:
        with self._lock:
            if self._closed or not self._proc or self._proc.poll() is not None:
                return False
            try:
                payload = json.dumps({"colors": colors}, separators=(",", ":"))
                self._proc.stdin.write(payload + "\n")
                self._proc.stdin.flush()
                return True
            except (BrokenPipeError, OSError):
                self._closed = True
                return False

    def stop(self):
        with self._lock:
            if not self._proc:
                self._closed = True
                return
            self._closed = True
            try:
                if self._proc.poll() is None:
                    try:
                        self._proc.stdin.write("STOP\n")
                        self._proc.stdin.flush()
                    except (BrokenPipeError, OSError):
                        pass
                    try:
                        self._proc.communicate(timeout=2)
                    except subprocess.TimeoutExpired:
                        self._proc.terminate()
            except OSError:
                pass
            finally:
                self._proc = None


class ChassisStreamSession:
    def __init__(self, helper_path=None):
        self.helper_path = helper_path or HELPERS["chassis"][0]
        self._proc = None
        self._lock = threading.Lock()
        self._closed = True

    def is_active(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None and not self._closed

    def start(self) -> bool:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                self._closed = False
                return True
            try:
                self._proc = subprocess.Popen(
                    ["pkexec", str(self.helper_path), "stream-chassis-frames"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=1,
                    start_new_session=True,
                )
                self._closed = False
                return True
            except OSError:
                self._proc = None
                self._closed = True
                return False

    def send_frame(self, colors) -> bool:
        with self._lock:
            if self._closed or not self._proc or self._proc.poll() is not None:
                return False
            try:
                payload = json.dumps({"colors": colors}, separators=(",", ":"))
                self._proc.stdin.write(payload + "\n")
                self._proc.stdin.flush()
                return True
            except (BrokenPipeError, OSError):
                self._closed = True
                return False

    def stop(self):
        with self._lock:
            if not self._proc:
                self._closed = True
                return
            self._closed = True
            try:
                if self._proc.poll() is None:
                    try:
                        self._proc.stdin.write("STOP\n")
                        self._proc.stdin.flush()
                    except (BrokenPipeError, OSError):
                        pass
                    try:
                        self._proc.communicate(timeout=2)
                    except subprocess.TimeoutExpired:
                        self._proc.terminate()
            except OSError:
                pass
            finally:
                self._proc = None


class LedControlClient:
    def __init__(self):
        self.busy = False
        self.closed = False
        self.stream_session = KeyboardStreamSession()
        self.chassis_stream_session = ChassisStreamSession()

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
            if target == "chassis":
                effects_inst = LIBRARY / "led_effects.py"
                effects_local = Path(__file__).with_name("led_effects.py")
                if effects_inst.exists() and (not _protected(effects_inst) or effects_inst.read_bytes() != effects_local.read_bytes()):
                    return "Mã hiệu ứng LED cần được cài lại để khớp ứng dụng."
        except (KeyError, OSError):
            return "LED helper cho vùng này chưa sẵn sàng."
        return None

    @staticmethod
    def parse_result(target, code, output, errors):
        try:
            result = json.loads(output)
            if result.get("operation") == "chassis-apply-effect":
                if (set(result) != {"operation", "zone", "effect", "ack_count", "color_verified", "error", "transport"}
                        or result["zone"] not in (0, 1, *range(10, 20)) or type(result["ack_count"]) is not int
                        or result["color_verified"] is not False or type(result["error"]) is not str
                        or result["transport"] != "api4-control-session"):
                    raise ValueError("ack mismatch")
                if code == 0 and not result["error"] and result["ack_count"] == 5:
                    eff_names = {
                        "breathing": "Nhịp thở (Breathing)",
                        "morph": "Đảo sắc (Morph)",
                        "spectrum": "Quang phổ (Spectrum)",
                        "pulse": "Xung nhịp (Pulse)",
                    }
                    eff_name = eff_names.get(result["effect"], result["effect"])
                    target_name = "Logo Alien" if result["zone"] == 1 else "Nút nguồn" if result["zone"] == 0 else f"Zone {result['zone']}"
                    return ClientResult(True, f"Đã nạp thành công hiệu ứng {eff_name} vào {target_name} (0% CPU).")
                if code != 0 and result["error"]:
                    return ClientResult(False, f"Không nạp được hiệu ứng: {result['error']} Không tự thử lại.")
                return ClientResult(False, "Xác nhận hiệu ứng LED không hợp lệ.")

            expected = "babc-keyboard-apply-frame" if target == "keyboard" else "chassis-apply-frame"
            if (set(result) != {"operation", "zones", "ack_count", "color_verified", "error", "transport"}
                    or result["operation"] != expected or type(result["zones"]) is not list
                    or not all(type(zone) is int for zone in result["zones"])
                    or type(result["ack_count"]) is not int
                    or result["color_verified"] is not False or type(result["error"]) is not str
                    or result["transport"] != ("api5-feature-report" if target == "keyboard"
                                                else "api4-control-session")):
                raise ValueError("ack mismatch")
            all_chassis = [0, 1, *range(10, 20)]
            if ((target == "keyboard" and result["zones"] != list(VERIFIED_IDS))
                    or (target == "chassis" and result["zones"] not in
                        ([0], [1], list(range(10, 20)), all_chassis))):
                raise ValueError("zone mismatch")
            if target == "keyboard":
                ack_ok = (result["ack_count"] == 12)
            elif result["zones"] in ([0], [1]):
                ack_ok = (result["ack_count"] == 4)
            elif result["zones"] == all_chassis:
                ack_ok = (4 <= result["ack_count"] <= 15)
            else:
                ack_ok = (4 <= result["ack_count"] <= 13)
            if code == 0 and not result["error"] and ack_ok:
                if target == "keyboard":
                    msg = "Đã áp dụng màu sắc lên toàn bộ bàn phím (84 phím)."
                elif result["zones"] == all_chassis:
                    msg = "Đã áp dụng màu sắc lên toàn bộ đèn khung máy (Nút nguồn, Logo, Stadium)."
                elif result["zones"] == [1]:
                    msg = "Đã áp dụng màu sắc lên Logo Alien mặt sau."
                elif result["zones"] == [0]:
                    msg = "Đã áp dụng màu sắc lên Nút nguồn."
                elif result["zones"] == list(range(10, 20)):
                    msg = "Đã áp dụng màu sắc lên dải đèn Stadium mặt sau."
                else:
                    msg = "Đã áp dụng màu sắc lên vùng đèn đã chọn."
                return ClientResult(True, msg)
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

    def request_effect(self, zone, effect, color, color_b=None, tempo=100, callback=None):
        if self.closed or self.busy:
            return False
        if zone == "keyboard":
            reason = self.unavailable_reason("keyboard")
            if reason:
                if callback:
                    callback(ClientResult(False, reason))
                return False
            from .keyboard_led_helper import VERIFIED_IDS
            colors = [[led_id, *color] for led_id in VERIFIED_IDS]
            return self.request("keyboard", colors, callback)

        reason = self.unavailable_reason("chassis")
        if reason:
            if callback:
                callback(ClientResult(False, reason))
            return False
        helper, _module, _command = HELPERS["chassis"]
        payload = json.dumps({
            "zone": zone,
            "effect": effect,
            "color": list(color),
            "color_b": list(color_b) if color_b else [0, 0, 255],
            "tempo": tempo,
        }, separators=(",", ":"))
        self.busy = True

        def worker():
            try:
                child = subprocess.Popen(["pkexec", str(helper), "apply-chassis-effect"],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, text=True,
                                         start_new_session=True)
                try:
                    output, errors = child.communicate(payload, timeout=15)
                except subprocess.TimeoutExpired:
                    GLib.idle_add(self._notice, callback, ClientResult(
                        False, "LED helper vẫn đang chờ; không gửi thêm và không hủy tiến trình ghi."))
                    output, errors = child.communicate()
                result = self.parse_result("chassis", child.returncode, output, errors)
            except OSError as exc:
                result = ClientResult(False, f"Không chạy được LED helper: {exc}")
            GLib.idle_add(self._finish, callback, result)

        threading.Thread(target=worker, name="awcc-led-effect", daemon=True).start()
        return True

    def request_all(self, keyboard_colors, chassis_colors, callback=None):
        """Apply all keyboard and chassis colors sequentially in one background worker."""
        if self.closed or self.busy:
            return False
        kb_reason = self.unavailable_reason("keyboard")
        ch_reason = self.unavailable_reason("chassis")
        if kb_reason or ch_reason:
            if callback:
                callback(ClientResult(False, kb_reason or ch_reason))
            return False
        kb_helper, _, kb_cmd = HELPERS["keyboard"]
        ch_helper, _, ch_cmd = HELPERS["chassis"]
        kb_payload = json.dumps({"colors": keyboard_colors}, separators=(",", ":"))
        ch_payload = json.dumps({"colors": chassis_colors}, separators=(",", ":"))
        self.busy = True

        def worker():
            try:
                # 1. Bàn phím
                child_kb = subprocess.Popen(["pkexec", str(kb_helper), kb_cmd],
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, text=True,
                                            start_new_session=True)
                out_kb, err_kb = child_kb.communicate(kb_payload, timeout=15)
                res_kb = self.parse_result("keyboard", child_kb.returncode, out_kb, err_kb)
                if not res_kb.ok:
                    GLib.idle_add(self._finish, callback, ClientResult(False, f"Lỗi bàn phím: {res_kb.message}"))
                    return

                # 2. Toàn bộ khung máy
                child_ch = subprocess.Popen(["pkexec", str(ch_helper), ch_cmd],
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, text=True,
                                            start_new_session=True)
                out_ch, err_ch = child_ch.communicate(ch_payload, timeout=15)
                res_ch = self.parse_result("chassis", child_ch.returncode, out_ch, err_ch)
                if not res_ch.ok:
                    GLib.idle_add(self._finish, callback, ClientResult(False, f"Bàn phím OK, lỗi khung máy: {res_ch.message}"))
                    return

                GLib.idle_add(self._finish, callback, ClientResult(True, "Đã áp dụng thành công toàn bộ đèn trên máy (Bàn phím, Nút nguồn, Logo, Stadium)!"))
            except Exception as exc:
                GLib.idle_add(self._finish, callback, ClientResult(False, f"Lỗi thực thi: {exc}"))

        threading.Thread(target=worker, name="awcc-led-all", daemon=True).start()
        return True

    def _notice(self, callback, result):
        if not self.closed:
            callback(result)
        return False

    def _finish(self, callback, result):
        self.busy = False
        return self._notice(callback, result)

    def start_keyboard_stream(self) -> bool:
        if self.closed:
            return False
        reason = self.unavailable_reason("keyboard")
        if reason:
            return False
        return self.stream_session.start()

    def send_keyboard_stream_frame(self, colors) -> bool:
        if self.closed or not self.stream_session.is_active():
            return False
        return self.stream_session.send_frame(colors)

    def stop_keyboard_stream(self):
        self.stream_session.stop()

    def start_chassis_stream(self) -> bool:
        if self.closed:
            return False
        reason = self.unavailable_reason("chassis")
        if reason:
            return False
        return self.chassis_stream_session.start()

    def send_chassis_stream_frame(self, colors) -> bool:
        if self.closed or not self.chassis_stream_session.is_active():
            return False
        return self.chassis_stream_session.send_frame(colors)

    def stop_chassis_stream(self):
        self.chassis_stream_session.stop()

    def close(self):
        self.closed = True
        self.stream_session.stop()
        self.chassis_stream_session.stop()
