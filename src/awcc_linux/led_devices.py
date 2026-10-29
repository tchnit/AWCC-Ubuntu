"""Passive sysfs inventory, never a HID protocol probe or write capability."""
from __future__ import annotations

import hashlib
from pathlib import Path
import re


KNOWN_DEVICES = {
    (0x187C, 0x0550): "Alienware AW-ELC / chassis candidate",
    (0x0D62, 0xBABC): "Darfon keyboard / lighting candidate",
}


def inventory(sys_root: Path = Path("/sys")) -> dict:
    devices, errors = [], []
    directory = sys_root / "class/hidraw"
    try:
        nodes = sorted(directory.iterdir())
    except OSError as exc:
        return dict(devices=[], errors=[f"Cannot enumerate hidraw sysfs: {exc}"],
                    hardware_writes=False, mapping_verified=False)
    for node in nodes:
        if not re.fullmatch(r"hidraw[0-9]+", node.name):
            continue
        try:
            text = (node / "device/uevent").read_text()
            fields = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
            match = re.fullmatch(r"0003:([0-9A-Fa-f]{8}):([0-9A-Fa-f]{8})", fields.get("HID_ID", ""))
            if not match:
                continue
            identity = tuple(int(value, 16) for value in match.groups())
            if identity not in KNOWN_DEVICES:
                continue
        except OSError as exc:
            errors.append(f"{node.name}: {exc}")
            continue
        item = dict(role=KNOWN_DEVICES[identity], usb_id="%04x:%04x" % identity,
                    name=fields.get("HID_NAME", ""), node=f"/dev/{node.name}",
                    sysfs_device=str((node / "device").resolve()),
                    descriptor_bytes=None, descriptor_sha256=None)
        try:
            # This is the kernel's cached descriptor, not a feature-report ioctl.
            with (node / "device/report_descriptor").open("rb") as stream:
                descriptor = stream.read(4097)
            if len(descriptor) > 4096:
                errors.append(f"{node.name}: report descriptor exceeds 4096 bytes")
            else:
                item.update(descriptor_bytes=len(descriptor),
                            descriptor_sha256=hashlib.sha256(descriptor).hexdigest())
        except OSError as exc:
            errors.append(f"{node.name}: descriptor unavailable: {exc}")
        devices.append(item)
    return dict(devices=devices, errors=errors, hardware_writes=False, mapping_verified=False)
