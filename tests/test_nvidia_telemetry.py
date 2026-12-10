from __future__ import annotations

import subprocess
import unittest
from unittest.mock import Mock

from awcc_linux.models import Temperature
from awcc_linux.nvidia_telemetry import NvidiaSample, NvidiaTelemetryReader, _number


class NvidiaTelemetryReaderTests(unittest.TestCase):
    def test_number_helper_parses_valid_and_rejects_invalid(self):
        self.assertEqual(_number("42.5", 100), 42.5)
        self.assertEqual(_number("0", 100), 0.0)
        self.assertEqual(_number("100", 100), 100.0)
        self.assertIsNone(_number("101", 100))
        self.assertIsNone(_number("-1", 100))
        self.assertIsNone(_number("nan", 100))
        self.assertIsNone(_number("inf", 100))
        self.assertIsNone(_number("N/A", 100))
        self.assertIsNone(_number("", 100))

    def test_single_gpu_parses_temperature_and_metrics(self):
        run = Mock(return_value=subprocess.CompletedProcess([], 0, "45.0, 210, 15, 2100\n", ""))
        which = Mock(return_value="/usr/bin/nvidia-smi")
        reader = NvidiaTelemetryReader(run=run, which=which)

        sample = reader.sample()
        self.assertEqual(sample.temperatures, (Temperature(1, "GPU", 45.0, "NVIDIA NVML"),))
        self.assertEqual(sample.gpu_frequency, 210.0)
        self.assertEqual(sample.gpu_percent, 15.0)
        self.assertEqual(sample.gpu_max, 2100.0)

        # Helper methods return matching portions
        self.assertEqual(reader.read_temperatures(), (Temperature(1, "GPU", 45.0, "NVIDIA NVML"),))
        self.assertEqual(reader.read_gpu_metrics(), (210.0, 15.0, 2100.0))

        # Because called within cache TTL, run was only called ONCE
        self.assertEqual(run.call_count, 1)

    def test_multi_gpu_labels_gpus_with_index(self):
        output = "45.0, 210, 15, 2100\n55.0, 1200, 50, 1800\n"
        run = Mock(return_value=subprocess.CompletedProcess([], 0, output, ""))
        which = Mock(return_value="/usr/bin/nvidia-smi")
        reader = NvidiaTelemetryReader(run=run, which=which)

        sample = reader.sample()
        self.assertEqual(len(sample.temperatures), 2)
        self.assertEqual(sample.temperatures[0], Temperature(1, "GPU 0", 45.0, "NVIDIA NVML"))
        self.assertEqual(sample.temperatures[1], Temperature(2, "GPU 1", 55.0, "NVIDIA NVML"))
        self.assertEqual(sample.gpu_frequency, 210.0)
        self.assertEqual(sample.gpu_percent, 15.0)
        self.assertEqual(sample.gpu_max, 2100.0)

    def test_cache_expires_after_ttl(self):
        now = [100.0]
        run = Mock(return_value=subprocess.CompletedProcess([], 0, "45.0, 210, 15, 2100\n", ""))
        which = Mock(return_value="/usr/bin/nvidia-smi")
        reader = NvidiaTelemetryReader(run=run, which=which, clock=lambda: now[0], cache_ttl=0.1)

        # First call at t=100.0
        reader.read_temperatures()
        self.assertEqual(run.call_count, 1)

        # Second call at t=100.05 (< 0.1s TTL) uses cache
        now[0] = 100.05
        reader.read_gpu_metrics()
        self.assertEqual(run.call_count, 1)

        # Third call at t=100.15 (> 0.1s TTL) triggers new query
        now[0] = 100.15
        reader.read_gpu_metrics()
        self.assertEqual(run.call_count, 2)

    def test_slow_nvidia_smi_query_caches_from_completion_time(self):
        now = [100.0]

        def slow_run(*_args, **_kwargs):
            now[0] += 0.25  # Query itself took longer than 0.1s TTL
            return subprocess.CompletedProcess([], 0, "52.0, 1500, 40, 2100\n", "")

        run = Mock(side_effect=slow_run)
        which = Mock(return_value="/usr/bin/nvidia-smi")
        reader = NvidiaTelemetryReader(run=run, which=which, clock=lambda: now[0], cache_ttl=0.1)

        reader.read_temperatures()
        self.assertEqual(run.call_count, 1)

        # Immediately reading GPU metrics on the same tick (0.01s later) must hit cache
        now[0] += 0.01
        freq, pct, maximum = reader.read_gpu_metrics()
        self.assertEqual(run.call_count, 1)
        self.assertEqual((freq, pct, maximum), (1500.0, 40.0, 2100.0))

    def test_missing_nvidia_smi_returns_empty_sample(self):
        run = Mock()
        which = Mock(return_value=None)
        reader = NvidiaTelemetryReader(run=run, which=which)

        self.assertEqual(reader.read_temperatures(), ())
        self.assertEqual(reader.read_gpu_metrics(), (None, None, None))
        run.assert_not_called()

    def test_nonzero_returncode_or_timeout_returns_empty_sample(self):
        run = Mock(side_effect=subprocess.TimeoutExpired("nvidia-smi", 2))
        which = Mock(return_value="/usr/bin/nvidia-smi")
        reader = NvidiaTelemetryReader(run=run, which=which)

        self.assertEqual(reader.read_temperatures(), ())
        self.assertEqual(reader.read_gpu_metrics(), (None, None, None))

        run.side_effect = None
        run.return_value = subprocess.CompletedProcess([], 1, "", "GPU fallen off bus")
        reader._last_time = -1.0
        self.assertEqual(reader.read_temperatures(), ())
        self.assertEqual(reader.read_gpu_metrics(), (None, None, None))

    def test_corrupt_or_partial_output_handled_gracefully(self):
        which = Mock(return_value="/usr/bin/nvidia-smi")
        for bad_output in ("", "N/A, nan, 200, inf", "bad line without commas\n"):
            run = Mock(return_value=subprocess.CompletedProcess([], 0, bad_output, ""))
            reader = NvidiaTelemetryReader(run=run, which=which)
            sample = reader.sample()
            self.assertEqual(sample.temperatures, ())
