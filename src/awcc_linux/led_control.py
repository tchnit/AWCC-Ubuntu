"""Unprivileged one-frame client for the reviewed LED helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import threading
import time

from gi.repository import GLib

from .helper_integrity import protected as _protected
from .keyboard_led_helper import VERIFIED_IDS, frame_reports
from .led_draft import frames_from_saved_zones
from .led_effects import build_composite_session_packets
from .led_helper import applied_packet, control_packet
from .privileged import ClientResult


LIBRARY = Path("/usr/lib/alienware-control-center/awcc_linux")
HELPERS = {
    "keyboard": (Path("/usr/libexec/awcc-keyboard-led-helper"), "keyboard_led_helper.py",
                 "apply-babc-frame"),
    "chassis": (Path("/usr/libexec/awcc-led-helper"), "led_helper.py", "apply-chassis-frame"),
}
HELPER_REQUIRED_MODULES = {
    "keyboard": ("__init__.py", "keyboard_led_helper.py", "led_helper.py", "led_effects.py"),
    "chassis": ("__init__.py", "led_helper.py", "led_effects.py"),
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


class _StreamSessionBase:
    _command: str = ""
    _default_helper_key: str = ""

    def __init__(self, helper_path=None):
        self.helper_path = helper_path or HELPERS[self._default_helper_key][0]
        self._proc = None
        self._lock = threading.Condition()
        self._latest = None
        self._closed = True
        self._ready = False
        self._started = 0.0

    def is_active(self) -> bool:
        with self._lock:
            return (self._proc is not None and self._proc.poll() is None and not self._closed
                    and (self._ready or time.monotonic() - self._started < 30))

    def is_ready(self) -> bool:
        with self._lock:
            return self._ready and self._proc is not None and self._proc.poll() is None and not self._closed

    def _wait_ready(self, child):
        try:
            line = child.stdout.readline(4097)
            event = json.loads(line) if len(line) <= 4096 else None
            valid = event == {"event": "ready", "stream": self._default_helper_key}
        except (OSError, ValueError, TypeError):
            valid = False
        with self._lock:
            if self._proc is child and not self._closed:
                self._ready = valid
                if not valid:
                    self._closed = True
                self._lock.notify_all()

    def start(self) -> bool:
        with self._lock:
            if self._proc is not None:
                if self._proc.poll() is None:
                    return not self._closed
                self._proc = None
                self._lock.notify_all()
            try:
                self._proc = subprocess.Popen(
                    ["pkexec", str(self.helper_path), self._command],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=1,
                    start_new_session=True,
                )
                self._latest = None
                self._closed = False
                self._ready = False
                self._started = time.monotonic()
                threading.Thread(target=self._write_frames, args=(self._proc,), daemon=True).start()
                threading.Thread(target=self._wait_ready, args=(self._proc,), daemon=True).start()
                return True
            except OSError:
                self._proc = None
                self._closed = True
                return False

    def send_frame(self, colors) -> bool:
        with self._lock:
            if self._closed or not self._ready or not self._proc or self._proc.poll() is not None:
                return False
            self._latest = json.dumps({"colors": colors}, separators=(",", ":")).encode() + b"\n"
            self._lock.notify_all()
            return True

    def _write_frames(self, proc):
        # One nonblocking writer owns stdin. A slow reader can cost frames, never GTK time.
        try:
            fd = proc.stdin.fileno()
            os.set_blocking(fd, False)
            max_frame = os.fpathconf(fd, "PC_PIPE_BUF")
            with self._lock:
                while self._proc is proc and not self._closed:
                    if self._latest is None:
                        self._lock.wait()
                        continue
                    frame = self._latest
                    if len(frame) > max_frame:
                        raise ValueError("LED frame exceeds atomic pipe write limit")
                    try:
                        os.write(fd, frame)
                    except BlockingIOError:
                        self._lock.wait(timeout=0.03)
                        continue
                    self._latest = None
        except (OSError, ValueError):
            with self._lock:
                if self._proc is proc:
                    self._closed = True
        finally:
            # EOF is the stop command for both streaming helpers.
            try:
                proc.stdin.close()
            except OSError:
                pass
            self._reap(proc)

    @staticmethod
    def _reap(proc):
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                proc.terminate()
            except OSError:
                pass
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        finally:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass

    def stop(self):
        with self._lock:
            self._proc = None
            self._latest = None
            self._closed = True
            self._ready = False
            self._lock.notify_all()


class KeyboardStreamSession(_StreamSessionBase):
    _command = "stream-babc-frames"
    _default_helper_key = "keyboard"


class ChassisStreamSession(_StreamSessionBase):
    _command = "stream-chassis-frames"
    _default_helper_key = "chassis"


class LedControlClient:
    def __init__(self):
        self.busy = False
        self.closed = False
        self.stream_session = KeyboardStreamSession()
        self.chassis_stream_session = ChassisStreamSession()
        self._chassis_effects: dict[str, dict] = {}
        self._chassis_static: dict[int, list[int]] = {}
        self._pending_clear_regions: set[str] | None = None

    @staticmethod
    def _zone_region_key(zone) -> str:
        if zone == 0:
            return "power"
        if zone == 1:
            return "lid"
        if zone == "stadium" or (isinstance(zone, (list, tuple)) and list(zone) == list(range(10, 20))):
            return "stadium"
        return f"zone-{zone}"

    @staticmethod
    def _zones_covered_by_effects(effects_map: dict[str, dict]) -> set[int]:
        covered: set[int] = set()
        for spec in effects_map.values():
            z = spec["zone"]
            if z == "stadium":
                covered.update(range(10, 20))
            elif isinstance(z, (list, tuple)):
                covered.update(z)
            elif isinstance(z, int):
                covered.add(z)
        return covered

    @staticmethod
    def _ordered_effects(effects_map: dict[str, dict]) -> list[dict]:
        ordered = [effects_map[k] for k in ("power", "lid", "stadium") if k in effects_map]
        ordered.extend(v for k, v in effects_map.items() if k not in ("power", "lid", "stadium"))
        return ordered

    def clear_chassis_effects(self, region: str | None = None) -> None:
        if region is None or region == "all":
            self._pending_clear_regions = {"power", "lid", "stadium"}
        elif region in ("power", "lid", "stadium"):
            if self._pending_clear_regions is None:
                self._pending_clear_regions = set()
            self._pending_clear_regions.add(region)

    def unavailable_reason(self, target):
        if target not in HELPERS:
            return "LED helper cho vùng này chưa sẵn sàng."
        try:
            helper, _module, _command = HELPERS[target]
            for directory in (helper.parent, LIBRARY, LIBRARY.parent):
                if not _protected(directory, directory=True):
                    return "Thư mục LED helper không được root bảo vệ."
            if (not _protected(helper) or not helper.stat().st_mode & 0o111
                    or helper.read_text() != WRAPPERS[target]):
                return "LED helper cần được cài lại để khớp ứng dụng."
            for name in HELPER_REQUIRED_MODULES[target]:
                installed = LIBRARY / name
                local = Path(__file__).with_name(name)
                if not _protected(installed) or installed.read_bytes() != local.read_bytes():
                    if name == "led_effects.py":
                        return "Mã hiệu ứng LED cần được cài lại để khớp ứng dụng."
                    return "LED helper cần được cài lại để khớp ứng dụng."
        except (KeyError, OSError):
            return "LED helper cho vùng này chưa sẵn sàng."
        return None

    def operation_reason(self, _operation):
        if _operation in ("power", "lid", "stadium", "effect"):
            known = set(self._chassis_static) | self._zones_covered_by_effects(self._chassis_effects)
            if known != {0, 1, *range(10, 20)}:
                return "Chưa biết trạng thái toàn bộ đèn khung máy; áp dụng toàn bộ trước."
        return None

    @staticmethod
    def parse_result(target, code, output, errors):
        try:
            result = json.loads(output)
            if result.get("operation") == "chassis-apply-effect":
                stadium = list(range(10, 20))
                valid_zone_set = {0, 1, *range(10, 20)}
                z_val = result.get("zone")
                is_int_zone = type(z_val) is int and z_val in valid_zone_set
                is_list_zone = (
                    type(z_val) is list and 1 <= len(z_val) <= 12
                    and len(z_val) == len(set(z_val))
                    and all(type(x) is int and x in valid_zone_set for x in z_val)
                )
                if (set(result) != {"operation", "zone", "effect", "ack_count", "color_verified", "error", "transport"}
                        or not (is_int_zone or is_list_zone) or type(result["ack_count"]) is not int
                        or result["color_verified"] is not False or type(result["error"]) is not str
                        or result["transport"] != "api4-control-session"):
                    raise ValueError("ack mismatch")
                if is_int_zone:
                    ack_ok = (result["ack_count"] == 5)
                else:
                    n_anim = len(z_val)
                    min_ack = 3 + 2 * n_anim
                    max_ack = min_ack + (12 - n_anim)
                    ack_ok = (min_ack <= result["ack_count"] <= max_ack)
                if code == 0 and not result["error"] and ack_ok:
                    eff_names = {
                        "breathing": "Nhịp thở (Breathing)",
                        "morph": "Đảo sắc (Morph)",
                        "spectrum": "Quang phổ (Spectrum)",
                        "pulse": "Xung nhịp (Pulse)",
                        "rainbow": "Sóng cầu vồng (Rainbow Wave)",
                    }
                    eff_name = eff_names.get(result["effect"], result["effect"])
                    if z_val in (1, [1]):
                        target_name = "Logo Alien"
                    elif z_val in (0, [0]):
                        target_name = "Nút nguồn"
                    elif z_val == stadium:
                        target_name = "Stadium"
                    elif is_list_zone:
                        parts = []
                        if 0 in z_val:
                            parts.append("Nút nguồn")
                        if 1 in z_val:
                            parts.append("Logo Alien")
                        if any(10 <= x <= 19 for x in z_val):
                            parts.append("Stadium")
                        target_name = ", ".join(parts) if parts else f"Zone {z_val}"
                    else:
                        target_name = f"Zone {z_val}"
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
            chassis_zones = result["zones"]
            valid_chassis = (bool(chassis_zones)
                             and chassis_zones == [zone for zone in all_chassis if zone in chassis_zones]
                             and (not any(zone in chassis_zones for zone in range(10, 20))
                                  or all(zone in chassis_zones for zone in range(10, 20))))
            if ((target == "keyboard" and result["zones"] != list(VERIFIED_IDS))
                    or (target == "chassis" and not valid_chassis)):
                raise ValueError("zone mismatch")
            if target == "keyboard":
                ack_ok = (result["ack_count"] == 12)
            else:
                ack_ok = (4 <= result["ack_count"] <= 3 + len(chassis_zones))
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
        operation = "keyboard" if target == "keyboard" else { (0,): "power", (1,): "lid", tuple(range(10, 20)): "stadium" }.get(tuple(item[0] for item in colors), "all")
        reason = self.operation_reason(operation) or self.unavailable_reason(target)
        if reason:
            callback(ClientResult(False, reason))
            return False
        helper, _module, command = HELPERS[target]
        candidate_effects = None
        candidate_static = None
        preserving_effects = False
        if target == "chassis":
            clears = self._pending_clear_regions
            self._pending_clear_regions = None
            candidate_effects = dict(self._chassis_effects)
            if clears:
                for rk in clears:
                    candidate_effects.pop(rk, None)
            candidate_static = dict(self._chassis_static)
            for item in colors:
                if isinstance(item, (list, tuple)) and len(item) == 4:
                    candidate_static[item[0]] = list(item[1:])
            if candidate_effects:
                preserving_effects = True
                covered = self._zones_covered_by_effects(candidate_effects)
                static_colors = [[zone, *rgb] for zone, rgb in sorted(candidate_static.items())
                                 if zone not in covered]
                ordered = self._ordered_effects(candidate_effects)
                command = "apply-chassis-effect"
                payload = json.dumps({
                    "effects": ordered,
                    "static_colors": static_colors,
                    "effect": ordered[-1]["effect"],
                }, separators=(",", ":"))
            else:
                static_colors = [[zone, *rgb] for zone, rgb in sorted(candidate_static.items())]
                payload = json.dumps({"colors": static_colors}, separators=(",", ":"))
        else:
            payload = json.dumps({"colors": colors}, separators=(",", ":"))
        self.busy = True

        def worker():
            commit = None
            try:
                child = subprocess.Popen(["pkexec", str(helper), command], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                         start_new_session=True)
                try:
                    output, errors = child.communicate(payload, timeout=15)
                except subprocess.TimeoutExpired:
                    output, errors = child.communicate()
                result = self.parse_result(target, child.returncode, output, errors)
                if result.ok and target == "chassis":
                    def commit():
                        self._chassis_effects = candidate_effects if candidate_effects is not None else {}
                        if candidate_static is not None:
                            self._chassis_static = candidate_static
                    if preserving_effects:
                        result = ClientResult(
                            True,
                            "Đã áp dụng màu tĩnh cho vùng chọn (đồng thời giữ hiệu ứng trên các vùng khác).",
                        )
            except OSError as exc:
                result = ClientResult(False, f"Không chạy được LED helper: {exc}")
            GLib.idle_add(self._finish, callback, result, commit)

        threading.Thread(target=worker, name="awcc-led-frame", daemon=True).start()
        return True

    def request_effect(self, zone, effect, color, color_b=None, tempo=100, callback=None):
        if self.closed or self.busy:
            return False
        if zone == "keyboard":
            if callback:
                callback(ClientResult(False, "Bàn phím chỉ hỗ trợ frame tĩnh hoặc mô phỏng phần mềm."))
            return False

        reason = self.operation_reason("effect") or self.unavailable_reason("chassis")
        if reason:
            if callback:
                callback(ClientResult(False, reason))
            return False
        self._pending_clear_regions = None
        helper, _module, _command = HELPERS["chassis"]
        new_spec = {
            "zone": zone,
            "effect": effect,
            "color": list(color),
            "color_b": list(color_b) if color_b else [0, 0, 255],
            "tempo": tempo,
        }
        reg_key = self._zone_region_key(zone)
        candidate_effects = dict(self._chassis_effects)
        candidate_effects[reg_key] = new_spec
        covered = self._zones_covered_by_effects(candidate_effects)
        static_colors = [[z, *rgb] for z, rgb in sorted(self._chassis_static.items()) if z not in covered]
        ordered = self._ordered_effects(candidate_effects)
        payload = json.dumps({
            "effects": ordered,
            "static_colors": static_colors,
            "effect": effect,
        }, separators=(",", ":"))
        self.busy = True

        def worker():
            commit = None
            try:
                child = subprocess.Popen(["pkexec", str(helper), "apply-chassis-effect"],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, text=True,
                                         start_new_session=True)
                try:
                    output, errors = child.communicate(payload, timeout=15)
                except subprocess.TimeoutExpired:
                    output, errors = child.communicate()
                result = self.parse_result("chassis", child.returncode, output, errors)
                if result.ok:
                    def commit():
                        self._chassis_effects = candidate_effects
            except OSError as exc:
                result = ClientResult(False, f"Không chạy được LED helper: {exc}")
            GLib.idle_add(self._finish, callback, result, commit)

        threading.Thread(target=worker, name="awcc-led-effect", daemon=True).start()
        return True

    def _build_chassis_apply(self, chassis_colors, effects_map: dict[str, dict]):
        candidate_static = dict(self._chassis_static)
        for item in chassis_colors:
            if isinstance(item, (list, tuple)) and len(item) == 4:
                candidate_static[item[0]] = list(item[1:])
        if effects_map:
            covered = self._zones_covered_by_effects(effects_map)
            static_colors = [list(item) for item in chassis_colors
                             if isinstance(item, (list, tuple)) and len(item) == 4 and item[0] not in covered]
            ordered = self._ordered_effects(effects_map)
            ch_cmd = "apply-chassis-effect"
            ch_payload = json.dumps({
                "effects": ordered,
                "static_colors": static_colors,
                "effect": ordered[-1]["effect"],
            }, separators=(",", ":"))
        else:
            ch_cmd = "apply-chassis-frame"
            ch_payload = json.dumps({"colors": chassis_colors}, separators=(",", ":"))
        return ch_cmd, ch_payload, candidate_static

    def request_all(self, keyboard_colors, chassis_colors, callback=None):
        """Apply all keyboard and chassis colors sequentially in one background worker."""
        if self.closed or self.busy:
            return False
        kb_reason = self.operation_reason("all") or self.unavailable_reason("keyboard")
        ch_reason = self.unavailable_reason("chassis")
        if kb_reason or ch_reason:
            if callback:
                callback(ClientResult(False, kb_reason or ch_reason))
            return False
        kb_helper, _, kb_cmd = HELPERS["keyboard"]
        ch_helper, _, _ = HELPERS["chassis"]
        kb_payload = json.dumps({"colors": keyboard_colors}, separators=(",", ":"))
        clears = self._pending_clear_regions
        self._pending_clear_regions = None
        candidate_effects = dict(self._chassis_effects)
        if clears:
            for rk in clears:
                candidate_effects.pop(rk, None)
        ch_cmd, ch_payload, candidate_static = self._build_chassis_apply(chassis_colors, candidate_effects)
        self.busy = True

        def _run_step(kind, helper, cmd, payload):
            child = subprocess.Popen(["pkexec", str(helper), cmd],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True,
                                     start_new_session=True)
            try:
                output, errors = child.communicate(payload, timeout=15)
            except subprocess.TimeoutExpired:
                output, errors = child.communicate()
            return self.parse_result(kind, child.returncode, output, errors)

        def worker():
            keyboard_applied = False
            try:
                res_kb = _run_step("keyboard", kb_helper, kb_cmd, kb_payload)
                if not res_kb.ok:
                    GLib.idle_add(self._finish, callback, ClientResult(False, f"Lỗi bàn phím: {res_kb.message}"))
                    return
                keyboard_applied = True

                res_ch = _run_step("chassis", ch_helper, ch_cmd, ch_payload)
                if not res_ch.ok:
                    GLib.idle_add(self._finish, callback, ClientResult(False, f"Bàn phím OK, lỗi khung máy: {res_ch.message}", applied_regions=("keyboard",)))
                    return

                def commit():
                    self._chassis_effects = candidate_effects
                    self._chassis_static = candidate_static
                GLib.idle_add(self._finish, callback, ClientResult(True, "Đã áp dụng thành công toàn bộ đèn trên máy (Bàn phím, Nút nguồn, Logo, Stadium)!"), commit)
            except Exception as exc:
                GLib.idle_add(self._finish, callback, ClientResult(False, f"Lỗi thực thi: {exc}", applied_regions=("keyboard",) if keyboard_applied else ()))

        threading.Thread(target=worker, name="awcc-led-all", daemon=True).start()
        return True

    def restore_saved(self, saved_state: dict, run=subprocess.run) -> tuple[bool, str]:
        """Synchronously replay saved keyboard and chassis LED state on startup."""
        if self.closed:
            return False, "LED client đã đóng."
        reason = self.operation_reason("all")
        if reason:
            return False, reason
        try:
            kb_colors, ch_colors = frames_from_saved_zones(saved_state["zones"])
        except (KeyError, ValueError, TypeError) as exc:
            return False, f"Trạng thái LED đã lưu không hợp lệ: {exc}"

        regions = set(saved_state.get("applied_regions", ("keyboard", "power", "lid", "stadium")))
        ch_colors = [item for item in ch_colors
                     if (item[0] == 0 and "power" in regions)
                     or (item[0] == 1 and "lid" in regions)
                     or (item[0] >= 10 and "stadium" in regions)]
        effects_map = {key: value for key, value in (saved_state.get("chassis_effects") or {}).items()
                       if key in regions}
        kb_helper, _, kb_cmd = HELPERS["keyboard"]
        ch_helper, _, _ = HELPERS["chassis"]
        kb_payload = json.dumps({"colors": kb_colors}, separators=(",", ":"))
        ch_cmd, ch_payload, candidate_static = self._build_chassis_apply(ch_colors, effects_map)

        def _invoke(target: str, helper: Path, cmd: str, payload: str) -> ClientResult:
            reason = self.unavailable_reason(target)
            if reason:
                return ClientResult(False, reason)
            try:
                completed = run(
                    ["pkexec", str(helper), cmd],
                    input=payload,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=15,
                )
            except (subprocess.TimeoutExpired, OSError) as exc:
                return ClientResult(False, f"Lỗi khôi phục LED ({target}): {exc}")
            return self.parse_result(target, completed.returncode, completed.stdout, completed.stderr)

        res_kb = _invoke("keyboard", kb_helper, kb_cmd, kb_payload) if "keyboard" in regions else ClientResult(True, "")
        if ch_colors or effects_map:
            if set(item[0] for item in ch_colors) != {0, 1, *range(10, 20)}:
                res_ch = ClientResult(False, "Chưa biết trạng thái toàn bộ đèn khung máy; không khôi phục.")
            else:
                res_ch = _invoke("chassis", ch_helper, ch_cmd, ch_payload)
        else:
            res_ch = ClientResult(True, "")
        if res_ch.ok and (ch_colors or effects_map):
            self._chassis_effects = effects_map
            self._chassis_static = candidate_static

        if res_kb.ok and res_ch.ok:
            return True, "Đã khôi phục màu và hiệu ứng LED đã lưu."
        parts = []
        if not res_kb.ok:
            parts.append(f"Bàn phím: {res_kb.message}")
        if not res_ch.ok:
            parts.append(f"Khung máy: {res_ch.message}")
        return False, " | ".join(parts)

    def _notice(self, callback, result):
        if callback and not self.closed:
            callback(result)
        return False

    def _finish(self, callback, result, commit=None):
        if commit is not None:
            commit()
        self.busy = False
        return self._notice(callback, result)

    def start_keyboard_stream(self) -> bool:
        if self.closed or self.busy or self.operation_reason("stream") or self.unavailable_reason("keyboard"):
            return False
        return self.stream_session.start()

    def stream_status(self, target):
        sessions = []
        if target in ("all", "keyboard"):
            sessions.append(self.stream_session)
        if target in ("all", "power", "lid", "stadium"):
            sessions.append(self.chassis_stream_session)
        if not sessions or not all(session.is_active() for session in sessions):
            return "failed"
        return "ready" if all(session.is_ready() for session in sessions) else "connecting"

    def send_keyboard_stream_frame(self, colors) -> bool:
        if self.closed or not self.stream_session.is_active():
            return False
        return self.stream_session.send_frame(colors)

    def stop_keyboard_stream(self):
        self.stream_session.stop()

    def start_chassis_stream(self) -> bool:
        if self.closed or self.busy or self.operation_reason("stream") or self.unavailable_reason("chassis"):
            return False
        started = self.chassis_stream_session.start()
        if started:
            self._chassis_effects.clear()
            self._pending_clear_regions = None
        return started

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


def encode_ram_hex_dump(
    zones: dict,
    chassis_effects: dict | None = None,
    *,
    lang: str = "vi",
    applied: bool = False,
    applied_regions=None,
) -> str:
    """Format exact volatile-RAM HID packets encoded for x17 R1 chassis (0xFFFF) and keyboard."""
    kb_colors, ch_colors = frames_from_saved_zones(zones)
    effects_map = dict(chassis_effects or {})

    if effects_map:
        covered = LedControlClient._zones_covered_by_effects(effects_map)
        static_colors = [
            (item[0], tuple(item[1:])) for item in ch_colors if item[0] not in covered
        ]
        ordered = LedControlClient._ordered_effects(effects_map)
        normalized = [
            {
                "effect": spec["effect"],
                "zone": tuple(range(10, 20)) if spec["zone"] == "stadium" else spec["zone"],
                "color": tuple(spec["color"]),
                "color_b": tuple(spec.get("color_b", (0, 0, 255))),
                "tempo": spec["tempo"],
            }
            for spec in ordered
        ]
        ch_packets = build_composite_session_packets(normalized, static_colors)
    else:
        groups: dict[tuple[int, int, int], list[int]] = {}
        for zone_id, *rgb in ch_colors:
            groups.setdefault(tuple(rgb), []).append(zone_id)
        ch_packets = (
            control_packet(4),
            control_packet(1),
            *(
                applied_packet(rgb, tuple(zids) if len(zids) > 1 else zids[0])
                for rgb, zids in groups.items()
            ),
            control_packet(3),
        )

    kb_packets = frame_reports([(zid, tuple(rgb)) for zid, *rgb in kb_colors], allow_applied=True)

    is_vi = lang == "vi"
    if applied:
        header = (
            "# Trạng thái đã ghi vào RAM (led-applied.json)"
            if is_vi else "# Last Applied State in Volatile RAM (led-applied.json)"
        )
    else:
        header = (
            "# Xem trước gói tin sẽ ghi vào RAM (chưa áp dụng)"
            if is_vi else "# Preview Packets for Volatile RAM (not yet applied)"
        )

    regions = set(("keyboard", "lid", "power", "stadium") if applied_regions is None and applied
                  else applied_regions or ())
    confirmed = "đã áp dụng" if is_vi else "applied"
    unknown = "chưa xác nhận" if is_vi else "unconfirmed"
    if applied and regions != {"keyboard", "lid", "power", "stadium"}:
        header = "# Bản ghi LED xác nhận theo vùng" if is_vi else "# LED record by confirmed region"
    chassis_status = ", ".join(f"{r}: {confirmed if r in regions else unknown}" for r in ("power", "lid", "stadium"))
    lines = [
        header,
        f"[Chassis 187c:0550 · Slot 0xFFFF · {chassis_status}] ({len(ch_packets)} x 34B)",
    ]
    lines.extend(f"  {idx:02d}: {pkt.hex(' ')}" for idx, pkt in enumerate(ch_packets))
    lines.append("")
    lines.append(f"[Keyboard 0d62:babc · API-v5 RAM · {confirmed if 'keyboard' in regions else unknown}] ({len(kb_packets)} x 64B)")
    lines.extend(f"  {idx:02d}: {pkt.hex(' ')}" for idx, pkt in enumerate(kb_packets))
    return "\n".join(lines)
