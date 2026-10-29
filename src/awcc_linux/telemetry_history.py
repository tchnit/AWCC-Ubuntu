"""Bounded, in-memory chart data from existing read-only snapshots."""
from __future__ import annotations

from collections import deque
import math
import time

from .resource_telemetry import DashboardSnapshot

HISTORY_SECONDS = 60
# Include suspend time so resuming the laptop leaves an honest gap.
HISTORY_CLOCK = time.CLOCK_BOOTTIME
MAX_SAMPLES = 1201
# shortcut: covers five minutes at 4 Hz; downsample if faster polling is added.
GAP_SECONDS = 10


def frequency_percent(current: float | None, maximum: float | None) -> float | None:
    if current is None or maximum is None or not math.isfinite(current) or not math.isfinite(maximum):
        return None
    return current / maximum * 100 if current >= 0 and maximum > 0 else None


class TelemetryHistory:
    def __init__(self) -> None:
        self.seconds = HISTORY_SECONDS
        self.samples: deque = deque(maxlen=MAX_SAMPLES)

    def append(self, snapshot: DashboardSnapshot | None, at: float) -> None:
        if self.samples and at <= self.samples[-1][0]:
            return
        groups = {}
        if snapshot is not None:
            hardware, resources = snapshot.hardware, snapshot.resources
            fans = hardware.awcc_fans or hardware.fans
            provider = "AWCC" if hardware.awcc_fans else "dell_smm"
            temperatures = {sensor.label: sensor.celsius for sensor in hardware.temperatures}
            for label in ("CPU", "GPU"):
                if not any(label.casefold() in key.casefold() for key in temperatures):
                    temperatures[label] = None
            groups = {
                "frequency": {"CPU": frequency_percent(resources.cpu_mhz, resources.cpu_max_mhz),
                              "GPU": frequency_percent(resources.gpu_mhz, resources.gpu_max_mhz)},
                "temperature": temperatures,
                "usage": {"CPU": resources.cpu_percent, "GPU": resources.gpu_percent},
                "memory": {
                    "Đang dùng": resources.ram_used_bytes / 1024 ** 3 if resources.ram_used_bytes is not None else None,
                    "Tổng RAM": resources.ram_total_bytes / 1024 ** 3 if resources.ram_total_bytes is not None else None,
                },
                "fans": {f"{provider} · {fan.label} {fan.channel}": fan.rpm for fan in fans},
                "running": {"Đang chạy": sum(fan.rpm > 0 for fan in fans)
                            if fans and all(fan.rpm is not None and math.isfinite(fan.rpm) for fan in fans) else None},
            }
            for values in groups.values():
                for label, value in values.items():
                    if value is not None and not math.isfinite(value):
                        values[label] = None
        self.samples.append((at, groups))
        self.prune(at)

    def prune(self, now: float) -> None:
        while self.samples and self.samples[0][0] < now - self.seconds:
            self.samples.popleft()

    def series(self, group: str, now: float) -> dict:
        self.prune(now)
        labels = sorted({label for _, groups in self.samples for label in groups.get(group, {})})
        result = {}
        for label in labels:
            segments, current, previous = [], None, None
            for at, groups in self.samples:
                value = groups.get(group, {}).get(label)
                if value is None:
                    current = None
                else:
                    if current is None or (previous is not None and at - previous >= GAP_SECONDS):
                        current = []
                        segments.append(current)
                    current.append((at, value))
                previous = at
            result[label] = segments
        return result
