"""Thread-safe single-flight NVIDIA telemetry sampler."""
from __future__ import annotations

import math
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Callable

from .models import Temperature

_NVIDIA_COMMAND = (
    "nvidia-smi",
    "--query-gpu=temperature.gpu,clocks.current.graphics,utilization.gpu,clocks.max.graphics",
    "--format=csv,noheader,nounits",
)


def _number(value: str, maximum: float) -> float | None:
    try:
        number = float(value.strip())
    except ValueError:
        return None
    return number if math.isfinite(number) and 0 <= number <= maximum else None


@dataclass(frozen=True, slots=True)
class NvidiaSample:
    temperatures: tuple[Temperature, ...] = ()
    gpu_frequency: float | None = None
    gpu_percent: float | None = None
    gpu_max: float | None = None


class NvidiaTelemetryReader:
    """Thread-safe cached sampler for NVIDIA GPU telemetry via nvidia-smi.

    Queries temperature, graphics clock, utilization, and maximum clock in
    a single nvidia-smi invocation. A short cache TTL (default 100ms) allows
    HardwareBackend (temperatures) and ResourceReader (clocks and load) to share
    a single process per dashboard snapshot tick without duplicate process spawning.
    """

    def __init__(
        self,
        command: tuple[str, ...] = _NVIDIA_COMMAND,
        cache_ttl: float = 0.1,
        run: Callable | None = None,
        which: Callable[[str], str | None] | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.command = command
        self.cache_ttl = cache_ttl
        self._run = run
        self._which = which
        self._clock = clock
        self._lock = threading.Lock()
        self._last_sample = NvidiaSample()
        self._last_time = -1.0

    @property
    def clock(self) -> Callable[[], float]:
        return self._clock or time.monotonic

    @property
    def which(self) -> Callable[[str], str | None]:
        return self._which or shutil.which

    @property
    def run(self) -> Callable:
        return self._run or subprocess.run

    def sample(self) -> NvidiaSample:
        with self._lock:
            now = self.clock()
            if self._last_time >= 0 and now - self._last_time < self.cache_ttl:
                return self._last_sample
            sample = self._query()
            self._last_sample = sample
            self._last_time = self.clock()
            return sample

    def read_temperatures(self) -> tuple[Temperature, ...]:
        return self.sample().temperatures

    def read_gpu_metrics(self) -> tuple[float | None, float | None, float | None]:
        sample = self.sample()
        return sample.gpu_frequency, sample.gpu_percent, sample.gpu_max

    def _query(self) -> NvidiaSample:
        if self.which("nvidia-smi") is None:
            return NvidiaSample()
        try:
            completed = self.run(
                self.command,
                check=False,
                capture_output=True,
                text=True,
                timeout=2,
            )
        except (OSError, subprocess.TimeoutExpired):
            return NvidiaSample()
        if completed.returncode != 0:
            return NvidiaSample()

        lines = completed.stdout.strip().splitlines()
        if not lines:
            return NvidiaSample()

        temperatures: list[Temperature] = []
        gpu_frequency: float | None = None
        gpu_percent: float | None = None
        gpu_max: float | None = None

        for index, raw_line in enumerate(lines):
            fields = [field.strip() for field in raw_line.split(",")]
            if len(fields) != 4:
                continue

            try:
                celsius = float(fields[0])
            except ValueError:
                celsius = float("nan")

            if math.isfinite(celsius) and 0 <= celsius <= 125:
                label = "GPU" if len(lines) == 1 else f"GPU {index}"
                temperatures.append(Temperature(index + 1, label, celsius, "NVIDIA NVML"))

            if index == 0:
                gpu_frequency = _number(fields[1], 10_000)
                gpu_percent = _number(fields[2], 100)
                gpu_max = _number(fields[3], 10_000)

        return NvidiaSample(
            temperatures=tuple(temperatures),
            gpu_frequency=gpu_frequency,
            gpu_percent=gpu_percent,
            gpu_max=gpu_max,
        )
