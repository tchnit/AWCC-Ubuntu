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
    build_morph_packets,
    build_pulse_packets,
    build_rainbow_packets,
    build_spectrum_packets,
)

COMMAND = "test-lid-cyan-3s-violet-fallback"
CONTROL_OUTPUT_COMMAND = "test-lid-control-output-cyan-3s-violet-fallback"
SESSION_COMMAND = "test-api4-session-lid-cyan-3s-violet-fallback"
POWER_COMMAND = "test-api4-power-cyan-3s-violet-fallback"
RGB_COMMAND = "test-api4-front-logo-rgb-2s-violet-fallback"
STADIUM_COMMAND = "test-api4-stadium-10-19-red-sweep-violet-logo-fallback"
STADIUM_PALETTE_COMMAND = "test-api4-stadium-10-19-fixed-palette"
LOGO_MORPH_COMMAND = "test-api4-logo-red-blue-morph-no-recovery"
POWER_MORPH_COMMAND = "test-api4-power-red-blue-morph-no-recovery"
LOGO_RED_GREEN_MORPH_COMMAND = "test-api4-logo-red-green-morph-no-recovery"
POWER_RED_GREEN_MORPH_COMMAND = "test-api4-power-red-green-morph-no-recovery"
APPLY_COMMAND = "apply-chassis-frame"
EFFECT_COMMAND = "apply-chassis-effect"
STREAM_COMMAND = "stream-chassis-frames"
CYAN = (32, 96, 128)
VIOLET = (96, 64, 128)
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


def packet(rgb, zone=1):
    if rgb not in (CYAN, VIOLET, RED, GREEN, BLUE, *(rgb for _zone, rgb in STADIUM_PALETTE)):
        raise ValueError("Only the fixed trial colors are allowed.")
    if zone not in (0, 1, *range(10, 20)):
        raise ValueError("Only the reviewed chassis trial zones are allowed.")
    return bytes((0, 3, 0x27, *rgb, 0, 1, zone)) + bytes(25)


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


def logo_morph_packets(zone=1, color_a=(255, 0, 0), color_b=(0, 0, 255)):
    """Fixed volatile API-v4 morph; no save/default/startup opcode."""
    if zone not in (0, 1):
        raise ValueError("Only verified power (0) and logo (1) zones are allowed.")
    def padded(values):
        return bytes(values) + bytes(34 - len(values))

    actions = (
        2, 7, 0xCF, 0, 0x64, *color_a,
        2, 7, 0xCF, 0, 0x64, *color_b,
    )
    return (
        control_packet(4),
        control_packet(1),
        padded((0, 3, 0x23, 1, 0, 1, zone)),
        padded((0, 3, 0x24, *actions)),
        control_packet(3),
    )


def power_morph_packets():
    return logo_morph_packets(zone=0)


def logo_red_green_morph_packets():
    return logo_morph_packets(zone=1, color_a=(255, 0, 0), color_b=(0, 255, 0))


def power_red_green_morph_packets():
    return logo_morph_packets(zone=0, color_a=(255, 0, 0), color_b=(0, 255, 0))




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
            or (sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0"
            or os.uname().release != "7.0.0-38-generic"):
        raise RuntimeError("Machine/BIOS/kernel differs from the reviewed trial.")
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

    def set_color(self, rgb):
        value = packet(rgb)
        if os.write(self.fd, value) != len(value):
            raise RuntimeError("Short HID write; no retry.")
        response = b""
        if select.select([self.fd], [], [], .2)[0]:
            response = os.read(self.fd, 64)
        return dict(host_write_bytes=34, input_report_hex=response.hex(), color_verified=False)

    def set_color_control_output(self, rgb):
        return self.send_control_output(packet(rgb))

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

    def set_session_color(self, rgb, deadline, zone=1):
        acknowledgements = []
        for report in (control_packet(4), control_packet(1), packet(rgb, zone), control_packet(3)):
            if time.monotonic() >= deadline:
                raise RuntimeError("LED session deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

    def set_session_colors(self, colors, deadline):
        reports = [control_packet(4), control_packet(1)]
        reports.extend(packet(rgb, zone) for zone, rgb in colors)
        reports.append(control_packet(3))
        acknowledgements = []
        for report in reports:
            if time.monotonic() >= deadline:
                raise RuntimeError("LED session deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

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

    def set_logo_morph(self, deadline):
        acknowledgements = []
        for report in logo_morph_packets():
            if time.monotonic() >= deadline:
                raise RuntimeError("LED morph deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

    def set_power_morph(self, deadline):
        acknowledgements = []
        for report in power_morph_packets():
            if time.monotonic() >= deadline:
                raise RuntimeError("LED morph deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

    def set_logo_red_green_morph(self, deadline):
        acknowledgements = []
        for report in logo_red_green_morph_packets():
            if time.monotonic() >= deadline:
                raise RuntimeError("LED morph deadline exceeded.")
            acknowledgements.append(self.send_control_output(report))
        return acknowledgements

    def set_power_red_green_morph(self, deadline):
        acknowledgements = []
        for report in power_red_green_morph_packets():
            if time.monotonic() >= deadline:
                raise RuntimeError("LED morph deadline exceeded.")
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


def trial(port, sleep=time.sleep, emit=lambda event: None, set_color=None):
    if set_color is None:
        set_color = port.set_color
    def notify(event):
        try:
            emit(event)
        except OSError:
            pass  # Lost client/log output must not prevent fallback.
    result = dict(operation="led-lid-trial", target_candidate=1, color_verified=False,
                  original_state_restored=False, fallback_sent=False, error="")
    attempted = False
    try:
        notify(dict(event="cyan-attempt", rgb=CYAN))
        attempted = True
        result["cyan_ack"] = set_color(CYAN)
        notify(dict(event="cyan-host-ack", detail=result["cyan_ack"]))
        sleep(3)
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    finally:
        if attempted:
            # Do not interrupt the process responsible for attempting fallback.
            notify(dict(event="violet-fallback-attempt", rgb=VIOLET))
            try:
                result["fallback_ack"] = set_color(VIOLET)
                result["fallback_sent"] = True
            except (Exception, KeyboardInterrupt) as exc:
                result["error"] += f" Fallback failed: {exc}"
    return result


def api4_session_trial(port, sleep=time.sleep, emit=lambda event: None, monotonic=time.monotonic):
    def notify(event):
        try:
            emit(event)
        except OSError:
            pass
    result = dict(operation="led-api4-session-trial", target_candidate=1,
                  color_verified=False, original_state_restored=False,
                  fallback_sent=False, error="")
    attempted = False
    try:
        result["initial_status"] = port.status()
        if result["initial_status"]["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        notify(dict(event="cyan-session-attempt", rgb=CYAN))
        attempted = True
        result["cyan_ack"] = port.set_session_color(CYAN, monotonic() + 3)
        sleep(3)
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    finally:
        if attempted:
            notify(dict(event="violet-session-fallback-attempt", rgb=VIOLET))
            try:
                result["fallback_ack"] = port.set_session_color(VIOLET, monotonic() + 3)
                result["fallback_sent"] = True
            except (Exception, KeyboardInterrupt) as exc:
                result["error"] += f" Fallback failed: {exc}"
    return result


def api4_power_trial(port, sleep=time.sleep, emit=lambda event: None, monotonic=time.monotonic):
    def notify(event):
        try:
            emit(event)
        except OSError:
            pass
    result = dict(operation="led-api4-power-button-trial", target_candidate=0,
                  color_verified=False, original_state_restored=False,
                  fallback_sent=False, error="")
    attempted = False
    try:
        result["initial_status"] = port.status()
        if result["initial_status"]["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        notify(dict(event="cyan-power-session-attempt", zone=0, rgb=CYAN))
        attempted = True
        result["cyan_ack"] = port.set_session_color(CYAN, monotonic() + 3, zone=0)
        sleep(3)
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    finally:
        if attempted:
            notify(dict(event="violet-power-fallback-attempt", zone=0, rgb=VIOLET))
            try:
                result["fallback_ack"] = port.set_session_color(VIOLET, monotonic() + 3, zone=0)
                result["fallback_sent"] = True
            except (Exception, KeyboardInterrupt) as exc:
                result["error"] += f" Fallback failed: {exc}"
    return result


def api4_rgb_trial(port, sleep=time.sleep, emit=lambda event: None, monotonic=time.monotonic):
    def notify(event):
        try:
            emit(event)
        except OSError:
            pass
    result = dict(operation="led-api4-front-logo-rgb-trial", target_candidate=1,
                  color_verified=False, original_state_restored=False,
                  fallback_sent=False, phases=[], error="")
    attempted = False
    try:
        result["initial_status"] = port.status()
        if result["initial_status"]["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        for name, rgb in (("red", RED), ("green", GREEN), ("blue", BLUE)):
            notify(dict(event=f"{name}-session-attempt", rgb=rgb))
            attempted = True
            result["phases"].append(dict(name=name,
                                          ack=port.set_session_color(rgb, monotonic() + 3)))
            sleep(2)
    except (Exception, KeyboardInterrupt, OSError) as exc:
        result["error"] = str(exc) or type(exc).__name__
    finally:
        if attempted:
            notify(dict(event="violet-session-fallback-attempt", rgb=VIOLET))
            try:
                result["fallback_ack"] = port.set_session_color(VIOLET, monotonic() + 3)
                result["fallback_sent"] = True
            except (Exception, KeyboardInterrupt) as exc:
                result["error"] += f" Fallback failed: {exc}"
    return result


def api4_stadium_trial(port, sleep=time.sleep, emit=lambda event: None, monotonic=time.monotonic):
    def notify(event):
        try:
            emit(event)
        except OSError:
            pass
    result = dict(operation="led-api4-stadium-zone-sweep", zones=list(range(10, 20)),
                  color_verified=False, original_state_restored=False,
                  fallback_sent=False, phases=[], error="")
    attempted = False
    try:
        result["initial_status"] = port.status()
        if result["initial_status"]["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        for zone in range(10, 20):
            notify(dict(event="stadium-zone-attempt", zone=zone, rgb=RED))
            attempted = True
            result["phases"].append(dict(zone=zone,
                                          ack=port.set_session_color(RED, monotonic() + 3, zone)))
            sleep(2)
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    finally:
        if attempted:
            notify(dict(event="violet-logo-fallback-attempt", zone=1, rgb=VIOLET))
            try:
                result["fallback_ack"] = port.set_session_color(VIOLET, monotonic() + 3, 1)
                result["fallback_sent"] = True
            except (Exception, KeyboardInterrupt) as exc:
                result["error"] += f" Fallback failed: {exc}"
    return result


def api4_stadium_palette_trial(port, emit=lambda event: None, monotonic=time.monotonic):
    result = dict(operation="led-api4-stadium-fixed-palette",
                  palette=[dict(zone=zone, rgb=rgb) for zone, rgb in STADIUM_PALETTE],
                  color_verified=False, original_state_restored=False,
                  palette_sent=False, fallback_sent=False, error="")
    attempted = False
    try:
        result["initial_status"] = port.status()
        if result["initial_status"]["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        try:
            emit(dict(event="stadium-fixed-palette-attempt", palette=result["palette"]))
        except OSError:
            pass
        attempted = True
        result["palette_ack"] = port.set_session_colors(STADIUM_PALETTE, monotonic() + 5)
        result["palette_sent"] = True
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
        if attempted:
            try:
                emit(dict(event="violet-logo-fallback-attempt", zone=1, rgb=VIOLET))
            except OSError:
                pass
            try:
                result["fallback_ack"] = port.set_session_color(VIOLET, monotonic() + 3, 1)
                result["fallback_sent"] = True
            except (Exception, KeyboardInterrupt) as fallback_exc:
                result["error"] += f" Fallback failed: {fallback_exc}"
    return result


ALL_CHASSIS_ZONES = (0, 1, *range(10, 20))


def _read_applied_colors(stream):
    raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("LED payload is too large.")
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate LED payload key.")
            result[key] = value
        return result
    data = json.loads(raw, object_pairs_hook=object_pairs)
    if set(data) != {"colors"} or type(data["colors"]) is not list:
        raise ValueError("Invalid LED payload schema.")
    colors = tuple((item[0], tuple(item[1:])) for item in data["colors"]
                   if type(item) is list and len(item) == 4)
    if len(colors) != len(data["colors"]):
        raise ValueError("Invalid LED color entry.")
    zones = tuple(zone for zone, _rgb in colors)
    if zones not in ((0,), (1,), tuple(range(10, 20)), ALL_CHASSIS_ZONES):
        raise ValueError("A complete reviewed chassis region is required.")
    for zone, rgb in colors:
        applied_packet(rgb, zone)
    return colors


def _read_applied_effect(stream):
    raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("LED effect payload is too large.")
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate LED payload key.")
            result[key] = value
        return result
    data = json.loads(raw, object_pairs_hook=object_pairs)
    allowed_keys = {"effect", "zone", "color", "color_b", "tempo"}
    if not isinstance(data, dict) or not set(data).issubset(allowed_keys) or "effect" not in data or "zone" not in data:
        raise ValueError("Invalid LED effect payload schema.")
    effect = data["effect"]
    if effect not in ("morph", "breathing", "spectrum", "pulse", "rainbow"):
        raise ValueError("Unsupported chassis effect type.")
    zone = data["zone"]
    stadium_tuple = tuple(range(10, 20))
    if zone == "stadium" or zone == -1:
        valid_zone = stadium_tuple
    elif isinstance(zone, (tuple, list)):
        t_zone = tuple(zone)
        if t_zone != stadium_tuple and any(type(z) is not int or z not in (0, 1, *range(10, 20)) for z in t_zone):
            raise ValueError("Only verified power (0), logo (1), or stadium (10..19, 'stadium') zones are allowed for hardware effects.")
        valid_zone = t_zone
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


def apply_effect(port, effect_params, monotonic=time.monotonic):
    result = dict(operation="chassis-apply-effect", zone=effect_params["zone"],
                  effect=effect_params["effect"], ack_count=0, color_verified=False, error="")
    try:
        status = port.status()
        if status["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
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


def stream_frames(port, stream=sys.stdin, monotonic=time.monotonic):
    result = dict(operation="chassis-stream-frames", frame_count=0, error="")
    try:
        while True:
            line = stream.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue
            if line in ("STOP", "QUIT", "EXIT"):
                break
            if hasattr(stream, "fileno"):
                try:
                    while select.select([stream], [], [], 0.0)[0]:
                        next_line = stream.readline()
                        if not next_line:
                            break
                        line = next_line.strip()
                        if line in ("STOP", "QUIT", "EXIT"):
                            return result
                except (OSError, ValueError):
                    pass
            try:
                data = json.loads(line)
                if not isinstance(data, dict) or "colors" not in data:
                    continue
                raw_colors = data["colors"]
                colors = tuple((item[0], tuple(item[1:])) for item in raw_colors
                               if type(item) is list and len(item) == 4)
                if len(colors) == len(raw_colors) and all(zone in (0, 1, *range(10, 20)) for zone, _ in colors):
                    if hasattr(port, "set_stream_frame"):
                        port.set_stream_frame(colors, monotonic() + 5.0)
                    else:
                        port.set_applied_colors(colors, monotonic() + 5.0)
                    result["frame_count"] += 1
            except Exception:
                pass
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def api4_logo_morph_trial(port, monotonic=time.monotonic):
    result = dict(operation="led-api4-logo-red-blue-morph", target=1,
                  ack_count=0, effect_verified=False, recovery_requested=False,
                  persistence_requested=False, error="")
    try:
        status = port.status()
        if status["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        result["ack_count"] = len(port.set_logo_morph(monotonic() + 5))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def api4_power_morph_trial(port, monotonic=time.monotonic):
    result = dict(operation="led-api4-power-red-blue-morph", target=0,
                  ack_count=0, effect_verified=False, recovery_requested=False,
                  persistence_requested=False, error="")
    try:
        status = port.status()
        if status["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        result["ack_count"] = len(port.set_power_morph(monotonic() + 5))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def api4_logo_red_green_morph_trial(port, monotonic=time.monotonic):
    result = dict(operation="led-api4-logo-red-green-morph", target=1,
                  ack_count=0, effect_verified=False, recovery_requested=False,
                  persistence_requested=False, error="")
    try:
        status = port.status()
        if status["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        result["ack_count"] = len(port.set_logo_red_green_morph(monotonic() + 5))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def api4_power_red_green_morph_trial(port, monotonic=time.monotonic):
    result = dict(operation="led-api4-power-red-green-morph", target=0,
                  ack_count=0, effect_verified=False, recovery_requested=False,
                  persistence_requested=False, error="")
    try:
        status = port.status()
        if status["status_code"] == 34:
            raise RuntimeError("Controller reports API v4 busy status 34.")
        result["ack_count"] = len(port.set_power_red_green_morph(monotonic() + 5))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if os.geteuid() != 0 or args not in (["check"], [COMMAND], [CONTROL_OUTPUT_COMMAND],
                                         [SESSION_COMMAND], [POWER_COMMAND], [RGB_COMMAND],
                                         [STADIUM_COMMAND], [STADIUM_PALETTE_COMMAND],
                                         [LOGO_MORPH_COMMAND], [POWER_MORPH_COMMAND],
                                         [LOGO_RED_GREEN_MORPH_COMMAND],
                                         [POWER_RED_GREEN_MORPH_COMMAND], [APPLY_COMMAND],
                                         [EFFECT_COMMAND], [STREAM_COMMAND]):
        return 64
    lock = None
    port = None
    try:
        lock = protected_fd("/run/awcc-x17r1-led.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + 10
        colors = _read_applied_colors(sys.stdin) if args == [APPLY_COMMAND] else None
        effect_params = _read_applied_effect(sys.stdin) if args == [EFFECT_COMMAND] else None
        port = ChassisPort()
        if time.monotonic() >= deadline:
            raise RuntimeError("Preflight expired before any LED write.")
        if args == ["check"]:
            result = dict(operation="led-preflight", hardware_writes=False, mapping_verified=False)
        else:
            def interrupted(_number, _frame):
                if args in ([APPLY_COMMAND], [EFFECT_COMMAND], [LOGO_MORPH_COMMAND],
                            [POWER_MORPH_COMMAND], [LOGO_RED_GREEN_MORPH_COMMAND],
                            [POWER_RED_GREEN_MORPH_COMMAND], [STREAM_COMMAND]):
                    raise RuntimeError("Interrupted; automatic recovery was not requested.")
                raise RuntimeError("Interrupted; attempting violet fallback.")
            def emit(event):
                if event["event"] in ("violet-fallback-attempt", "violet-session-fallback-attempt",
                                      "violet-logo-fallback-attempt", "violet-power-fallback-attempt"):
                    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                        signal.signal(number, signal.SIG_IGN)
                print(json.dumps(event), flush=True)
            for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(number, interrupted)
            if args == [LOGO_MORPH_COMMAND]:
                result = api4_logo_morph_trial(port)
                result["transport"] = "api4-control-session"
            elif args == [LOGO_RED_GREEN_MORPH_COMMAND]:
                result = api4_logo_red_green_morph_trial(port)
                result["transport"] = "api4-control-session"
            elif args == [POWER_MORPH_COMMAND]:
                result = api4_power_morph_trial(port)
                result["transport"] = "api4-control-session"
            elif args == [POWER_RED_GREEN_MORPH_COMMAND]:
                result = api4_power_red_green_morph_trial(port)
                result["transport"] = "api4-control-session"
            elif args == [APPLY_COMMAND]:
                result = apply_frame(port, colors)
                result["transport"] = "api4-control-session"
            elif args == [EFFECT_COMMAND]:
                result = apply_effect(port, effect_params)
                result["transport"] = "api4-control-session"
            elif args == [STREAM_COMMAND]:
                result = stream_frames(port, sys.stdin)
                result["transport"] = "api4-control-session"
            elif args == [STADIUM_PALETTE_COMMAND]:
                result = api4_stadium_palette_trial(port, emit=emit)
                result["transport"] = "api4-control-session"
            elif args == [STADIUM_COMMAND]:
                result = api4_stadium_trial(port, emit=emit)
                result["transport"] = "api4-control-session"
            elif args == [RGB_COMMAND]:
                result = api4_rgb_trial(port, emit=emit)
                result["transport"] = "api4-control-session"
            elif args == [SESSION_COMMAND]:
                result = api4_session_trial(port, emit=emit)
                result["transport"] = "api4-control-session"
            elif args == [POWER_COMMAND]:
                result = api4_power_trial(port, emit=emit)
                result["transport"] = "api4-control-session"
            else:
                setter = port.set_color_control_output if args == [CONTROL_OUTPUT_COMMAND] else port.set_color
                result = trial(port, emit=emit, set_color=setter)
                result["transport"] = "control-output" if args == [CONTROL_OUTPUT_COMMAND] else "interrupt-out"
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
