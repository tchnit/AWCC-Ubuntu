from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from awcc_linux.resource_telemetry import ResourceReader


class ResourceTelemetryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.proc = self.root / "proc"
        self.sys = self.root / "sys"
        self.proc.mkdir()
        self.sys.mkdir()
        self.reader = ResourceReader(self.proc, self.sys)

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_cpu_percent_needs_two_samples_and_does_not_double_count_guests(self):
        self.write(self.proc / "stat", "cpu 100 0 0 900 0 0 0 0 1000 0\n")
        self.assertIsNone(self.reader._cpu_percent())
        self.write(self.proc / "stat", "cpu 150 0 0 950 0 0 0 0 2000 0\n")
        self.assertEqual(self.reader._cpu_percent(), 50)
        self.assertIsNone(self.reader._cpu_percent())  # No new interval.

    def drm_client(self, pid, fd, client, render, *, video=0, capacity=1, device="0000:00:02.0", driver="i915"):
        link = self.proc / str(pid) / "fd" / str(fd)
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.is_symlink():
            link.symlink_to("/dev/dri/renderD128")
        self.write(link.parent.parent / "fdinfo" / str(fd),
                   f"drm-driver: {driver}\ndrm-pdev: {device}\ndrm-client-id: {client}\n"
                   f"drm-engine-render: {render} ns\ndrm-engine-video: {video} ns\n"
                   f"drm-engine-capacity-video: {capacity}\n")

    def test_igpu_deduplicates_shared_clients_and_normalizes_engine_capacity(self):
        self.drm_client(10, 3, 1, 100, video=100)
        self.drm_client(20, 4, 1, 100, video=100)
        self.drm_client(10, 5, 2, 100, video=100)
        with patch("awcc_linux.resource_telemetry.time.monotonic_ns", side_effect=(0, 1000)):
            self.assertIsNone(self.reader._igpu_percent())
            self.drm_client(10, 3, 1, 200, video=900, capacity=2)
            self.drm_client(20, 4, 1, 200, video=900, capacity=2)
            self.drm_client(10, 5, 2, 200, video=100, capacity=2)
            self.assertEqual(self.reader._igpu_percent(), 40)

    def test_igpu_ignores_discrete_gpu_and_missing_or_invalid_counters(self):
        self.drm_client(10, 3, 1, 100, device="0000:01:00.0")
        self.drm_client(20, 4, 1, 100, driver="nvidia")
        self.drm_client(30, 5, 1, "nan", video=-1)
        with patch("awcc_linux.resource_telemetry.time.monotonic_ns", side_effect=(0, 1000)):
            self.assertIsNone(self.reader._igpu_percent())
            self.assertIsNone(self.reader._igpu_percent())

    def test_igpu_counter_regression_keeps_high_water_mark_and_missing_client_is_unknown(self):
        with patch("awcc_linux.resource_telemetry.time.monotonic_ns", side_effect=(0, 1000, 2000, 3000, 4000)):
            self.drm_client(10, 3, 1, 1000)
            self.assertIsNone(self.reader._igpu_percent())
            self.drm_client(10, 3, 1, 900)
            self.assertEqual(self.reader._igpu_percent(), 0)
            self.drm_client(10, 3, 1, 1100)
            self.assertEqual(self.reader._igpu_percent(), 10)
            (self.proc / "10/fd/3").unlink()
            (self.proc / "10/fdinfo/3").unlink()
            self.assertIsNone(self.reader._igpu_percent())
            self.drm_client(10, 3, 2, 500000)
            self.assertIsNone(self.reader._igpu_percent())

    def test_igpu_discovers_new_clients_without_rescanning_every_sample(self):
        with patch("awcc_linux.resource_telemetry.time.monotonic", side_effect=(10, 11, 12, 13)), patch(
            "awcc_linux.resource_telemetry.time.monotonic_ns", side_effect=(0, 1000, 2000, 3000)
        ):
            self.assertIsNone(self.reader._igpu_percent())
            self.drm_client(10, 3, 1, 100)
            self.assertIsNone(self.reader._igpu_percent())
            self.assertIsNone(self.reader._igpu_percent())
            self.drm_client(10, 3, 1, 300)
            self.assertEqual(self.reader._igpu_percent(), 20)

    def test_reset_or_malformed_cpu_counters_do_not_fabricate_load(self):
        self.write(self.proc / "stat", "cpu 100 0 0 900\n")
        self.reader._cpu_percent()
        self.write(self.proc / "stat", "cpu 10 0 0 90\n")
        self.assertIsNone(self.reader._cpu_percent())
        self.write(self.proc / "stat", "cpu invalid\n")
        self.assertIsNone(self.reader._cpu_percent())
        self.write(self.proc / "stat", "cpu 20 0 0 180\n")
        self.assertIsNone(self.reader._cpu_percent())
        self.write(self.proc / "stat", "cpu 30 0 0 270\n")
        self.assertEqual(self.reader._cpu_percent(), 10)

    def test_iowait_is_idle(self):
        self.write(self.proc / "stat", "cpu 100 0 0 900 0\n")
        self.reader._cpu_percent()
        self.write(self.proc / "stat", "cpu 110 0 0 900 90\n")
        self.assertEqual(self.reader._cpu_percent(), 10)

    def test_cpu_frequency_averages_valid_logical_threads_in_mhz(self):
        for index, value in enumerate(("2000000", "3000000", "N/A", "0")):
            self.write(self.sys / f"devices/system/cpu/cpu{index}/cpufreq/scaling_cur_freq", value)
        self.assertEqual(self.reader._cpu_mhz(), 2500)

    def test_cpu_frequency_can_fallback_to_cpuinfo(self):
        self.write(self.proc / "cpuinfo", "cpu MHz : 2100.5\ncpu MHz : nan\ncpu MHz : 2300.5\n")
        self.assertEqual(self.reader._cpu_mhz(), 2200.5)

    def test_cpu_max_uses_hardware_limit_and_ignores_invalid_threads(self):
        for index, value in enumerate(("4000000", "5000000", "0", "nan")):
            self.write(self.sys / f"devices/system/cpu/cpu{index}/cpufreq/cpuinfo_max_freq", value)
        self.assertEqual(self.reader._cpu_max_mhz(), 4500)
        with patch("awcc_linux.resource_telemetry.shutil.which", return_value=None):
            self.assertEqual(self.reader.read().cpu_max_mhz, 4500)

    def test_ram_uses_available_not_just_free_and_converts_kib_to_bytes(self):
        self.write(self.proc / "meminfo", "MemTotal: 16000 kB\nMemAvailable: 6000 kB\nMemFree: 1000 kB\nCached: 5000 kB\n")
        self.assertEqual(self.reader._memory(), (10000 * 1024, 16000 * 1024))

    def test_missing_or_invalid_available_memory_is_unknown(self):
        for content, expected in (
            ("MemTotal: 16000 kB\n", (None, 16000 * 1024)),
            ("MemTotal: 16000 kB\nMemAvailable: 18000 kB\n", (None, 16000 * 1024)),
            ("MemTotal: 0 kB\n", (None, None)),
            ("MemTotal: -1 kB\n", (None, None)),
        ):
            self.write(self.proc / "meminfo", content)
            self.assertEqual(self.reader._memory(), expected)

    def test_gpu_query_reads_current_max_graphics_clock_and_utilization(self):
        with patch("awcc_linux.resource_telemetry.shutil.which", return_value="/usr/bin/nvidia-smi"), patch(
            "awcc_linux.resource_telemetry.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, "210, 0, 2100\n", ""),
        ) as run:
            self.assertEqual(self.reader._gpu(), (210, 0, 2100))
        self.assertEqual(run.call_args.args[0], ["nvidia-smi", "--query-gpu=clocks.current.graphics,utilization.gpu,clocks.max.graphics", "--format=csv,noheader,nounits", "--id=0"])
        self.assertEqual(run.call_args.kwargs["timeout"], 2)

    def test_bad_gpu_fields_are_independently_unknown(self):
        with patch("awcc_linux.resource_telemetry.shutil.which", return_value="nvidia-smi"), patch(
            "awcc_linux.resource_telemetry.subprocess.run",
        ) as run:
            for output, expected in (("N/A, 42, 2100", (None, 42, 2100)), ("1500, nan, N/A", (1500, None, None)), ("inf, 101, inf", (None, None, None)), ("bad output", (None, None, None)), ("100, 10, 2100\n200, 20, 2100", (None, None, None))):
                run.return_value = subprocess.CompletedProcess([], 0, output, "")
                self.assertEqual(self.reader._gpu(), expected)

    def test_gpu_failure_does_not_hide_cpu_or_memory(self):
        self.write(self.proc / "cpuinfo", "cpu MHz : 2100\n")
        self.write(self.proc / "meminfo", "MemTotal: 16000 kB\nMemAvailable: 6000 kB\n")
        with patch("awcc_linux.resource_telemetry.shutil.which", return_value="nvidia-smi"), patch(
            "awcc_linux.resource_telemetry.subprocess.run", side_effect=subprocess.TimeoutExpired("nvidia-smi", 2),
        ):
            metrics = self.reader.read()
        self.assertEqual(metrics.cpu_mhz, 2100)
        self.assertEqual(metrics.ram_used_bytes, 10000 * 1024)
        self.assertIsNone(metrics.gpu_mhz)
        self.assertIsNone(metrics.gpu_percent)

    def test_missing_resource_files_and_gpu_degrade_to_unknown(self):
        with patch("awcc_linux.resource_telemetry.shutil.which", return_value=None):
            metrics = self.reader.read()
        self.assertTrue(all(getattr(metrics, key) is None for key in metrics.__dataclass_fields__))
