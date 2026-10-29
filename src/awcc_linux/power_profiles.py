from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from .discovery import ALIENWARE_PLATFORM_PROFILE_PROVIDERS, find_platform_profile
from .profile_recovery import (
    PLATFORM_TO_DAEMON, DAEMON_TO_PLATFORM, VERIFICATION_DELAYS,
)
from .privileged import ProfileClient


# The x17 R1 test machine accepted power-saver initially, then reverted to
# balanced after roughly 1.2 seconds.  An immediate read-back is therefore not
# evidence that a profile is stable.  These are incremental delays and cover a
# two-second observation window without blocking the GTK thread.


def profile_observations_are_stable(target: str, observed: tuple[str, ...]) -> bool:
    """Only accept a request when every timed read-back matches the target."""

    return bool(observed) and all(value == target for value in observed)


def profile_routes_are_stable(
    daemon_target: str,
    platform_target: str,
    daemon_observed: tuple[str, ...],
    platform_observed: tuple[str | None, ...],
) -> bool:
    """Require PPD and the actual Alienware platform-profile to agree.

    A successful D-Bus request alone does not establish that the Alienware
    driver accepted the corresponding platform profile.
    """

    return (
        len(daemon_observed) == len(VERIFICATION_DELAYS)
        and len(platform_observed) == len(VERIFICATION_DELAYS)
        and profile_observations_are_stable(daemon_target, daemon_observed)
        and all(value == platform_target for value in platform_observed)
    )


def _read_alienware_platform_profile() -> str | None:
    root = find_platform_profile(
        Path("/sys/class/platform-profile"),
        ALIENWARE_PLATFORM_PROFILE_PROVIDERS,
    )
    if root is None:
        return None
    try:
        return (root / "profile").read_text(encoding="utf-8").strip() or None
    except (OSError, UnicodeError):
        return None


@dataclass(frozen=True, slots=True)
class PowerProfilesState:
    available: bool = False
    active: str | None = None
    profiles: tuple[str, ...] = ()
    performance_degraded: str = ""

    def supports_platform_profile(self, profile: str) -> bool:
        target = PLATFORM_TO_DAEMON.get(profile)
        return self.available and target is not None and target in self.profiles

    def block_reason(self, profile: str) -> str | None:
        target = PLATFORM_TO_DAEMON.get(profile)
        if target is None:
            return "power-profiles-daemon không quản lý profile này."
        if target not in self.profiles:
            return f"power-profiles-daemon không công bố mode {target}."
        return None

    def warning(self, profile: str) -> str | None:
        target = PLATFORM_TO_DAEMON.get(profile)
        if target == "performance" and self.performance_degraded:
            return f"Performance có thể bị giới hạn: {self.performance_degraded}."
        return None


@dataclass(frozen=True, slots=True)
class PowerProfileResult:
    ok: bool
    message: str
    final_profile: str | None = None


class PowerProfilesClient:
    """Read-only D-Bus state; the profile helper owns complete PPD transactions."""

    def __init__(
        self,
        platform_profile_reader: Callable[[], str | None] = _read_alienware_platform_profile,
    ) -> None:
        if platform_profile_reader is not _read_alienware_platform_profile:
            raise ValueError("PPD verification now belongs to the privileged helper; client-side fault injection is unsupported.")
        self._writer = ProfileClient()
        self.proxy: Gio.DBusProxy | None = None
        try:
            self.proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SYSTEM,
                Gio.DBusProxyFlags.NONE,
                None,
                "net.hadess.PowerProfiles",
                "/net/hadess/PowerProfiles",
                "net.hadess.PowerProfiles",
                None,
            )
        except GLib.Error:
            self.proxy = None
        self.state = self._read_state()
        if self.proxy is not None:
            self.proxy.connect("g-properties-changed", self._properties_changed)

    @staticmethod
    def _unpack(proxy: Gio.DBusProxy, name: str, fallback):
        value = proxy.get_cached_property(name)
        return fallback if value is None else value.unpack()

    def _read_state(self) -> PowerProfilesState:
        if self.proxy is None:
            return PowerProfilesState()
        active = self._unpack(self.proxy, "ActiveProfile", "")
        raw_profiles = self._unpack(self.proxy, "Profiles", [])
        profiles = tuple(
            str(item["Profile"])
            for item in raw_profiles
            if isinstance(item, dict) and "Profile" in item
        )
        degraded = self._unpack(self.proxy, "PerformanceDegraded", "")
        return PowerProfilesState(True, str(active) or None, profiles, str(degraded))

    def refresh(self) -> PowerProfilesState:
        self.state = self._read_state()
        return self.state

    def _properties_changed(self, *_args) -> None:
        self.refresh()

    @property
    def busy(self):
        return self._writer.busy

    @property
    def available(self):
        return self._writer.available

    @property
    def unavailable_reason(self):
        return self._writer.unavailable_reason

    def set_platform_profile(
        self,
        profile: str,
        callback: Callable[[PowerProfileResult], None],
    ) -> bool:
        if self.busy:
            return False
        target = PLATFORM_TO_DAEMON.get(profile)
        if target is None:
            callback(PowerProfileResult(False, "Mode không thuộc power-profiles-daemon."))
            return False
        reason = self.state.block_reason(profile)
        if reason is not None:
            callback(PowerProfileResult(False, reason))
            return False

        return self._writer.set_profile(profile, lambda result: self._finish(
            callback, PowerProfileResult(result.ok, result.message, result.final_profile)), via_ppd=True)

    def _finish(
        self,
        callback: Callable[[PowerProfileResult], None],
        result: PowerProfileResult,
    ) -> bool:
        self.refresh()
        callback(result)
        return GLib.SOURCE_REMOVE
