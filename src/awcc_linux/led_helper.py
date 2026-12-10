"""Bounded trials and one-frame writes for reviewed chassis zones."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import struct
import sys
import time

from .led_effects import (
    build_breathing_packets,
    build_composite_session_packets,
    build_morph_packets,
    build_pulse_packets,
    build_rainbow_packets,
    build_spectrum_packets,
    build_zone_actions,
)

APPLY_COMMAND = "apply-chassis-frame"
EFFECT_COMMAND = "apply-chassis-effect"
STREAM_COMMAND = "stream-chassis-frames"
MAX_STREAM_LINE_BYTES = 4_096
CYAN = (32, 96, 128)
RED = (128, 0, 0)
GREEN = (0, 128, 0)
BLUE = (0, 0, 128)
STADIUM_PALETTE = (
    (10, RED), (11, (128, 48, 0)), (12, (128, 128, 0)),
    (13, (64, 128, 0)), (14, GREEN), (15, (0, 128, 128)),
    (16, BLUE), (17, (64, 0, 128)), (18, (128, 0, 128)),
    (19, (128, 128, 128)),
)
DESCRIPTOR_HASH = "820072bd2329c68c6bb5c3c07272778a63fb8f0c999bcf4cb355e7167eb6c1b1"


def applied_packet(rgb, zone):
    if isinstance(zone, int):
        zones = (zone,)
    elif isinstance(zone, (tuple, list)):
        zones = tuple(zone)
    else:
        raise ValueError("Only verified chassis zones are allowed.")
    if not zones or any(type(z) is not int or z not in (0, 1, *range(10, 20)) for z in zones):
        raise ValueError("Only verified chassis zones are allowed.")
    if len(zones) > 26:
        raise ValueError("Too many zones for a single packet.")
    if (type(rgb) is not tuple or len(rgb) != 3
            or any(type(value) is not int or not 0 <= value <= 255 for value in rgb)):
        raise ValueError("Invalid chassis RGB value.")
    count = len(zones)
    header = bytes((0, 3, 0x27, *rgb, (count >> 8) & 0xFF, count & 0xFF, *zones))
    return header + bytes(34 - len(header))


def control_packet(kind):
    if kind not in (1, 3, 4):
        raise ValueError("Only new, finish/play and remove controls are allowed.")
    return bytes((0, 3, 0x21, 0, kind, 0xff, 0xff)) + bytes(27)




def protected_fd(path, flags, mode=0o600):
    descriptor = os.open(path, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
    try:
        meta = os.fstat(descriptor)
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid != 0 or meta.st_mode & 0o077 or meta.st_nlink != 1:
            raise RuntimeError("Unsafe LED lock file.")
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def find_device(sys_root=Path("/sys")):
    if ((sys_root / "class/dmi/id/product_name").read_text().strip() != "Alienware x17 R1"
            or (sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0"):
        raise RuntimeError("Machine/BIOS differs from the reviewed hardware.")
    candidates = []
    for node in (sys_root / "class/hidraw").iterdir():
        if not re.fullmatch(r"hidraw[0-9]+", node.name):
            continue
        fields = dict(line.split("=", 1) for line in (node / "device/uevent").read_text().splitlines() if "=" in line)
        if fields.get("HID_ID") == "0003:0000187C:00000550":
            if "3-4:1.0" not in (node / "device").resolve().parts:
                raise RuntimeError("Controller is not on the reviewed internal USB interface.")
            if hashlib.sha256((node / "device/report_descriptor").read_bytes()).hexdigest() != DESCRIPTOR_HASH:
                raise RuntimeError("Unexpected chassis report descriptor.")
            candidates.append(node)
    if len(candidates) != 1:
        raise RuntimeError("Exactly one reviewed chassis controller is required.")
    return candidates[0]


def reject_competing_handles(device_number, deadline):
    for process in Path("/proc").iterdir():
        if not process.name.isdigit() or int(process.name) == os.getpid():
            continue
        try:
            for handle in (process / "fd").iterdir():
                if time.monotonic() >= deadline:
                    raise RuntimeError("LED competing-handle scan deadline exceeded.")
                try:
                    meta = handle.stat()
                except FileNotFoundError:
                    continue
                if stat.S_ISCHR(meta.st_mode) and meta.st_rdev == device_number:
                    raise RuntimeError(f"Chassis controller already open by PID {process.name}.")
        except (FileNotFoundError, ProcessLookupError):
            continue
        # Permission errors fail closed rather than silently skipping a controller.


class ChassisPort:
    def __init__(self):
        self.fd = None
        try:
            node = find_device()
            expected = tuple(int(value) for value in (node / "dev").read_text().strip().split(":"))
            self.fd = os.open("/dev/" + node.name, os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
            meta = os.fstat(self.fd)
            if (not stat.S_ISCHR(meta.st_mode) or meta.st_uid != 0 or meta.st_mode & 0o022
                    or (os.major(meta.st_rdev), os.minor(meta.st_rdev)) != expected):
                raise RuntimeError("Opened HID node does not match discovered chassis.")
            info = bytearray(8)
            fcntl.ioctl(self.fd, 0x80084803, info, True)  # HIDIOCGRAWINFO, cached identity only.
            if struct.unpack("Ihh", info) != (3, 0x187C, 0x0550) or find_device() != node:
                raise RuntimeError("Opened controller identity changed.")
            reject_competing_handles(meta.st_rdev, time.monotonic() + 3)
        except BaseException:
            self.close()
            raise

    def send_control_output(self, report, timeout=0.0):
        value = bytearray(report)
        # HIDIOCSOUTPUT(34): SET_REPORT OUTPUT over USB control endpoint.
        sent = fcntl.ioctl(self.fd, 0xC022480B, value, True)
        response = b""
        if timeout > 0:
            if select.select([self.fd], [], [], timeout)[0]:
                response = os.read(self.fd, 64)
        elif select.select([self.fd], [], [], 0.0)[0]:
            response = os.read(self.fd, 64)
        return dict(host_output_bytes=34, ioctl_return=sent,
                    input_report_hex=response.hex(), color_verified=False)

    def status(self):
        value = bytearray(34)
        returned = fcntl.ioctl(self.fd, 0xC022480A, value, True)  # HIDIOCGINPUT(34)
        return dict(ioctl_return=returned, status_code=value[2], input_report_hex=value.hex())

    def set_applied_colors(self, colors, deadline):
        color_groups = {}
        for zone, rgb in colors:
            color_groups.setdefault(rgb, []).append(zone)

        reports = [control_packet(4), control_packet(1)]
        for rgb, zones in color_groups.items():
            reports.append(applied_packet(rgb, tuple(zones) if len(zones) > 1 else zones[0]))
        reports.append(control_packet(3))
        acknowledgements = []
        for report in reports:
            if time.monotonic() >= deadline:
                raise RuntimeError("LED session deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

    def set_stream_frame(self, colors, deadline):
        """Streaming frame setter: updates color registers and latches atomically without clearing."""
        color_groups = {}
        for zone, rgb in colors:
            color_groups.setdefault(rgb, []).append(zone)

        reports = []
        for rgb, zones in color_groups.items():
            reports.append(applied_packet(rgb, tuple(zones) if len(zones) > 1 else zones[0]))
        reports.append(control_packet(3))
        acknowledgements = []
        for report in reports:
            if time.monotonic() >= deadline:
                raise RuntimeError("LED session deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

    def set_effect_packets(self, packets, deadline):
        acknowledgements = []
        for report in packets:
            if time.monotonic() >= deadline:
                raise RuntimeError("LED effect deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


ALL_CHASSIS_ZONES = (0, 1, *range(10, 20))


def unique_json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate LED payload key.")
        result[key] = value
    return result


def read_latest_stream_line(stream, max_bytes: int, too_large_msg: str) -> str | None:
    """Read the newest queued non-empty stream line; return None on EOF or STOP/QUIT/EXIT."""
    while True:
        line = stream.readline(max_bytes + 1)
        if len(line) > max_bytes:
            raise ValueError(too_large_msg)
        if not line:
            return None
        line = line.strip()
        if not line:
            continue
        if line in ("STOP", "QUIT", "EXIT"):
            return None
        if hasattr(stream, "fileno"):
            while True:
                try:
                    ready = bool(select.select([stream], [], [], 0.0)[0])
                except (OSError, ValueError):
                    break
                if not ready:
                    break
                next_line = stream.readline(max_bytes + 1)
                if len(next_line) > max_bytes:
                    raise ValueError(too_large_msg)
                if not next_line:
                    break
                next_stripped = next_line.strip()
                if next_stripped in ("STOP", "QUIT", "EXIT"):
                    return None
                if next_stripped:
                    line = next_stripped
        return line


def _read_applied_colors(stream):
    raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("LED payload is too large.")
    data = json.loads(raw, object_pairs_hook=unique_json_pairs)
    if set(data) != {"colors"} or type(data["colors"]) is not list:
        raise ValueError("Invalid LED payload schema.")
    colors = tuple((item[0], tuple(item[1:])) for item in data["colors"]
                   if type(item) is list and len(item) == 4)
    if len(colors) != len(data["colors"]):
        raise ValueError("Invalid LED color entry.")
    zones = tuple(zone for zone, _rgb in colors)
    valid_regions = tuple(zone for zone in ALL_CHASSIS_ZONES
                          if zone in zones)
    if (not zones or zones != valid_regions
            or (any(zone in zones for zone in range(10, 20))
                and not all(zone in zones for zone in range(10, 20)))):
        raise ValueError("A complete reviewed chassis region is required.")
    for zone, rgb in colors:
        applied_packet(rgb, zone)
    return colors


def _validate_single_effect_dict(data):
    allowed_keys = {"effect", "zone", "color", "color_b", "tempo"}
    if not isinstance(data, dict) or not set(data).issubset(allowed_keys) or "effect" not in data or "zone" not in data:
        raise ValueError("Invalid LED effect payload schema.")
    effect = data["effect"]
    if effect not in ("morph", "breathing", "spectrum", "pulse", "rainbow"):
        raise ValueError("Unsupported chassis effect type.")
    zone = data["zone"]
    stadium_tuple = tuple(range(10, 20))
    if zone == "stadium":
        valid_zone = stadium_tuple
    elif isinstance(zone, (tuple, list)) and tuple(zone) == stadium_tuple:
        valid_zone = stadium_tuple
    elif type(zone) is int and zone in (0, 1, *range(10, 20)):
        valid_zone = zone
    else:
        raise ValueError("Only verified power (0), logo (1), or stadium (10..19, 'stadium') zones are allowed for hardware effects.")
    color = data.get("color", [255, 255, 255])
    if (type(color) not in (list, tuple) or len(color) != 3
            or any(type(c) is not int or not 0 <= c <= 255 for c in color)):
        raise ValueError("Invalid effect color RGB.")
    color_b = data.get("color_b", [0, 0, 255])
    if (type(color_b) not in (list, tuple) or len(color_b) != 3
            or any(type(c) is not int or not 0 <= c <= 255 for c in color_b)):
        raise ValueError("Invalid effect color_b RGB.")
    tempo = data.get("tempo", 100)
    if type(tempo) is not int or not 1 <= tempo <= 255:
        raise ValueError("Invalid effect tempo.")
    return dict(effect=effect, zone=valid_zone, color=tuple(color), color_b=tuple(color_b), tempo=tempo)


def _read_applied_effect(stream):
    raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("LED effect payload is too large.")
    data = json.loads(raw, object_pairs_hook=unique_json_pairs)
    if isinstance(data, dict) and "effects" in data:
        allowed_top = {"effects", "static_colors", "effect"}
        if not set(data).issubset(allowed_top) or type(data["effects"]) is not list or not (1 <= len(data["effects"]) <= 12):
            raise ValueError("Invalid composite LED effect payload schema.")
        effects = tuple(_validate_single_effect_dict(item) for item in data["effects"])
        raw_static = data.get("static_colors", [])
        if type(raw_static) is not list:
            raise ValueError("Invalid static_colors list.")
        static_colors = tuple(
            (item[0], tuple(item[1:])) for item in raw_static
            if type(item) is list and len(item) == 4
        )
        if len(static_colors) != len(raw_static):
            raise ValueError("Invalid static color entry.")
        for z, rgb in static_colors:
            applied_packet(rgb, z)
        # Dry-run packet assembly to reject duplicate/overlapping zones before opening hardware
        build_composite_session_packets(effects, static_colors)
        anim_zones = []
        for item in effects:
            for z, _act in build_zone_actions(item["zone"], item["effect"], item["color"], item["color_b"], item["tempo"]):
                anim_zones.append(z)
        primary_effect = data.get("effect", effects[-1]["effect"])
        if primary_effect not in ("morph", "breathing", "spectrum", "pulse", "rainbow"):
            raise ValueError("Unsupported primary effect type.")
        return dict(
            composite=True,
            effects=effects,
            static_colors=static_colors,
            zone=anim_zones,
            effect=primary_effect,
        )
    return _validate_single_effect_dict(data)


def apply_effect(port, effect_params, monotonic=time.monotonic):
    result = dict(operation="chassis-apply-effect", zone=effect_params["zone"],
                  effect=effect_params["effect"], ack_count=0, color_verified=False, error="")
    try:
        status = port.status()
        if status["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        if effect_params.get("composite"):
            packets = build_composite_session_packets(
                effect_params["effects"], effect_params.get("static_colors", ())
            )
        else:
            eff = effect_params["effect"]
            z = effect_params["zone"]
            c = effect_params["color"]
            t = effect_params["tempo"]
            if eff == "breathing":
                packets = build_breathing_packets(z, c, tempo=t)
            elif eff == "morph":
                packets = build_morph_packets(z, c, effect_params["color_b"], tempo=t)
            elif eff == "spectrum":
                packets = build_spectrum_packets(z, tempo=t)
            elif eff == "pulse":
                packets = build_pulse_packets(z, c, tempo=t)
            elif eff == "rainbow":
                packets = build_rainbow_packets(z, tempo=t)
            else:
                raise ValueError(f"Unknown effect: {eff}")
        result["ack_count"] = len(port.set_effect_packets(packets, monotonic() + 5))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def apply_frame(port, colors, monotonic=time.monotonic):
    result = dict(operation="chassis-apply-frame", zones=[zone for zone, _rgb in colors],
                  ack_count=0, color_verified=False, error="")
    try:
        status = port.status()
        if status["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        result["ack_count"] = len(port.set_applied_colors(colors, monotonic() + 5))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def stream_frames(port, stream=sys.stdin, monotonic=time.monotonic, emit=lambda _event: None):
    result = dict(operation="chassis-stream-frames", frame_count=0, error="")
    try:
        emit({"event": "ready", "stream": "chassis"})
        while True:
            line = read_latest_stream_line(
                stream, MAX_STREAM_LINE_BYTES, "Chassis LED stream frame is too large."
            )
            if line is None:
                break
            try:
                data = json.loads(line)
                if not isinstance(data, dict) or "colors" not in data:
                    continue
                raw_colors = data["colors"]
                if type(raw_colors) is not list:
                    continue
                colors = tuple((item[0], tuple(item[1:])) for item in raw_colors
                               if type(item) is list and len(item) == 4)
                zones = tuple(zone for zone, _rgb in colors)
                if (len(colors) != len(raw_colors)
                        or zones not in ((0,), (1,), tuple(range(10, 20)), ALL_CHASSIS_ZONES)):
                    continue
                for zone, rgb in colors:
                    applied_packet(rgb, zone)
            except (ValueError, TypeError, KeyError):
                continue
            if hasattr(port, "set_stream_frame"):
                port.set_stream_frame(colors, monotonic() + 5.0)
            else:
                port.set_applied_colors(colors, monotonic() + 5.0)
            result["frame_count"] += 1
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if os.geteuid() != 0 or args not in (["check"], [APPLY_COMMAND], [EFFECT_COMMAND],
                                         [STREAM_COMMAND]):
        return 64
    lock = None
    port = None
    try:
        lock = protected_fd("/run/awcc-x17r1-led.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + 10
        colors = _read_applied_colors(sys.stdin) if args == [APPLY_COMMAND] else None
        effect_params = _read_applied_effect(sys.stdin) if args == [EFFECT_COMMAND] else None
        if colors is not None and tuple(zone for zone, _ in colors) != ALL_CHASSIS_ZONES:
            raise ValueError("Chassis state must include all zones before replacing the slot.")
        if effect_params is not None:
            if not effect_params.get("composite"):
                raise ValueError("Chassis state must include all zones before replacing the slot.")
            covered = set(effect_params["zone"]) | {zone for zone, _ in effect_params["static_colors"]}
            if covered != set(ALL_CHASSIS_ZONES):
                raise ValueError("Chassis state must include all zones before replacing the slot.")
        port = ChassisPort()
        if time.monotonic() >= deadline:
            raise RuntimeError("Preflight expired before any LED write.")
        if args == ["check"]:
            result = dict(operation="led-preflight", hardware_writes=False, mapping_verified=False)
        else:
            def interrupted(_number, _frame):
                raise RuntimeError("Interrupted; automatic recovery was not requested.")
            for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(number, interrupted)
            if args == [APPLY_COMMAND]:
                result = apply_frame(port, colors)
                result["transport"] = "api4-control-session"
            elif args == [EFFECT_COMMAND]:
                result = apply_effect(port, effect_params)
                result["transport"] = "api4-control-session"
            else:
                result = stream_frames(port, sys.stdin, emit=lambda event: print(json.dumps(event), flush=True))
                result["transport"] = "api4-control-session"
        print(json.dumps(result), flush=True)
        return 1 if result.get("error") else 0
    except (OSError, RuntimeError, ValueError, TypeError) as exc:
        print(json.dumps(dict(error=str(exc), hardware_state="not verified")), flush=True)
        return 1
    finally:
        if port is not None:
            port.close()
        if lock is not None:
            os.close(lock)


if __name__ == "__main__":
    raise SystemExit(main())
