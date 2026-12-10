from datetime import datetime, timezone
import unittest

from awcc_linux.anomaly_monitor import AnomalyMonitor
from awcc_linux.models import (
    AwccFan,
    CapabilityReport,
    ControlState,
    ProfileState,
    SystemSnapshot,
    Temperature,
)


def _snapshot(cpu_temp=55.0, gpu_temp=50.0, rpms=(2400, 2400, 2400, 2400)) -> SystemSnapshot:
    return SystemSnapshot(
        captured_at=datetime.now(timezone.utc),
        model="Alienware x17 R1",
        bios_version="1.27.0",
        kernel="7.0.0-44-generic",
        profile=ProfileState("balanced", ("balanced", "performance"), "alienware-wmi"),
        fans=(),
        awcc_fans=tuple(AwccFan(i + 1, f"Fan {i + 1}", rpm, 0, 5000, 0, None) for i, rpm in enumerate(rpms)),
        temperatures=(
            Temperature(1, "CPU", cpu_temp, "AWCC WMI"),
            Temperature(2, "GPU", gpu_temp, "NVIDIA NVML"),
        ),
        capabilities=CapabilityReport(True, True, False, ControlState.BIOS_AUTO),
    )


class AnomalyMonitorTests(unittest.TestCase):
    def test_missing_or_stale_sample_breaks_sustained_heat_and_stall(self):
        from dataclasses import replace
        hot = _snapshot(cpu_temp=95, rpms=(0,))
        gaps = [(hot, True), (replace(hot, temperatures=(), awcc_fans=()), False),
                (_snapshot(cpu_temp=float("nan"), rpms=(None,)), False)]
        for gap, stale in gaps:
            with self.subTest(gap=gap, stale=stale):
                now = [0]
                monitor = AnomalyMonitor(clock=lambda: now[0])
                self.assertEqual(monitor.check(hot), [])
                now[0] = 5
                self.assertEqual(monitor.check(gap, stale=stale), [])
                now[0] = 11
                self.assertEqual(monitor.check(hot), [])
                now[0] = 21
                self.assertEqual({a.code for a in monitor.check(hot)}, {"overheat:cpu", "fan-stall:1"})

    def test_brief_temperature_spike_does_not_alert_but_sustained_overheat_does(self):
        now = [0.0]
        monitor = AnomalyMonitor(
            temp_threshold_c=90.0,
            temp_sustain_seconds=10.0,
            cooldown_seconds=60.0,
            clock=lambda: now[0],
        )
        self.assertEqual(monitor.check(_snapshot(cpu_temp=92.0)), [])
        now[0] = 5.0
        self.assertEqual(monitor.check(_snapshot(cpu_temp=93.0)), [])
        # Cool down before 10s resets timer.
        now[0] = 6.0
        self.assertEqual(monitor.check(_snapshot(cpu_temp=80.0)), [])
        # Sustained 10s >= 90C fires alert.
        now[0] = 10.0
        self.assertEqual(monitor.check(_snapshot(cpu_temp=94.0)), [])
        now[0] = 20.0
        alerts = monitor.check(_snapshot(cpu_temp=95.0))
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].code, "overheat:cpu")
        self.assertEqual(alerts[0].severity, "critical")
        # Cooldown suppresses immediate repeat.
        now[0] = 25.0
        self.assertEqual(monitor.check(_snapshot(cpu_temp=96.0)), [])

    def test_fan_stall_alerts_only_when_hot_and_not_stale(self):
        now = [0.0]
        monitor = AnomalyMonitor(
            fan_stall_temp_c=65.0,
            fan_stall_sustain_seconds=6.0,
            clock=lambda: now[0],
        )
        # Cool system with 0 RPM is normal.
        self.assertEqual(monitor.check(_snapshot(cpu_temp=45.0, rpms=(0, 2000, 2000, 2000))), [])
        now[0] = 10.0
        self.assertEqual(monitor.check(_snapshot(cpu_temp=45.0, rpms=(0, 2000, 2000, 2000))), [])
        # Stale snapshot is ignored.
        now[0] = 20.0
        self.assertEqual(monitor.check(_snapshot(cpu_temp=75.0, rpms=(0, 2000, 2000, 2000)), stale=True), [])
        # Hot + 0 RPM sustained 6s alerts.
        now[0] = 30.0
        self.assertEqual(monitor.check(_snapshot(cpu_temp=75.0, rpms=(0, 2000, 2000, 2000))), [])
        now[0] = 36.0
        alerts = monitor.check(_snapshot(cpu_temp=75.0, rpms=(0, 2000, 2000, 2000)), lang="en")
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].code, "fan-stall:1")
        self.assertIn("0 RPM", alerts[0].body)


if __name__ == "__main__":
    unittest.main()
