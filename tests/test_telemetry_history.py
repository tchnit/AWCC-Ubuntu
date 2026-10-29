from dataclasses import replace
from datetime import datetime, timezone
import math
import unittest

from awcc_linux.models import AwccFan, Fan, ProfileState, SystemSnapshot, Temperature
from awcc_linux.resource_telemetry import DashboardSnapshot, ResourceMetrics
from awcc_linux.telemetry_history import HISTORY_SECONDS, MAX_SAMPLES, TelemetryHistory


class TelemetryHistoryTests(unittest.TestCase):
    def setUp(self):
        self.history = TelemetryHistory()
        self.snapshot = DashboardSnapshot(
            SystemSnapshot(datetime.now(timezone.utc), "fixture", "fixture", "fixture", ProfileState("balanced"),
                           temperatures=(Temperature(1, "CPU", 45), Temperature(2, "GPU", 39)),
                           awcc_fans=(AwccFan(1, "CPU Fan", 3000, None, None, 0),)),
            ResourceMetrics(2500, 15, 1200, 35, 8 * 1024 ** 3, 16 * 1024 ** 3, 5000, 2400),
        )

    def test_units_fan_provider_and_all_sensor_values_come_from_snapshot(self):
        self.history.append(self.snapshot, 0)
        groups = self.history.samples[0][1]
        self.assertEqual(groups["frequency"], {"CPU": 50, "GPU": 50})
        self.assertEqual(groups["usage"], {"CPU": 15, "GPU": 35})
        self.assertEqual(groups["temperature"], {"CPU": 45, "GPU": 39})
        self.assertEqual(groups["memory"], {"Đang dùng": 8, "Tổng RAM": 16})
        self.assertEqual(groups["fans"], {"AWCC · CPU Fan 1": 3000})
        self.assertEqual(groups["running"], {"Đang chạy": 1})

    def test_history_is_bounded_by_count_and_time(self):
        self.assertEqual(HISTORY_SECONDS, 60)
        self.assertEqual(MAX_SAMPLES, 1201)
        for index in range(2000):
            self.history.append(self.snapshot, index / 100)
        self.assertEqual(len(self.history.samples), MAX_SAMPLES)
        self.history.append(self.snapshot, 1000)
        self.assertEqual(len(self.history.samples), 1)
        self.history.series("frequency", 1000 + HISTORY_SECONDS + 1)
        self.assertFalse(self.history.samples)

    def test_fast_refresh_retains_full_selected_history_without_unbounded_samples(self):
        self.history.seconds = 300
        for index in range(1201):
            self.history.append(self.snapshot, index * .25)
        self.assertEqual(len(self.history.samples), 1201)
        self.assertEqual(self.history.samples[0][0], 0)
        self.history.seconds = 60
        self.history.prune(300)
        self.assertEqual(len(self.history.samples), 241)
        self.assertEqual(self.history.samples[0][0], 240)

    def test_sub_minute_windows_prune_to_selected_duration(self):
        for seconds in (15, 30):
            with self.subTest(seconds=seconds):
                history = TelemetryHistory()
                for index in range(61):
                    history.append(self.snapshot, index)
                history.seconds = seconds
                series = history.series("temperature", 60)
                self.assertEqual(len(history.samples), seconds + 1)
                self.assertEqual(history.samples[0][0], 60 - seconds)
                self.assertEqual(series["CPU"][0][0], (60 - seconds, 45))
                self.assertEqual(series["CPU"][0][-1], (60, 45))

    def test_frequency_percentage_requires_valid_maximum_and_preserves_over_limit(self):
        for current, maximum, expected in ((2500, 5000, 50), (0, 5000, 0),
                                           (5500, 5000, 110), (2500, None, None),
                                           (2500, 0, None), (2500, -1, None),
                                           (2500, math.inf, None), (-1, 5000, None)):
            with self.subTest(current=current, maximum=maximum):
                history = TelemetryHistory()
                history.append(replace(self.snapshot, resources=ResourceMetrics(
                    cpu_mhz=current, cpu_max_mhz=maximum)), 0)
                actual = history.samples[-1][1]["frequency"]["CPU"]
                if expected is None:
                    self.assertIsNone(actual)
                else:
                    self.assertAlmostEqual(actual, expected)

    def test_missing_failure_and_long_poll_gap_break_lines_while_zero_is_preserved(self):
        self.history.append(self.snapshot, 0)
        self.history.append(replace(self.snapshot, resources=ResourceMetrics(cpu_mhz=0, cpu_max_mhz=5000)), 1)
        self.history.append(None, 2)
        self.history.append(self.snapshot, 3)
        self.history.append(self.snapshot, 20)
        data = self.history.series("frequency", 20)
        self.assertEqual(data["CPU"], [[(0, 50), (1, 0)], [(3, 50)], [(20, 50)]])
        self.assertEqual(data["GPU"], [[(0, 50)], [(3, 50)], [(20, 50)]])

    def test_new_or_removed_sensor_has_no_fabricated_history(self):
        self.history.append(self.snapshot, 0)
        self.history.append(replace(self.snapshot, hardware=replace(
            self.snapshot.hardware, temperatures=(Temperature(3, "SODIMM", 37),))), 1)
        self.history.append(self.snapshot, 2)
        data = self.history.series("temperature", 2)
        self.assertEqual(data["CPU"], [[(0, 45)], [(2, 45)]])
        self.assertEqual(data["SODIMM"], [[(1, 37)]])

    def test_bad_values_and_unknown_fan_count_are_not_zero(self):
        bad = replace(self.snapshot, resources=ResourceMetrics(cpu_mhz=math.nan, gpu_mhz=math.inf),
                      hardware=replace(self.snapshot.hardware, awcc_fans=(AwccFan(1, "CPU Fan", None, None, None, 0),)))
        self.history.append(bad, 0)
        self.assertEqual(self.history.series("frequency", 0), {"CPU": [], "GPU": []})
        self.assertEqual(self.history.samples[-1][1]["running"], {"Đang chạy": None})

    def test_provider_change_does_not_join_different_fan_channels(self):
        self.history.append(self.snapshot, 0)
        legacy = replace(self.snapshot, hardware=replace(
            self.snapshot.hardware, awcc_fans=(), fans=(Fan(1, "CPU Fan", 2000),)))
        self.history.append(legacy, 1)
        self.assertEqual(self.history.series("fans", 1), {
            "AWCC · CPU Fan 1": [[(0, 3000)]], "dell_smm · CPU Fan 1": [[(1, 2000)]],
        })

    def test_duplicate_or_out_of_order_samples_do_not_change_history(self):
        self.history.append(self.snapshot, 10)
        self.history.append(None, 10)
        self.history.append(None, 9)
        self.assertEqual(len(self.history.samples), 1)
        self.assertEqual(self.history.samples[0][1]["frequency"]["CPU"], 50)
