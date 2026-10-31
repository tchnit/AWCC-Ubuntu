"""Bounded trials and one-frame writes for the reviewed x17 R1 BABC keyboard."""
from __future__ import annotations

import colorsys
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

from .led_helper import protected_fd, reject_competing_handles


COMMAND = "test-babc-photo-map-3x15s-cyan-final"
HIGH_COMMAND = "test-babc-photo-map-96-135-3x15s-cyan-0-135-final"
UNIQUE_COMMAND = "test-babc-unique-0-135-15s-cyan-final"
UNIQUE_NO_RECOVERY_COMMAND = "test-babc-unique-0-135-no-recovery"
APPLY_COMMAND = "apply-babc-frame"
STREAM_COMMAND = "stream-babc-frames"
DESCRIPTOR_HASH = "b552e49c3a7ed64aba7c2f1889a2563b17bf80ad270430ad4d5954237c9bb24f"
REPORT_SIZE = 64
HIDIOCSFEATURE_64 = 0xC0404806
HOLD_SECONDS = 15
CANDIDATE_IDS = tuple(range(96))
HIGH_CANDIDATE_IDS = tuple(range(96, 136))
RECOVERY_IDS = tuple(range(136))
PALETTE = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255))
CYAN = (0, 255, 255)
PHOTO_FRAMES = tuple(
    tuple((index, PALETTE[(index // (len(PALETTE) ** frame)) % len(PALETTE)])
          for index in CANDIDATE_IDS)
    for frame in range(3)
)
CYAN_FRAME = tuple((index, CYAN) for index in CANDIDATE_IDS)
HIGH_PHOTO_FRAMES = tuple(
    tuple((index, PALETTE[((index - HIGH_CANDIDATE_IDS[0])
                           // (len(PALETTE) ** frame)) % len(PALETTE)])
          for index in HIGH_CANDIDATE_IDS)
    for frame in range(3)
)
FULL_CYAN_FRAME = tuple((index, CYAN) for index in RECOVERY_IDS)
UNIQUE_COLORS = tuple(
    tuple(round(channel * 255) for channel in
          colorsys.hsv_to_rgb((index + 0.5) / len(RECOVERY_IDS), 1, 1))
    for index in RECOVERY_IDS
)
UNIQUE_FRAME = tuple(zip(RECOVERY_IDS, UNIQUE_COLORS))
VERIFIED_IDS = (
    *range(16), *range(20, 33), 34, 19, 40, *range(42, 54), 55, 16,
    60, *range(62, 73), 74, 18, 80, *range(83, 93), 94, 114, 17,
    100, 101, 103, 104, 111, 109, 112, 133, 134, 135,
)


def report(*payload):
    if len(payload) > REPORT_SIZE - 1 or any(not 0 <= value <= 255 for value in payload):
        raise ValueError("Invalid fixed API-v5 report payload.")
    return bytes((0xCC, *payload)) + bytes(REPORT_SIZE - 1 - len(payload))


def color_reports(colors, allow_applied=False):
    if allow_applied:
        if tuple(index for index, _rgb in colors) != VERIFIED_IDS:
            raise ValueError("A complete reviewed BABC key set is required.")
        if any(type(index) is not int or type(rgb) is not tuple or len(rgb) != 3
               or any(type(value) is not int or not 0 <= value <= 255 for value in rgb)
               for index, rgb in colors):
            raise ValueError("Invalid BABC RGB value.")
    elif colors != UNIQUE_FRAME:
        if tuple(index for index, _rgb in colors) not in (
                CANDIDATE_IDS, HIGH_CANDIDATE_IDS, RECOVERY_IDS):
            raise ValueError("Only the fixed candidate index set is allowed.")
        if any(rgb not in PALETTE and rgb != CYAN for _index, rgb in colors):
            raise ValueError("Only the fixed photo palette is allowed.")
    reports = []
    for offset in range(0, len(colors), 15):
        payload = []
        for index, rgb in colors[offset:offset + 15]:
            payload.extend((index + 1, *rgb))
        reports.append(report(0x8C, 0x02, 0x00, *payload))
    return tuple(reports)


def frame_reports(colors, allow_applied=False):
    return (
        report(0x94),
        report(0x80, 0x01, 0xFE, 0x00, 0x00, 0x01, 0x01, 0x01),
        report(0x8B, 0x01, 0xFF),
        report(0x94),
        *color_reports(colors, allow_applied),
        report(0x8C, 0x13),
        report(0x8B, 0x01, 0xFF),
    )


def stream_init_reports():
    return (
        report(0x94),
        report(0x80, 0x01, 0xFE, 0x00, 0x00, 0x01, 0x01, 0x01),
        report(0x94),
    )


def stream_frame_reports(colors, allow_applied=False):
    return (
        *color_reports(colors, allow_applied),
        report(0x8C, 0x13),
        report(0x8B, 0x01, 0xFF),
    )


def find_device(sys_root=Path("/sys")):
    if ((sys_root / "class/dmi/id/product_name").read_text().strip() != "Alienware x17 R1"
            or (sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0"
            or os.uname().release != "7.0.0-38-generic"):
        raise RuntimeError("Machine/BIOS/kernel differs from the reviewed trial.")
    candidates = []
    for node in (sys_root / "class/hidraw").iterdir():
        if not re.fullmatch(r"hidraw[0-9]+", node.name):
            continue
        fields = dict(line.split("=", 1) for line in
                      (node / "device/uevent").read_text().splitlines() if "=" in line)
        if fields.get("HID_ID") == "0003:00000D62:0000BABC":
            if "3-9:1.0" not in (node / "device").resolve().parts:
                raise RuntimeError("Keyboard is not on the reviewed internal USB interface.")
            descriptor = node / "device/report_descriptor"
            if hashlib.sha256(descriptor.read_bytes()).hexdigest() != DESCRIPTOR_HASH:
                raise RuntimeError("Unexpected keyboard report descriptor.")
            candidates.append(node)
    if len(candidates) != 1:
        raise RuntimeError("Exactly one reviewed BABC keyboard is required.")
    return candidates[0]


class KeyboardPort:
    def __init__(self):
        self.fd = None
        try:
            node = find_device()
            expected = tuple(int(value) for value in (node / "dev").read_text().strip().split(":"))
            self.fd = os.open("/dev/" + node.name,
                              os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
            meta = os.fstat(self.fd)
            if (not stat.S_ISCHR(meta.st_mode) or meta.st_uid != 0 or meta.st_mode & 0o022
                    or (os.major(meta.st_rdev), os.minor(meta.st_rdev)) != expected):
                raise RuntimeError("Opened HID node does not match the reviewed keyboard.")
            info = bytearray(8)
            fcntl.ioctl(self.fd, 0x80084803, info, True)
            bus, vendor, product = struct.unpack("Ihh", info)
            if ((bus, vendor & 0xFFFF, product & 0xFFFF) != (3, 0x0D62, 0xBABC)
                    or find_device() != node):
                raise RuntimeError("Opened keyboard identity changed.")
            reject_competing_handles(meta.st_rdev, time.monotonic() + 3)
        except BaseException:
            self.close()
            raise

    def set_frame(self, colors, deadline, allow_applied=False):
        acknowledgements = []
        for value in frame_reports(colors, allow_applied):
            if time.monotonic() >= deadline:
                raise RuntimeError("Keyboard LED frame deadline exceeded.")
            returned = fcntl.ioctl(self.fd, HIDIOCSFEATURE_64, bytearray(value), True)
            acknowledgements.append(dict(host_feature_bytes=REPORT_SIZE, ioctl_return=returned,
                                         color_verified=False))
        return acknowledgements

    def init_stream(self, deadline):
        acknowledgements = []
        for value in stream_init_reports():
            if time.monotonic() >= deadline:
                raise RuntimeError("Keyboard LED stream init deadline exceeded.")
            returned = fcntl.ioctl(self.fd, HIDIOCSFEATURE_64, bytearray(value), True)
            acknowledgements.append(dict(host_feature_bytes=REPORT_SIZE, ioctl_return=returned,
                                         color_verified=False))
        return acknowledgements

    def set_stream_frame(self, colors, deadline, allow_applied=False):
        acknowledgements = []
        for value in stream_frame_reports(colors, allow_applied):
            if time.monotonic() >= deadline:
                raise RuntimeError("Keyboard LED stream frame deadline exceeded.")
            returned = fcntl.ioctl(self.fd, HIDIOCSFEATURE_64, bytearray(value), True)
            acknowledgements.append(dict(host_feature_bytes=REPORT_SIZE, ioctl_return=returned,
                                         color_verified=False))
        return acknowledgements

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def photo_trial(port, sleep=time.sleep, emit=lambda event: None, monotonic=time.monotonic):
    return _photo_trial(port, CANDIDATE_IDS, PHOTO_FRAMES, CYAN_FRAME,
                        "babc-keyboard-photo-map", sleep, emit, monotonic)


def high_photo_trial(port, sleep=time.sleep, emit=lambda event: None,
                     monotonic=time.monotonic):
    return _photo_trial(port, HIGH_CANDIDATE_IDS, HIGH_PHOTO_FRAMES, FULL_CYAN_FRAME,
                        "babc-keyboard-high-id-photo-map", sleep, emit, monotonic)


def unique_color_trial(port, sleep=time.sleep, emit=lambda event: None,
                       monotonic=time.monotonic):
    return _photo_trial(port, RECOVERY_IDS, (UNIQUE_FRAME,), FULL_CYAN_FRAME,
                        "babc-keyboard-136-unique-colors", sleep, emit, monotonic)


def unique_color_no_recovery_trial(port, emit=lambda event: None,
                                   monotonic=time.monotonic):
    result = dict(operation="babc-keyboard-136-unique-colors-no-recovery",
                  candidate_ids=list(RECOVERY_IDS), color_verified=False,
                  recovery_requested=False, final_cyan_sent=False, phases=[], error="")
    try:
        try:
            emit(dict(event="photo-frame-attempt", frame=1, hold_seconds=None))
        except OSError:
            pass
        result["phases"].append(dict(
            frame=1,
            ack=port.set_frame(UNIQUE_FRAME, monotonic() + 3),
        ))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def _read_applied_colors(stream):
    raw = stream.read(16385)
    if len(raw) > 16384:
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
    color_reports(colors, allow_applied=True)
    return colors


def apply_frame(port, colors, monotonic=time.monotonic):
    result = dict(operation="babc-keyboard-apply-frame",
                  zones=[index for index, _rgb in colors], ack_count=0,
                  color_verified=False, error="")
    try:
        result["ack_count"] = len(port.set_frame(colors, monotonic() + 3, True))
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def stream_frames(port, stream=sys.stdin, monotonic=time.monotonic):
    result = dict(operation="babc-keyboard-stream-frames", frame_count=0, error="")
    try:
        if hasattr(port, "init_stream"):
            port.init_stream(monotonic() + 5.0)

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
                if len(colors) == len(raw_colors) and len(colors) == len(VERIFIED_IDS):
                    port.set_stream_frame(colors, monotonic() + 5.0, allow_applied=True)
                    result["frame_count"] += 1
            except Exception:
                pass
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    return result


def _photo_trial(port, candidate_ids, frames, final_frame, operation,
                 sleep, emit, monotonic):
    result = dict(operation=operation, candidate_ids=list(candidate_ids),
                  frame_hold_seconds=HOLD_SECONDS, color_verified=False,
                  final_cyan_sent=False, phases=[], error="")
    try:
        for frame_number, colors in enumerate(frames, 1):
            try:
                emit(dict(event="photo-frame-attempt", frame=frame_number,
                          hold_seconds=HOLD_SECONDS))
            except OSError:
                pass
            result["phases"].append(dict(
                frame=frame_number,
                ack=port.set_frame(colors, monotonic() + 3),
            ))
            sleep(HOLD_SECONDS)
    except (Exception, KeyboardInterrupt) as exc:
        result["error"] = str(exc) or type(exc).__name__
    finally:
        try:
            emit(dict(event="cyan-final-attempt", rgb=CYAN))
        except OSError:
            pass
        try:
            result["cyan_ack"] = port.set_frame(final_frame, monotonic() + 3)
            result["final_cyan_sent"] = True
        except (Exception, KeyboardInterrupt) as exc:
            result["error"] += f" Cyan final failed: {exc}"
    return result


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if os.geteuid() != 0 or args not in (
            ["check"], [COMMAND], [HIGH_COMMAND], [UNIQUE_COMMAND],
            [UNIQUE_NO_RECOVERY_COMMAND], [APPLY_COMMAND], [STREAM_COMMAND]):
        return 64
    lock = None
    port = None
    try:
        lock = protected_fd("/run/awcc-x17r1-keyboard-led.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + 10
        colors = _read_applied_colors(sys.stdin) if args == [APPLY_COMMAND] else None
        port = KeyboardPort()
        if time.monotonic() >= deadline:
            raise RuntimeError("Preflight expired before any keyboard LED write.")
        if args == ["check"]:
            result = dict(operation="babc-keyboard-preflight", hardware_writes=False,
                          mapping_verified=False)
        else:
            def interrupted(_number, _frame):
                if args in ([UNIQUE_NO_RECOVERY_COMMAND], [APPLY_COMMAND], [STREAM_COMMAND]):
                    raise RuntimeError("Interrupted; automatic recovery was not requested.")
                raise RuntimeError("Interrupted; attempting cyan final frame.")

            def emit(event):
                if event["event"] == "cyan-final-attempt":
                    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                        signal.signal(number, signal.SIG_IGN)
                print(json.dumps(event), flush=True)

            for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(number, interrupted)
            if args == [APPLY_COMMAND]:
                result = apply_frame(port, colors)
            elif args == [STREAM_COMMAND]:
                result = stream_frames(port, sys.stdin)
            elif args == [UNIQUE_NO_RECOVERY_COMMAND]:
                result = unique_color_no_recovery_trial(port, emit=emit)
            elif args == [UNIQUE_COMMAND]:
                result = unique_color_trial(port, emit=emit)
            elif args == [HIGH_COMMAND]:
                result = high_photo_trial(port, emit=emit)
            else:
                result = photo_trial(port, emit=emit)
            result["transport"] = "api5-feature-report"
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
