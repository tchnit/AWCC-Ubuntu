"""One fixed, separately authorized kernel-44 keyboard LED trial."""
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
    directories = (Path("/usr/lib"), library, library / "awcc_linux")
    for path in (*directories, library / "awcc_linux/__init__.py",
                 library / "awcc_linux/keyboard_led_helper.py",
                 library / "awcc_linux/led_helper.py", library / "awcc_linux/led_effects.py"):
        info = path.lstat()
        if (info.st_uid != 0 or info.st_mode & 0o022
                or not (stat.S_ISDIR(info.st_mode) if path in directories else stat.S_ISREG(info.st_mode))):
            raise SystemExit(f"Unsafe installed helper dependency: {path}")
    sys.path.insert(0, str(library))

from awcc_linux import keyboard_led_helper as helper

CONFIRM = "--confirm-kernel44-one-green-keyboard-frame"


def find_device_44(sys_root=Path("/sys")):
    if ((sys_root / "class/dmi/id/product_name").read_text().strip() != "Alienware x17 R1"
            or (sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0"
            or os.uname().release != "7.0.0-44-generic"):
        raise RuntimeError("Machine/BIOS/kernel differs from the fixed trial.")
    candidates = []
    for node in (sys_root / "class/hidraw").iterdir():
        if not re.fullmatch(r"hidraw[0-9]+", node.name):
            continue
        fields = dict(line.split("=", 1) for line in
                      (node / "device/uevent").read_text().splitlines() if "=" in line)
        if fields.get("HID_ID") == "0003:00000D62:0000BABC":
            if "3-9:1.0" not in (node / "device").resolve().parts:
                raise RuntimeError("Keyboard is not on the reviewed internal USB interface.")
            if hashlib.sha256((node / "device/report_descriptor").read_bytes()).hexdigest() != helper.DESCRIPTOR_HASH:
                raise RuntimeError("Unexpected keyboard report descriptor.")
            candidates.append(node)
    if len(candidates) != 1:
        raise RuntimeError("Exactly one reviewed BABC keyboard is required.")
    return candidates[0]


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if os.geteuid() != 0 or args != [CONFIRM]:
        print("Requires root and exact confirmation; no device was opened.", file=sys.stderr)
        return 64
    lock = port = None
    try:
        lock = helper.protected_fd("/run/awcc-x17r1-keyboard-led.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + 10
        with patch.object(helper, "find_device", find_device_44):
            port = helper.KeyboardPort()
            if time.monotonic() >= deadline:
                raise RuntimeError("Preflight expired before the frame.")
            result = helper.apply_frame(port, tuple((index, (0, 255, 0)) for index in helper.VERIFIED_IDS))
        print(json.dumps(result), flush=True)
        return 0 if not result["error"] and result["ack_count"] == 12 else 1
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
