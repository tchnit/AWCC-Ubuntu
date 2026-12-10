"""Separately authorized SMM high-state request, not a manual fan session."""
from __future__ import annotations

import json
import os
from pathlib import Path
import select
import signal
import sys
import time

from .profile_recovery import acquire_singleton

OPERATION = "smm-max-once"
HOLD_OPERATION = "smm-max-hold"
HOLD_INTERVAL = 3.0
HOLD_MAX_SECONDS = 300.0
CHANNELS = (1, 2, 3, 4)


class MaxSpeedError(RuntimeError):
    def __init__(self, message, written=()):
        super().__init__(message)
        self.written = tuple(written)


def _open_verified_pwm_channels(sys_root: Path):
    if (sys_root / "class/dmi/id/product_name").read_text().strip() != "Alienware x17 R1":
        raise MaxSpeedError("Không đúng Alienware x17 R1.")
    if (sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0":
        raise MaxSpeedError("BIOS khác bản đã đối chiếu.")
    module = sys_root / "module/dell_smm_hwmon"
    if not module.is_dir():
        raise MaxSpeedError("Cần driver dell_smm_hwmon đang nạp.")
    roots = [p.parent for p in (sys_root / "class/hwmon").glob("hwmon*/name")
             if p.read_text().strip() == "dell_smm"]
    if len(roots) != 1:
        raise MaxSpeedError("Không xác định duy nhất provider dell_smm.")
    root = roots[0]
    if (root / "device/driver/module").resolve(strict=True) != module.resolve(strict=True):
        raise MaxSpeedError("Provider không thuộc driver gốc.")
    if ({p.name for p in root.glob("pwm*_enable")} != {f"pwm{i}_enable" for i in CHANNELS}
            or {p.name for p in root.glob("pwm[0-9]*") if not p.name.endswith("_enable")}
            != {f"pwm{i}" for i in CHANNELS}):
        raise MaxSpeedError("Topology bốn kênh SMM không khớp.")
    if any((root / f"pwm{i}_enable").read_text().strip() != "2" for i in CHANNELS):
        raise MaxSpeedError("Chỉ yêu cầu mức cao khi cả bốn kênh đang BIOS-auto.")
    # Open all channels before any write; an unavailable last channel must
    # not leave a partial request merely because of file permissions.
    descriptors = []
    try:
        for channel in CHANNELS:
            descriptors.append(os.open(root / f"pwm{channel}", os.O_WRONLY | os.O_NOFOLLOW))
    except OSError:
        for descriptor in descriptors:
            os.close(descriptor)
        raise
    return root, descriptors


def _write_all_high(descriptors, written, stopped=lambda: False, session_deadline=None):
    deadline = time.monotonic() + 10
    if session_deadline is not None:
        deadline = min(deadline, session_deadline)
    for channel, descriptor in zip(CHANNELS, descriptors):
        if stopped():
            raise MaxSpeedError("Yêu cầu đã dừng.", written)
        if time.monotonic() >= deadline:
            raise MaxSpeedError("Yêu cầu hết hạn; không gửi tiếp.", written)
        # Stock driver maps 255 to its highest discrete state, not 255% RPM.
        try:
            count = os.write(descriptor, b"255\n")
        except OSError as exc:
            raise MaxSpeedError(str(exc), written) from exc
        if count != 4:
            raise MaxSpeedError(f"Ghi không đầy đủ ở kênh {channel}.", written)
        written.append(channel)


def request_once(sys_root: Path = Path("/sys")) -> list[int]:
    """Preflight, four literal high-state writes, no readback/retry/auto toggle."""
    held = acquire_singleton()
    descriptors, written = [], []
    try:
        _root, descriptors = _open_verified_pwm_channels(sys_root)
        _write_all_high(descriptors, written)
        return written
    except (OSError, RuntimeError) as exc:
        raise MaxSpeedError(str(exc), written) from exc
    finally:
        for descriptor in descriptors:
            os.close(descriptor)
        os.close(held)


def run_hold(
    sys_root: Path = Path("/sys"),
    interval: float = HOLD_INTERVAL,
    max_seconds: float | None = HOLD_MAX_SECONDS,
    stop_fd: int | None = None,
    emit=print,
) -> int:
    """Bounded/upgradable high-state reassertion loop under singleton lock; exits on STOP/EOF/timeout."""
    held = acquire_singleton()
    descriptors, written = [], []
    stop_requested = False
    cycles = 0

    def _request_stop(_signum, _frame):
        nonlocal stop_requested
        stop_requested = True

    old_int = signal.signal(signal.SIGINT, _request_stop)
    old_term = signal.signal(signal.SIGTERM, _request_stop)
    if stop_fd is None:
        try:
            stop_fd = sys.stdin.fileno()
        except Exception:
            stop_fd = None

    try:
        root, descriptors = _open_verified_pwm_channels(sys_root)
        session_deadline = None if max_seconds is None else time.monotonic() + max_seconds
        buf = b""

        def poll_stop_fd(timeout: float) -> bool:
            nonlocal buf, session_deadline, stop_requested
            if stop_requested:
                return True
            if stop_fd is None:
                return False
            readable, _, _ = select.select([stop_fd], [], [], timeout)
            if not readable:
                return False
            chunk = os.read(stop_fd, 256)
            if not chunk:
                stop_requested = True
                return True
            buf += chunk
            if len(buf) > 1024:
                raise MaxSpeedError("Lệnh giữ tốc độ quá dài.", written)
            if b"\n" in buf:
                head, tail = buf.rsplit(b"\n", 1)
                buf = tail
                lines = [line.strip().upper() for line in head.splitlines() if line.strip()]
                if any(line in (b"STOP", b"QUIT", b"EXIT") for line in lines):
                    stop_requested = True
                    return True
                if b"PERMANENT" in lines:
                    session_deadline = None
                    emit(json.dumps({
                        "event": "permanent",
                        "operation": HOLD_OPERATION,
                        "max_seconds": None,
                    }, ensure_ascii=False), flush=True)
            return False

        def stopped():
            return stop_requested or poll_stop_fd(0.0)

        _write_all_high(descriptors, written, stopped, session_deadline)
        cycles = 1
        emit(json.dumps({
            "event": "ready",
            "operation": HOLD_OPERATION,
            "interval": interval,
            "max_seconds": max_seconds,
        }, ensure_ascii=False), flush=True)

        next_write = time.monotonic() + interval
        while not stop_requested:
            now = time.monotonic()
            if session_deadline is not None:
                remaining = session_deadline - now
                if remaining <= 0:
                    break
                wait = min(max(0.0, next_write - now), remaining)
            else:
                wait = max(0.0, next_write - now)
            if stop_fd is not None:
                if poll_stop_fd(wait):
                    break
                if time.monotonic() < next_write:
                    continue
            else:
                if wait > 0:
                    time.sleep(wait)
            if stop_requested:
                break
            if session_deadline is not None and time.monotonic() >= session_deadline:
                break
            if any((root / f"pwm{i}_enable").read_text().strip() != "2" for i in CHANNELS):
                raise MaxSpeedError("Kênh SMM rời chế độ tự động; dừng giữ tốc độ.", written)
            cycle_written = []
            written = cycle_written
            try:
                _write_all_high(descriptors, cycle_written, stopped, session_deadline)
            except MaxSpeedError as exc:
                written = list(exc.written)
                raise
            written = cycle_written
            cycles += 1
            next_write = time.monotonic() + interval
        return cycles
    except (OSError, RuntimeError) as exc:
        raise MaxSpeedError(str(exc), written) from exc
    finally:
        signal.signal(signal.SIGINT, old_int)
        signal.signal(signal.SIGTERM, old_term)
        for descriptor in descriptors:
            os.close(descriptor)
        os.close(held)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args not in (["max-once"], ["max-hold"]) or os.geteuid() != 0:
        return 64
    sys.dont_write_bytecode = True
    if args == ["max-once"]:
        try:
            written = request_once()
            result = dict(ok=True, operation=OPERATION, value=255, written=written, error="")
        except (OSError, RuntimeError) as exc:
            result = dict(ok=False, operation=OPERATION, value=255,
                          written=list(getattr(exc, "written", ())), error=str(exc))
        # No RPM/temperature readback, restoration, sleep or background loop.
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return 0 if result["ok"] else 1
    try:
        cycles = run_hold()
        result = dict(ok=True, operation=HOLD_OPERATION, value=255,
                      written=list(CHANNELS), cycles=cycles, error="")
    except (OSError, RuntimeError) as exc:
        result = dict(ok=False, operation=HOLD_OPERATION, value=255,
                      written=list(getattr(exc, "written", ())), cycles=0, error=str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result["ok"] else 1



if __name__ == "__main__":
    raise SystemExit(main())
