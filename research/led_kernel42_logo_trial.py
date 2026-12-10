"""Fixed, separately authorized kernel-42/44 LED trials; not a production helper."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
from unittest.mock import patch

if __name__ == "__main__":
    library = Path("/usr/lib/alienware-control-center")
    for path in (Path("/usr/lib"), library, library / "awcc_linux",
                 library / "awcc_linux/__init__.py", library / "awcc_linux/led_helper.py",
                 library / "awcc_linux/led_effects.py"):
        info = path.lstat()
        is_directory = path in (Path("/usr/lib"), library, library / "awcc_linux")
        if (info.st_uid != 0 or info.st_mode & 0o022
                or not (stat.S_ISDIR(info.st_mode) if is_directory else stat.S_ISREG(info.st_mode))):
            raise SystemExit(f"Unsafe installed helper dependency: {path}")
    sys.path.insert(0, str(library))

from awcc_linux import led_helper


CONFIRM = "--confirm-kernel42-one-cyan-logo-frame"
CONFIRM_44 = "--confirm-kernel44-one-cyan-logo-frame"
CONFIRM_44_RED = "--confirm-kernel44-one-red-logo-frame"
CONFIRM_44_STADIUM = "--confirm-kernel44-one-green-stadium10-frame"
CONFIRM_44_STADIUM_FULL = "--confirm-kernel44-one-stadium-palette-frame"
CONFIRM_44_POWER = "--confirm-kernel44-one-blue-power-frame"


def _find_device(expected_kernel, sys_root=Path("/sys")):
    if ((sys_root / "class/dmi/id/product_name").read_text().strip() != "Alienware x17 R1"
            or (sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0"
            or os.uname().release != expected_kernel):
        raise RuntimeError("Machine/BIOS/kernel differs from the fixed trial.")
    candidates = []
    for node in (sys_root / "class/hidraw").iterdir():
        if not re.fullmatch(r"hidraw[0-9]+", node.name):
            continue
        fields = dict(line.split("=", 1) for line in (node / "device/uevent").read_text().splitlines() if "=" in line)
        if fields.get("HID_ID") == "0003:0000187C:00000550":
            if "3-4:1.0" not in (node / "device").resolve().parts:
                raise RuntimeError("Controller is not on the reviewed internal USB interface.")
            if hashlib.sha256((node / "device/report_descriptor").read_bytes()).hexdigest() != led_helper.DESCRIPTOR_HASH:
                raise RuntimeError("Unexpected chassis report descriptor.")
            candidates.append(node)
    if len(candidates) != 1:
        raise RuntimeError("Exactly one reviewed chassis controller is required.")
    return candidates[0]


def find_device_42(sys_root=Path("/sys")):
    return _find_device("7.0.0-42-generic", sys_root)


def find_device_44(sys_root=Path("/sys")):
    return _find_device("7.0.0-44-generic", sys_root)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if os.geteuid() != 0 or args not in ([CONFIRM], [CONFIRM_44], [CONFIRM_44_RED], [CONFIRM_44_STADIUM], [CONFIRM_44_STADIUM_FULL], [CONFIRM_44_POWER]):
        print("Requires root and exact confirmation; no device was opened.", file=sys.stderr)
        return 64
    find_device = find_device_42 if args == [CONFIRM] else find_device_44
    zone, color = ((0, led_helper.BLUE) if args == [CONFIRM_44_POWER] else
                   (10, led_helper.GREEN) if args == [CONFIRM_44_STADIUM] else
                   (1, led_helper.RED if args == [CONFIRM_44_RED] else led_helper.CYAN))
    colors = led_helper.STADIUM_PALETTE if args == [CONFIRM_44_STADIUM_FULL] else ((zone, color),)
    expected_count = 13 if args == [CONFIRM_44_STADIUM_FULL] else 4
    lock = None
    port = None
    try:
        lock = led_helper.protected_fd("/run/awcc-x17r1-led.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + 10
        with patch.object(led_helper, "find_device", find_device):
            port = led_helper.ChassisPort()
            if time.monotonic() >= deadline:
                raise RuntimeError("Preflight expired before the frame.")
            result = led_helper.apply_frame(port, colors)
        print(json.dumps(result), flush=True)
        return 0 if not result["error"] and result["ack_count"] == expected_count else 1
    except (OSError, RuntimeError, ValueError) as exc:
        print(json.dumps({"error": str(exc), "hardware_state": "not verified"}), flush=True)
        return 1
    finally:
        if port is not None:
            port.close()
        if lock is not None:
            os.close(lock)


if __name__ == "__main__":
    raise SystemExit(main())
