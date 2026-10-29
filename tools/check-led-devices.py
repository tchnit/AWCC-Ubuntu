#!/usr/bin/python3
"""Print passive LED-candidate inventory. No HID open/ioctl, USB probe or sudo."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from awcc_linux.led_devices import inventory

result = inventory()
print(json.dumps(result, indent=2, ensure_ascii=False))
raise SystemExit(1 if result["errors"] else 0)
