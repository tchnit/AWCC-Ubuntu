"""Unprivileged desktop resource telemetry; never part of the control helper."""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import time
from typing import Callable

from .models import SystemSnapshot
from .nvidia_telemetry import NvidiaTelemetryReader


@dataclass(frozen=True, slots=True)
class ResourceMetrics:
    cpu_mhz: float | None = None
    cpu_percent: float | None = None
    gpu_mhz: float | None = None
    gpu_percent: float | None = None
    ram_used_bytes: int | None = None
    ram_total_bytes: int | None = None
    cpu_max_mhz: float | None = None
    gpu_max_mhz: float | None = None
    igpu_percent: float | None = None


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    hardware: SystemSnapshot
    resources: ResourceMetrics
    monotonic_at: float | None = None
    ac_online: bool | None = None


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def _number(value: str, maximum: float) -> float | None:
    try:
        number = float(value.strip())
    except ValueError:
        return None
    return number if math.isfinite(number) and 0 <= number <= maximum else None


class ResourceReader:
    """Sample counters without sleeping; first CPU utilization is unknown."""

    def __init__(
        self,
        proc_root: Path = Path("/proc"),
        sys_root: Path = Path("/sys"),
        gpu_reader: Callable[[], tuple[float | None, float | None, float | None]] | None = None,
    ):
        self.proc_root = proc_root
        self.sys_root = sys_root
        self.gpu_reader = gpu_reader
        self._nvidia_reader: NvidiaTelemetryReader | None = None
        self._previous_cpu: tuple[int, int] | None = None
        self._previous_igpu: tuple[int, dict] | None = None
        self._igpu_paths: list[Path] = []
        self._igpu_discovery_at = 0.0

    def _discover_igpu_paths(self) -> list[Path]:
        paths: list[Path] = []
        try:
            proc_entries = os.scandir(self.proc_root)
        except OSError:
            return paths
        with proc_entries:
            for entry in proc_entries:
                if not entry.name.isdecimal():
                    continue
                fd_dir = os.path.join(entry.path, "fd")
                try:
                    fd_entries = os.scandir(fd_dir)
                except OSError:
                    continue
                with fd_entries:
                    for fd_entry in fd_entries:
                        try:
                            target = os.readlink(fd_entry.path)
                        except OSError:
                            continue
                        if target.startswith(("/dev/dri/card", "/dev/dri/renderD")):
                            paths.append(Path(entry.path) / "fdinfo" / fd_entry.name)
        return paths

    def _igpu_percent(self) -> float | None:
        counters, capacities = {}, {}
        discovery_at = time.monotonic()
        # Discover new clients every two seconds; sample known counters at the selected refresh rate.
        if discovery_at >= self._igpu_discovery_at:
            self._igpu_paths = self._discover_igpu_paths()
            self._igpu_discovery_at = discovery_at + 2
        for path in self._igpu_paths:
            fields = dict(line.split(":", 1) for line in
                          _read(path).splitlines() if ":" in line)
            fields = {key: value.strip() for key, value in fields.items()}
            # Intel's integrated PCI function; keep discrete Intel/NVIDIA clients separate.
            device, client = fields.get("drm-pdev", ""), fields.get("drm-client-id", "")
            if fields.get("drm-driver") not in ("i915", "xe") or not device.endswith(":00:02.0") or not client.isdecimal():
                continue
            for key, value in fields.items():
                if not key.startswith("drm-engine-") or key.startswith("drm-engine-capacity-"):
                    continue
                engine = key.removeprefix("drm-engine-")
                parts = value.split()
                capacity = fields.get(f"drm-engine-capacity-{engine}", "1")
                if len(parts) != 2 or not parts[0].isdecimal() or parts[1] != "ns" or not capacity.isdecimal() or int(capacity) <= 0:
                    continue
                identity = device, client, engine
                counters[identity] = max(counters.get(identity, 0), int(parts[0]))
                capacities[engine] = max(capacities.get(engine, 1), int(capacity))
        now = time.monotonic_ns()
        previous = self._previous_igpu
        if previous is not None:
            # Drivers may temporarily report counters below their previous high-water mark.
            counters = {key: max(value, previous[1].get(key, 0)) for key, value in counters.items()}
        self._previous_igpu = now, counters
        if previous is None or now <= previous[0]:
            return None
        busy = {}
        for key, value in counters.items():
            if key in previous[1]:
                engine = key[2]
                busy[engine] = busy.get(engine, 0) + value - previous[1][key]
        # The busiest engine represents load; independent engines can run simultaneously.
        return min(100.0, max(100 * value / (now - previous[0]) / capacities[engine]
                             for engine, value in busy.items())) if busy else None

    def _cpu_percent(self) -> float | None:
        lines = _read(self.proc_root / "stat").splitlines()
        aggregate = next((line.split()[1:] for line in lines if line.startswith("cpu ")), [])
        try:
            counters = tuple(int(value) for value in aggregate[:8])
        except ValueError:
            counters = ()
        if len(counters) < 4 or any(value < 0 for value in counters):
            self._previous_cpu = None
            return None
        total = sum(counters)  # guest/guest_nice already included in user/nice.
        idle = counters[3] + (counters[4] if len(counters) > 4 else 0)
        previous, self._previous_cpu = self._previous_cpu, (total, idle)
        if previous is None:
            return None
        delta_total, delta_idle = total - previous[0], idle - previous[1]
        if delta_total <= 0 or not 0 <= delta_idle <= delta_total:
            return None
        return 100.0 * (delta_total - delta_idle) / delta_total

    def _cpu_mhz(self) -> float | None:
        frequencies = []
        for path in (self.sys_root / "devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"):
            khz = _number(_read(path), 10_000_000)
            if khz is not None and khz > 0:
                frequencies.append(khz / 1000)
        if not frequencies:
            for line in _read(self.proc_root / "cpuinfo").splitlines():
                key, separator, value = line.partition(":")
                if separator and key.strip() == "cpu MHz":
                    mhz = _number(value, 10_000)
                    if mhz is not None and mhz > 0:
                        frequencies.append(mhz)
        return sum(frequencies) / len(frequencies) if frequencies else None

    def _cpu_max_mhz(self) -> float | None:
        frequencies = [_number(_read(path), 10_000_000) for path in
                       (self.sys_root / "devices/system/cpu").glob("cpu[0-9]*/cpufreq/cpuinfo_max_freq")]
        valid = [value / 1000 for value in frequencies if value is not None and value > 0]
        return sum(valid) / len(valid) if valid else None

    def _memory(self) -> tuple[int | None, int | None]:
        values = {}
        for line in _read(self.proc_root / "meminfo").splitlines():
            fields = line.split()
            if len(fields) != 3 or fields[2] != "kB":
                continue
            try:
                value = int(fields[1])
            except ValueError:
                continue
            if value >= 0:
                values[fields[0].rstrip(":")] = value * 1024
        total, available = values.get("MemTotal"), values.get("MemAvailable")
        if total is None or total <= 0:
            return None, None
        if available is None or available > total:
            return None, total
        return total - available, total

    def _gpu(self) -> tuple[float | None, float | None, float | None]:
        if self._nvidia_reader is None:
            self._nvidia_reader = NvidiaTelemetryReader()
        return self._nvidia_reader.read_gpu_metrics()

    def read(self) -> ResourceMetrics:
        percent = self._cpu_percent()
        frequency = self._cpu_mhz()
        used, total = self._memory()
        gpu_frequency, gpu_percent, gpu_max = (
            self.gpu_reader() if self.gpu_reader is not None else self._gpu()
        )
        return ResourceMetrics(frequency, percent, gpu_frequency, gpu_percent, used, total,
                               self._cpu_max_mhz(), gpu_max, self._igpu_percent())
