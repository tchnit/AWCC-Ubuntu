from pathlib import Path
import tempfile
import unittest

from awcc_linux.power_automation import PowerSourceMonitor, read_ac_online


class PowerAutomationTests(unittest.TestCase):
    def test_read_ac_online_reads_mains_and_ac_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(read_ac_online(root))
            ac = root / "class/power_supply/AC0"
            ac.mkdir(parents=True)
            (ac / "type").write_text("Mains\n")
            (ac / "online").write_text("1\n")
            self.assertTrue(read_ac_online(root))
            (ac / "online").write_text("0\n")
            self.assertFalse(read_ac_online(root))
            (ac / "type").unlink()
            (ac / "online").write_text("1\n")
            self.assertTrue(read_ac_online(root))

    def test_ac_reconnected_within_cooldown_is_applied_once_when_settled(self):
        clock = [0]
        monitor = PowerSourceMonitor(clock=lambda: clock[0])
        def observe(ac):
            return monitor.observe(ac, enabled=True, ac_profile="performance",
                                   battery_profile="quiet", battery_led_stealth=True)
        self.assertIsNone(observe(True))
        self.assertEqual(observe(False).target_profile, "quiet")
        clock[0] = 1
        self.assertIsNone(observe(True))
        clock[0] = 5
        self.assertEqual(observe(True).target_profile, "performance")
        self.assertIsNone(observe(True))

    def test_monitor_ignores_baseline_and_fires_only_on_real_transitions_with_cooldown(self):
        now = [100.0]
        monitor = PowerSourceMonitor(cooldown_seconds=5.0, clock=lambda: now[0])

        # Initial baseline never fires a hardware write.
        self.assertIsNone(
            monitor.observe(
                True, enabled=True, ac_profile="balanced",
                battery_profile="low-power", battery_led_stealth=True,
            )
        )
        # Unplugged -> battery profile + stealth LED.
        transition = monitor.observe(
            False, enabled=True, ac_profile="balanced",
            battery_profile="low-power", battery_led_stealth=True,
        )
        self.assertIsNotNone(transition)
        self.assertFalse(transition.on_ac)
        self.assertEqual(transition.target_profile, "low-power")
        self.assertTrue(transition.led_stealth)

        # Within cooldown -> suppressed.
        now[0] = 102.0
        self.assertIsNone(
            monitor.observe(
                True, enabled=True, ac_profile="performance",
                battery_profile="low-power", battery_led_stealth=True,
            )
        )

        # After cooldown, unplug then plug -> triggers AC transition.
        now[0] = 110.0
        self.assertIsNone(
            monitor.observe(
                False, enabled=True, ac_profile="performance",
                battery_profile="quiet", battery_led_stealth=False,
            )
        )
        now[0] = 120.0
        plug = monitor.observe(
            True, enabled=True, ac_profile="performance",
            battery_profile="quiet", battery_led_stealth=True,
        )
        self.assertIsNotNone(plug)
        self.assertTrue(plug.on_ac)
        self.assertEqual(plug.target_profile, "performance")
        self.assertFalse(plug.led_stealth)

        # Disabled -> never triggers.
        now[0] = 200.0
        self.assertIsNone(
            monitor.observe(
                False, enabled=False, ac_profile="balanced",
                battery_profile="low-power", battery_led_stealth=True,
            )
        )


if __name__ == "__main__":
    unittest.main()
