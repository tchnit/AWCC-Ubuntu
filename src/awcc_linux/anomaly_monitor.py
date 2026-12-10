"""Read-only sustained thermal and fan-stall anomaly detector."""
from __future__ import annotations

from dataclasses import dataclass
import math
import time
from typing import Callable

from .models import SystemSnapshot


@dataclass(frozen=True, slots=True)
class AnomalyAlert:
    code: str
    severity: str  # "warning" | "critical"
    title: str
    body: str


class AnomalyMonitor:
    """Detect sustained overheating (>= 90 C) and fan stalls (0 RPM while hot)."""

    def __init__(
        self,
        *,
        temp_threshold_c: float = 90.0,
        temp_sustain_seconds: float = 10.0,
        fan_stall_temp_c: float = 65.0,
        fan_stall_sustain_seconds: float = 6.0,
        cooldown_seconds: float = 120.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.temp_threshold_c = temp_threshold_c
        self.temp_sustain_seconds = temp_sustain_seconds
        self.fan_stall_temp_c = fan_stall_temp_c
        self.fan_stall_sustain_seconds = fan_stall_sustain_seconds
        self.cooldown_seconds = cooldown_seconds
        self.clock = clock
        self._condition_since: dict[str, float] = {}
        self._last_notified: dict[str, float] = {}

    def reset(self) -> None:
        self._condition_since.clear()
        self._last_notified.clear()

    def _check_sustained(self, key: str, active: bool, sustain: float, now: float) -> bool:
        if not active:
            self._condition_since.pop(key, None)
            return False
        since = self._condition_since.setdefault(key, now)
        if now - since < sustain:
            return False
        last = self._last_notified.get(key, float("-inf"))
        if now - last < self.cooldown_seconds:
            return False
        self._last_notified[key] = now
        return True

    def check(self, state: SystemSnapshot, *, stale: bool = False, lang: str = "vi") -> list[AnomalyAlert]:
        if stale:
            self._condition_since.clear()
            return []
        now = self.clock()
        alerts: list[AnomalyAlert] = []
        is_vi = lang == "vi"

        observed = set()
        hottest = 0.0
        for sensor in state.temperatures:
            if not math.isfinite(sensor.celsius):
                continue
            hottest = max(hottest, sensor.celsius)
            key = f"overheat:{sensor.label.casefold()}"
            observed.add(key)
            is_hot = sensor.celsius >= self.temp_threshold_c
            if self._check_sustained(key, is_hot, self.temp_sustain_seconds, now):
                if is_vi:
                    title = f"Cảnh báo nhiệt độ cao: {sensor.label}"
                    body = f"{sensor.label} đang giữ {sensor.celsius:.0f} °C (≥ {self.temp_threshold_c:.0f} °C). Hãy kiểm tra tản nhiệt hoặc bật BOOST."
                else:
                    title = f"High Temperature Alert: {sensor.label}"
                    body = f"{sensor.label} has stayed at {sensor.celsius:.0f} °C (≥ {self.temp_threshold_c:.0f} °C). Check cooling or trigger BOOST."
                alerts.append(AnomalyAlert(key, "critical", title, body))

        fans = state.awcc_fans or state.fans
        for fan in fans:
            key = f"fan-stall:{fan.channel}"
            observed.add(key)
            stalled = (
                hottest >= self.fan_stall_temp_c
                and fan.rpm is not None
                and fan.rpm == 0
            )
            if self._check_sustained(key, stalled, self.fan_stall_sustain_seconds, now):
                if is_vi:
                    title = f"Cảnh báo quạt bất thường: {fan.label} {fan.channel}"
                    body = f"{fan.label} {fan.channel} báo 0 RPM trong khi nhiệt độ đạt {hottest:.0f} °C."
                else:
                    title = f"Fan Stall Alert: {fan.label} {fan.channel}"
                    body = f"{fan.label} {fan.channel} reports 0 RPM while system temperature is {hottest:.0f} °C."
                alerts.append(AnomalyAlert(key, "critical", title, body))

        for missing in self._condition_since.keys() - observed:
            del self._condition_since[missing]
        return alerts
