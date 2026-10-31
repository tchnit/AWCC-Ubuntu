"""Bounded hardware effect trials for the reviewed x17 R1 Darfon BABC keyboard.

This script tests autonomous microchip effect modes on the 0d62:babc controller
via API-v5 64-byte HID feature reports.

Safety guarantees:
- Volatile RAM only (report 0xCC); no flash, EEPROM, firmware or driver modification.
- Strict preflight: Alienware x17 R1, BIOS 1.27.0, kernel 7.0.0-38-generic,
  USB 0d62:babc on internal interface 3-9:1.0, descriptor SHA-256 match.
- File locking on /run/awcc-x17r1-keyboard-led.lock.
- Automatic recovery in finally block: restores custom mode 0xFE with static Cyan frame.
"""
from __future__ import annotations

import argparse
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

# Protocol Constants
REPORT_SIZE = 64
HIDIOCSFEATURE_64 = 0xC0404806
DESCRIPTOR_HASH = "b552e49c3a7ed64aba7c2f1889a2563b17bf80ad270430ad4d5954237c9bb24f"
CYAN = (0, 255, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
VERIFIED_IDS = (
    *range(16), *range(20, 33), 34, 19, 40, *range(42, 54), 55, 16,
    60, *range(62, 73), 74, 18, 80, *range(83, 93), 94, 114, 17,
    100, 101, 103, 104, 111, 109, 112, 133, 134, 135,
)
CYAN_FRAME = tuple((index, CYAN) for index in VERIFIED_IDS)
RED_FRAME = tuple((index, RED) for index in VERIFIED_IDS)

# Documented API-v5 / API-v8 Hardware Modes
MODES = {
    0: "Color (Off / Static)",
    1: "Mode 1 (Candidate)",
    2: "Breathing (Nhịp thở)",
    3: "Single-color Wave (Sóng 1 màu)",
    4: "Dual-color Wave (Sóng 2 màu)",
    7: "Breath (Nhịp thở v8)",
    8: "Pulse / Spectrum",
    9: "Mixed Pulse (Xung nhịp hỗn hợp)",
    10: "Night Rider (Mắt thần quét ngang)",
    11: "Laser (Tia Laser)",
    13: "Default Cyan (Cyan mặc định)",
    15: "Wave (Sóng v8)",
    16: "Rainbow Wave (Sóng cầu vồng)",
    19: "Reset to Default (Khôi phục mặc định BIOS)",
}


def report(*payload: int) -> bytes:
    if len(payload) > REPORT_SIZE - 1 or any(not 0 <= v <= 255 for v in payload):
        raise ValueError("Invalid API-v5 report payload.")
    return bytes((0xCC, *payload)) + bytes(REPORT_SIZE - 1 - len(payload))


def color_reports(colors):
    reports = []
    for offset in range(0, len(colors), 15):
        payload = []
        for index, rgb in colors[offset:offset + 15]:
            payload.extend((index + 1, *rgb))
        reports.append(report(0x8C, 0x02, 0x00, *payload))
    return tuple(reports)


def frame_reports(colors):
    """Builds standard frame in custom mode 0xFE with given per-key colors."""
    return (
        report(0x94),
        report(0x80, 0x01, 0xFE, 0x00, 0x00, 0x01, 0x01, 0x01),
        report(0x8B, 0x01, 0xFF),
        report(0x94),
        *color_reports(colors),
        report(0x8C, 0x13),
        report(0x8B, 0x01, 0xFF),
    )


def recovery_reports():
    """Builds standard frame that restores custom mode 0xFE with 84 static Cyan keys."""
    return frame_reports(CYAN_FRAME)


def baseline_red_reports():
    """Builds standard frame that lights 84 keys solid RED for clear baseline comparison."""
    return frame_reports(RED_FRAME)


def effect_reports(mode: int, variant: str = "with_colors", tempo: int = 100,
                   rgb1=(0, 255, 255), rgb2=(255, 0, 128), direction: int = 0):
    r1, g1, b1 = rgb1
    r2, g2, b2 = rgb2
    
    if variant == "with_colors":
        # Mode selection followed by color payload in 0x8C
        colors = tuple((index, rgb1) for index in VERIFIED_IDS)
        return (
            report(0x94),
            report(0x80, 0x01, mode, 0x00, 0x00, 0x01, 0x01, 0x01),
            report(0x8B, 0x01, 0xFF),
            report(0x94),
            *color_reports(colors),
            report(0x8C, 0x13),
            report(0x8B, 0x01, 0xFF),
        )
    elif variant == "std":
        # Pure 8-byte mode command without color buffer:
        mode_pkt = report(0x80, 0x01, mode, 0x00, 0x00, 0x01, 0x01, 0x01)
        return (
            report(0x94),
            mode_pkt,
            report(0x8B, 0x01, 0xFF),
        )
    elif variant == "tempo":
        mode_pkt = report(0x80, 0x01, mode, tempo, direction, 0x01, 0x01, 0x01)
        return (
            report(0x94),
            mode_pkt,
            report(0x8B, 0x01, 0xFF),
        )
    else:  # "rgb"
        mode_pkt = report(0x80, 0x01, mode, tempo, direction, r1, g1, b1, r2, g2, b2)
        return (
            report(0x94),
            mode_pkt,
            report(0x8B, 0x01, 0xFF),
        )


def find_device(sys_root=Path("/sys")):
    if ((sys_root / "class/dmi/id/product_name").read_text().strip() != "Alienware x17 R1"
            or (sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0"
            or os.uname().release != "7.0.0-38-generic"):
        raise RuntimeError("Machine/BIOS/kernel differs from the reviewed hardware profile.")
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


class SafeKeyboardPort:
    def __init__(self):
        self.fd = None
        node = find_device()
        expected = tuple(int(value) for value in (node / "dev").read_text().strip().split(":"))
        self.fd = os.open("/dev/" + node.name, os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
        meta = os.fstat(self.fd)
        if (not stat.S_ISCHR(meta.st_mode) or meta.st_uid != 0 or meta.st_mode & 0o022
                or (os.major(meta.st_rdev), os.minor(meta.st_rdev)) != expected):
            self.close()
            raise RuntimeError("Opened HID node does not match the reviewed keyboard.")
        info = bytearray(8)
        fcntl.ioctl(self.fd, 0x80084803, info, True)
        bus, vendor, product = struct.unpack("Ihh", info)
        if (bus, vendor & 0xFFFF, product & 0xFFFF) != (3, 0x0D62, 0xBABC) or find_device() != node:
            self.close()
            raise RuntimeError("Opened keyboard identity changed.")

    def send_reports(self, packet_sequence, deadline):
        acks = []
        for value in packet_sequence:
            if time.monotonic() >= deadline:
                raise RuntimeError("Keyboard LED report deadline exceeded.")
            returned = fcntl.ioctl(self.fd, HIDIOCSFEATURE_64, bytearray(value), True)
            acks.append(returned)
        return acks

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None


def run_mode_trial(port, mode: int, hold_seconds: int = 8, variant: str = "std",
                   tempo: int = 100, rgb1=(0, 255, 255), rgb2=(255, 0, 128),
                   direction: int = 0, init_red: bool = True, red_seconds: float = 3.5):
    mode_name = MODES.get(mode, f"Mode {mode} (Unknown)")
    print(f"\n=======================================================")
    print(f"[*] THỬ NGHIỆM HIỆU ỨNG PHẦN CỨNG BÀN PHÍM DARFON BABC")
    print(f"[*] Chế độ: {mode} - {mode_name} (Variant: {variant})")
    print(f"[*] Tempo/Speed: {tempo}, Direction: {direction}")
    print(f"[*] Màu 1: RGB{rgb1}, Màu 2: RGB{rgb2}")
    print(f"[*] Thời gian duy trì: {hold_seconds} giây")
    print(f"=======================================================")

    if init_red:
        print(f"-> [Giai đoạn 1] Bật toàn bộ bàn phím sáng ĐỎ (Solid RED) trong {red_seconds:.1f}s để chuẩn bị nhìn...")
        deadline = time.monotonic() + 5.0
        port.send_reports(baseline_red_reports(), deadline)
        time.sleep(red_seconds)
        print("-> HẾT MỐC ĐỎ! CHUYỂN SANG HIỆU ỨNG THỬ NGHIỆM NGAY BÂY GIỜ...")

    deadline = time.monotonic() + 5.0
    packets = effect_reports(mode, variant=variant, tempo=tempo, rgb1=rgb1, rgb2=rgb2, direction=direction)
    print(f"-> [Giai đoạn 2] Đang gửi chuỗi {len(packets)} gói tin điều khiển mode {mode} (variant: {variant}) tới chip BABC...")
    acks = port.send_reports(packets, deadline)
    print(f"-> Phản hồi từ chip: {len(acks)} gói tin được chấp nhận (ioctl return = {acks}).")

    print(f"-> Đang giữ hiệu ứng trong {hold_seconds}s. HÃY QUAN SÁT BÀN PHÍM THỰC TẾ...")
    print(f"   (Lưu ý: Bàn phím có đổi từ ĐỎ sang hiệu ứng không, hay vẫn giữ đỏ, hay tắt hẳn?)")
    for remaining in range(hold_seconds, 0, -1):
        print(f"   [Thời gian còn lại: {remaining}s] ...", end="\r", flush=True)
        time.sleep(1.0)
    print(f"\n-> Đã hoàn thành thời gian quan sát {hold_seconds}s.")


def run_recovery(port):
    print("-> [Giai đoạn 3] Đang thực hiện khôi phục an toàn về chế độ Custom (0xFE) - Static Cyan...")
    deadline = time.monotonic() + 5.0
    packets = recovery_reports()
    acks = port.send_reports(packets, deadline)
    print(f"-> Khôi phục thành công: {len(acks)} gói tin ACKs. Toàn bộ 84 phím đã sáng Cyan tĩnh.")


def main():
    parser = argparse.ArgumentParser(description="Darfon BABC Hardware Mode Trial Runner")
    parser.add_argument("--mode", type=int, default=2, help="Mode ID to test (0, 1, 2, 3, 4, 8, 9, 10, 11)")
    parser.add_argument("--modes", type=str, default="", help="Comma-separated list of mode IDs (e.g. 1,4,8,9,10,11)")
    parser.add_argument("--variant", choices=["with_colors", "std", "tempo", "rgb"], default="std",
                        help="Payload packet variant: with_colors (mode + color buffer), std, tempo, rgb")
    parser.add_argument("--all", action="store_true", help="Test all known hardware modes sequentially")
    parser.add_argument("--hold", type=int, default=8, help="Hold seconds per mode (default: 8)")
    parser.add_argument("--red-hold", type=float, default=3.5, help="Baseline RED hold seconds (default: 3.5)")
    parser.add_argument("--tempo", type=int, default=100, help="Tempo/speed byte (default: 100)")
    parser.add_argument("--direction", type=int, default=0, help="Direction byte (default: 0)")
    parser.add_argument("--no-red", action="store_true", help="Skip the baseline RED initialization phase")
    parser.add_argument("--no-recovery", action="store_true", help="Leave effect running without cyan recovery")
    args = parser.parse_args()

    if os.geteuid() != 0:
        print("[!] LỖI: Yêu cầu quyền root để truy cập trực tiếp node /dev/hidraw6.", file=sys.stderr)
        return 77

    # Ensure single exclusive lock
    lock_fd = None
    port = None
    try:
        lock_fd = os.open("/run/awcc-x17r1-keyboard-led.lock", os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

        port = SafeKeyboardPort()
        print("[+] Tiền kiểm thành công: Pinned Alienware x17 R1, Darfon 0d62:babc tại 3-9:1.0.")

        if args.modes:
            modes_to_test = [int(m.strip()) for m in args.modes.split(",") if m.strip()]
        elif args.all:
            modes_to_test = [1, 2, 3, 4, 8, 9, 10, 11]
        else:
            modes_to_test = [args.mode]

        # Handle graceful interrupt
        interrupted = False
        def on_signal(_sig, _frame):
            nonlocal interrupted
            print("\n[!] Nhận tín hiệu dừng (SIGINT/SIGTERM). Bắt đầu khôi phục ngay lập tức...")
            interrupted = True
        signal.signal(signal.SIGINT, on_signal)
        signal.signal(signal.SIGTERM, on_signal)

        for mode_id in modes_to_test:
            if interrupted:
                break
            run_mode_trial(port, mode=mode_id, hold_seconds=args.hold, variant=args.variant,
                           tempo=args.tempo, direction=args.direction, init_red=not args.no_red,
                           red_seconds=args.red_hold)
            if not args.no_recovery and len(modes_to_test) > 1:
                run_recovery(port)
                time.sleep(1.0)

        if not args.no_recovery:
            run_recovery(port)
        else:
            print("[*] Giữ nguyên hiệu ứng phần cứng theo tùy chọn --no-recovery.")

        return 0

    except Exception as exc:
        print(f"[!] LỖI: {exc}", file=sys.stderr)
        if port is not None:
            try:
                run_recovery(port)
            except Exception as rec_exc:
                print(f"[!] Lỗi khi khôi phục: {rec_exc}", file=sys.stderr)
        return 1
    finally:
        if port is not None:
            port.close()
        if lock_fd is not None:
            try:
                os.close(lock_fd)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
