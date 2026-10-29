"""Fixed photo-mapping trial for the reviewed x17 R1 BABC keyboard only."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import struct
import sys
import time

from .led_helper import protected_fd, reject_competing_handles


COMMAND = "test-babc-photo-map-3x15s-cyan-final"
DESCRIPTOR_HASH = "b552e49c3a7ed64aba7c2f1889a2563b17bf80ad270430ad4d5954237c9bb24f"
REPORT_SIZE = 64
HIDIOCSFEATURE_64 = 0xC0404806
HOLD_SECONDS = 15
CANDIDATE_IDS = tuple(range(96))
PALETTE = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255))
CYAN = (0, 255, 255)
PHOTO_FRAMES = tuple(
    tuple((index, PALETTE[(index // (len(PALETTE) ** frame)) % len(PALETTE)])
          for index in CANDIDATE_IDS)
    for frame in range(3)
)
CYAN_FRAME = tuple((index, CYAN) for index in CANDIDATE_IDS)


def report(*payload):
    if len(payload) > REPORT_SIZE - 1 or any(not 0 <= value <= 255 for value in payload):
        raise ValueError("Invalid fixed API-v5 report payload.")
    return bytes((0xCC, *payload)) + bytes(REPORT_SIZE - 1 - len(payload))


def color_reports(colors):
    if tuple(index for index, _rgb in colors) != CANDIDATE_IDS:
        raise ValueError("Only the fixed candidate index set is allowed.")
    reports = []
    for offset in range(0, len(colors), 15):
        payload = []
        for index, rgb in colors[offset:offset + 15]:
            if rgb not in PALETTE and rgb != CYAN:
                raise ValueError("Only the fixed photo palette is allowed.")
            payload.extend((index + 1, *rgb))
        reports.append(report(0x8C, 0x02, 0x00, *payload))
    return tuple(reports)


def frame_reports(colors):
    return (
        report(0x94),
        report(0x80, 0x01, 0xFE, 0x00, 0x00, 0x01, 0x01, 0x01),
        report(0x8B, 0x01, 0xFF),
        report(0x94),
        *color_reports(colors),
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

    def set_frame(self, colors, deadline):
        acknowledgements = []
        for value in frame_reports(colors):
            if time.monotonic() >= deadline:
                raise RuntimeError("Keyboard LED frame deadline exceeded.")
            returned = fcntl.ioctl(self.fd, HIDIOCSFEATURE_64, bytearray(value), True)
            acknowledgements.append(dict(host_feature_bytes=REPORT_SIZE, ioctl_return=returned,
                                         color_verified=False))
        return acknowledgements

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def photo_trial(port, sleep=time.sleep, emit=lambda event: None, monotonic=time.monotonic):
    result = dict(operation="babc-keyboard-photo-map", candidate_ids=list(CANDIDATE_IDS),
                  frame_hold_seconds=HOLD_SECONDS, color_verified=False,
                  final_cyan_sent=False, phases=[], error="")
    try:
        for frame_number, colors in enumerate(PHOTO_FRAMES, 1):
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
            result["cyan_ack"] = port.set_frame(CYAN_FRAME, monotonic() + 3)
            result["final_cyan_sent"] = True
        except (Exception, KeyboardInterrupt) as exc:
            result["error"] += f" Cyan final failed: {exc}"
    return result


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if os.geteuid() != 0 or args not in (["check"], [COMMAND]):
        return 64
    lock = None
    port = None
    try:
        lock = protected_fd("/run/awcc-x17r1-keyboard-led.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + 10
        port = KeyboardPort()
        if time.monotonic() >= deadline:
            raise RuntimeError("Preflight expired before any keyboard LED write.")
        if args == ["check"]:
            result = dict(operation="babc-keyboard-preflight", hardware_writes=False,
                          mapping_verified=False)
        else:
            def interrupted(_number, _frame):
                raise RuntimeError("Interrupted; attempting cyan final frame.")

            def emit(event):
                if event["event"] == "cyan-final-attempt":
                    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                        signal.signal(number, signal.SIG_IGN)
                print(json.dumps(event), flush=True)

            for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(number, interrupted)
            result = photo_trial(port, emit=emit)
            result["transport"] = "api5-feature-report"
        print(json.dumps(result), flush=True)
        return 1 if result.get("error") else 0
    except (OSError, RuntimeError) as exc:
        print(json.dumps(dict(error=str(exc), hardware_state="not verified")), flush=True)
        return 1
    finally:
        if port is not None:
            port.close()
        if lock is not None:
            os.close(lock)


if __name__ == "__main__":
    raise SystemExit(main())
