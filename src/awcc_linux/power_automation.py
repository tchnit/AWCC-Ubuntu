"""Read-only AC/Battery power-source detector and transition state machine."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import time
from typing import Callable


AC_PROFILE_OPTIONS = ("balanced", "performance", "quiet")
BATTERY_PROFILE_OPTIONS = ("low-power", "quiet", "balanced")


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None


def read_ac_online(sys_root: Path = Path("/sys")) -> bool | None:
    """Return True if AC mains is online, False if on battery, None if unknown."""
    if not isinstance(sys_root, Path):
        return None
    power_root = sys_root / "class/power_supply"
    try:
        entries = sorted(power_root.iterdir())
    except OSError:
        return None
    mains_values: list[bool] = []
    for entry in entries:
        if _read_text(entry / "type") == "Mains":
            online = _read_text(entry / "online")
            if online in ("0", "1"):
                mains_values.append(online == "1")
    if mains_values:
        return any(mains_values)
    # Fallback for sysfs fixtures that expose AC*/online without type=Mains.
    ac_values: list[bool] = []
    for entry in entries:
        if entry.name.startswith("AC"):
            online = _read_text(entry / "online")
            if online in ("0", "1"):
                ac_values.append(online == "1")
    return any(ac_values) if ac_values else None


@dataclass(frozen=True, slots=True)
class PowerTransition:
    on_ac: bool
    target_profile: str
    led_stealth: bool


class PowerSourceMonitor:
    """Detect real AC <-> Battery transitions with cooldown; never fires on initial baseline."""

    def __init__(
        self,
        cooldown_seconds: float = 5.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.clock = clock
        self.last_on_ac: bool | None = None
        self._last_trigger_at: float = float("-inf")

    def reset(self) -> None:
        self.last_on_ac = None
        self._last_trigger_at = float("-inf")

    def observe(
        self,
        on_ac: bool | None,
        *,
        enabled: bool,
        ac_profile: str,
        battery_profile: str,
        battery_led_stealth: bool,
    ) -> PowerTransition | None:
        if on_ac is None:
            return None
        previous = self.last_on_ac
        if previous is None or not enabled:
            self.last_on_ac = on_ac
            return None
        if previous == on_ac:
            return None
        now = self.clock()
        if now - self._last_trigger_at < self.cooldown_seconds:
            return None
        self.last_on_ac = on_ac
        self._last_trigger_at = now
        if on_ac:
            target = ac_profile if ac_profile in AC_PROFILE_OPTIONS else "balanced"
            return PowerTransition(on_ac=True, target_profile=target, led_stealth=False)
        target = battery_profile if battery_profile in BATTERY_PROFILE_OPTIONS else "low-power"
        return PowerTransition(on_ac=False, target_profile=target, led_stealth=battery_led_stealth)
