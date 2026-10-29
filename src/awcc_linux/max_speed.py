"""Separately authorized SMM high-state request, not a manual fan session."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

from .profile_recovery import acquire_singleton

OPERATION = "smm-max-once"
CHANNELS = (1, 2, 3, 4)
STOCK_VERSION = "597467C636F648DDB75F4DC"


class MaxSpeedError(RuntimeError):
    def __init__(self, message, written=()):
        super().__init__(message)
        self.written = tuple(written)


def request_once(sys_root: Path = Path("/sys")) -> list[int]:
    """Preflight, four literal high-state writes, no readback/retry/auto toggle."""
    held = acquire_singleton()
    descriptors, written = [], []
    try:
        if (sys_root / "class/dmi/id/product_name").read_text().strip() != "Alienware x17 R1":
            raise MaxSpeedError("Không đúng Alienware x17 R1.")
        if ((sys_root / "class/dmi/id/bios_version").read_text().strip() != "1.27.0"
                or os.uname().release != "7.0.0-38-generic"):
            raise MaxSpeedError("BIOS/kernel khác bản đã đối chiếu.")
        module = sys_root / "module/dell_smm_hwmon"
        if (module / "srcversion").read_text().strip() != STOCK_VERSION:
            raise MaxSpeedError("Cần driver dell_smm gốc đã đối chiếu.")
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
        for channel in CHANNELS:
            descriptors.append(os.open(root / f"pwm{channel}", os.O_WRONLY | os.O_NOFOLLOW))
        deadline = time.monotonic() + 10
        for channel, descriptor in zip(CHANNELS, descriptors):
            if time.monotonic() >= deadline:
                raise MaxSpeedError("Yêu cầu hết hạn; không gửi tiếp.", written)
            # Stock driver maps255 to its highest discrete state, not255% RPM.
            if os.write(descriptor, b"255\n") != 4:
                raise MaxSpeedError(f"Ghi không đầy đủ ở kênh {channel}.", written)
            written.append(channel)
        return written
    except (OSError, RuntimeError) as exc:
        raise MaxSpeedError(str(exc), written) from exc
    finally:
        for descriptor in descriptors:
            os.close(descriptor)
        os.close(held)


def main(argv=None):
    if (sys.argv[1:] if argv is None else argv) != ["max-once"] or os.geteuid() != 0:
        return 64
    sys.dont_write_bytecode = True
    try:
        written = request_once()
        result = dict(ok=True, operation=OPERATION, value=255, written=written, error="")
    except (OSError, RuntimeError) as exc:
        result = dict(ok=False, operation=OPERATION, value=255,
                      written=list(getattr(exc, "written", ())), error=str(exc))
    # No RPM/temperature readback, restoration, sleep or background loop.
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
