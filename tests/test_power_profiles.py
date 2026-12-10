from __future__ import annotations

import unittest
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch
from awcc_linux import power_profiles as module
from awcc_linux.profile_control import ProfileController
from awcc_linux.profile_recovery import acquire_singleton
from test_profile_control import write

from awcc_linux.power_profiles import (
    DAEMON_TO_PLATFORM,
    PLATFORM_TO_DAEMON,
    PowerProfilesState,
)


class PowerProfilesStateTests(unittest.TestCase):
    def test_profile_mapping(self) -> None:
        self.assertEqual(PLATFORM_TO_DAEMON["low-power"], "power-saver")
        self.assertEqual(DAEMON_TO_PLATFORM["power-saver"], "low-power")

    def test_performance_degradation_warns_but_does_not_block_request(self) -> None:
        state = PowerProfilesState(
            True,
            "balanced",
            ("power-saver", "balanced", "performance"),
            "high-operating-temperature",
        )
        self.assertIsNone(state.block_reason("performance"))
        self.assertIn("high-operating-temperature", state.warning("performance") or "")
        self.assertIsNone(state.block_reason("balanced"))

    def test_non_daemon_profile_is_not_claimed(self) -> None:
        state = PowerProfilesState(True, "balanced", ("balanced",), "")
        self.assertFalse(state.supports_platform_profile("balanced-performance"))
        self.assertIn("không quản lý", state.block_reason("balanced-performance") or "")


class PowerProfileTransactionTests(unittest.TestCase):
    def run_request(self, fail_get=None, fail_restore=False, timeout_set=False, initial="balanced", initial_platform=None, fail_quiet_restore=False, restore_timeout_after_effect=False,target="performance",ppd_same_value_noop=False, set_seconds=0, timeout_before_effect=False, drift_after_timeout=False):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        base = "class/platform-profile/platform-profile-7"
        write(root, f"{base}/name", "alienware-wmi")
        write(root, f"{base}/choices", "low-power quiet balanced balanced-performance performance custom")
        physical = write(root, f"{base}/profile", initial_platform or initial)
        write(root, "class/dmi/id/product_name", "Alienware x17 R1")
        write(root, "class/dmi/id/bios_version", "1.27.0")
        write(root, "class/power_supply/ACAD/online", "1")
        write(root, "class/hwmon/hwmon9/name", "dell_smm")
        for i in range(1, 5):
            write(root, f"class/hwmon/hwmon9/fan{i}_input", "2000")
            write(root, f"class/hwmon/hwmon9/pwm{i}_enable", "2")
        for i, label in enumerate(("CPU", "GPU"), 1):
            write(root, f"class/hwmon/hwmon9/temp{i}_label", label)
            write(root, f"class/hwmon/hwmon9/temp{i}_input", "45000")
        active, reads = initial, 0
        calls = []
        lock = root / "transaction.lock"
        def command(args, **kwargs):
            nonlocal active, reads
            with self.assertRaises(BlockingIOError):
                acquire_singleton(lock)
            calls.append(tuple(args))
            if args[1] == "set":
                if set_seconds > kwargs["timeout"] or (
                    timeout_before_effect and args[-1] == module.PLATFORM_TO_DAEMON[target]
                ):
                    raise subprocess.TimeoutExpired(args, kwargs["timeout"])
                if fail_restore and args[-1] == initial:
                    return subprocess.CompletedProcess(args, 1, "", "restore rejected")
                if ppd_same_value_noop and args[-1] == active:
                    return subprocess.CompletedProcess(args,0,"","")
                active = args[-1]
                physical.write_text(module.DAEMON_TO_PLATFORM[active])
                if restore_timeout_after_effect and args[-1] == initial:
                    raise subprocess.TimeoutExpired(args, kwargs["timeout"])
                if timeout_set and args[-1] == "performance":
                    raise subprocess.TimeoutExpired(args, kwargs["timeout"])
                return subprocess.CompletedProcess(args, 0, "", "")
            reads += 1
            if drift_after_timeout and reads == 3:
                physical.write_text("balanced")
            if reads == fail_get:
                return subprocess.CompletedProcess(args, 1, "", "read failed")
            return subprocess.CompletedProcess(args, 0, active, "")
        controller = ProfileController(root, sleeper=lambda _: None, daemon_runner=command, lock_path=lock)
        original = controller._set_profile_locked
        def apply(profile, delays):
            if fail_quiet_restore and profile == "quiet":
                from awcc_linux.profile_control import ProfileChangeResult
                return ProfileChangeResult(profile, physical.read_text(), (), False, physical.read_text(), "rejected")
            return original(profile, delays)
        with patch.object(controller, "_set_profile_locked", side_effect=apply):
            result = controller.set_profile(target, via_ppd=True)
        return result, calls

    def test_complete_window_succeeds_without_restore(self):
        result, calls = self.run_request()
        self.assertTrue(result.persistent)
        self.assertEqual(sum(call[1] == "get" for call in calls), 5)
        self.assertEqual(result.final, "performance")
        self.assertNotIn(("powerprofilesctl", "set", "balanced"), calls)

    def test_read_failure_after_first_sample_restores_live_baseline(self):
        result, calls = self.run_request(fail_get=3)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final, "balanced")
        self.assertTrue(result.restored)
        self.assertIn(("powerprofilesctl", "set", "balanced"), calls)

    def test_timed_out_write_with_four_matching_samples_does_not_restore(self):
        result, calls = self.run_request(timeout_set=True)
        self.assertTrue(result.persistent)
        self.assertEqual(result.observed, ("performance",) * 4)
        self.assertNotIn(("powerprofilesctl", "set", "balanced"), calls)

    def test_28_second_performance_transitions_fit_command_budget(self):
        for initial, target in (("balanced", "performance"), ("performance", "low-power")):
            with self.subTest(initial=initial, target=target):
                result, calls = self.run_request(initial=initial, target=target, set_seconds=28)
                self.assertTrue(result.persistent)
                self.assertEqual(result.final, target)
                self.assertEqual(sum(call[1] == "set" for call in calls), 1)

    def test_transition_exceeding_budget_verifies_before_restore(self):
        result, calls = self.run_request(set_seconds=61)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final, "balanced")
        self.assertTrue(result.restored)
        self.assertIn("60 giây", result.error)
        recovery = calls.index(("powerprofilesctl", "set", "balanced"))
        self.assertEqual(calls[2:recovery], [("powerprofilesctl", "get")] * 4)

    def test_timed_out_transition_without_effect_restores_baseline(self):
        result, calls = self.run_request(timeout_before_effect=True)
        self.assertFalse(result.persistent)
        self.assertTrue(result.restored)
        self.assertEqual(result.final, "balanced")

    def test_timed_out_transition_requires_all_four_physical_readbacks(self):
        result, calls = self.run_request(timeout_set=True, drift_after_timeout=True)
        self.assertFalse(result.persistent)
        self.assertTrue(result.restored)
        self.assertEqual(result.final, "balanced")
        self.assertEqual(result.observed, ("performance", "balanced", "balanced", "balanced"))

    def test_slow_recovery_has_the_same_extended_budget(self):
        result, calls = self.run_request(initial="performance", target="balanced", fail_get=3, set_seconds=28)
        self.assertFalse(result.persistent)
        self.assertTrue(result.restored)
        self.assertEqual(result.final, "performance")

    def test_failed_restore_is_not_reported_as_restored(self):
        result, calls = self.run_request(fail_get=3, fail_restore=True)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final, "performance")
        self.assertFalse(result.restored)

    def test_restore_timeout_still_verifies_actual_completed_restore(self):
        result, calls = self.run_request(fail_get=3, restore_timeout_after_effect=True)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final, "balanced")
        self.assertTrue(result.restored)

    def test_initial_read_error_does_not_write(self):
        result, calls = self.run_request(fail_get=1)
        self.assertFalse(result.persistent)
        self.assertFalse(any(call[1] == "set" for call in calls))

    def test_unrecoverable_baseline_does_not_write(self):
        result, calls = self.run_request(initial_platform="unknown-firmware-profile")
        self.assertFalse(result.persistent)
        self.assertFalse(any(call[1] == "set" for call in calls))

    def test_quiet_baseline_is_restored_after_ppd_failure(self):
        result, calls = self.run_request(initial_platform="quiet", fail_get=3)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final, "quiet")
        self.assertTrue(result.restored)

    def test_cancelled_quiet_restore_reports_actual_profile(self):
        result, calls = self.run_request(initial_platform="quiet", fail_get=3, fail_quiet_restore=True)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final, "balanced")
        self.assertFalse(result.restored)

    def test_quiet_alias_restores_now_verified_cpu_policy_before_thermal_helper(self):
        result, calls = self.run_request(initial="power-saver", initial_platform="quiet", fail_get=3)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final, "quiet")
        self.assertTrue(result.restored)
        self.assertIn(("powerprofilesctl", "set", "power-saver"), calls)

    def test_balanced_plus_baseline_recovers_through_helper(self):
        result,calls=self.run_request(initial_platform="balanced-performance",fail_get=3)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final,"balanced-performance")
        self.assertTrue(result.restored)

    def test_custom_baseline_recovers_through_helper(self):
        result,calls=self.run_request(initial="power-saver",initial_platform="custom",fail_get=3)
        self.assertFalse(result.persistent)
        self.assertEqual(result.final,"custom")
        self.assertIn(("powerprofilesctl","set","power-saver"),calls)

    def test_same_value_ppd_balanced_plus_to_balanced_uses_verified_helper_bridge(self):
        result,calls=self.run_request(initial_platform="balanced-performance",target="balanced",ppd_same_value_noop=True)
        self.assertTrue(result.persistent)
        self.assertEqual(result.final,"balanced")

    def test_same_value_low_power_from_custom_uses_balanced_ppd_bridge(self):
        result,calls=self.run_request(initial="power-saver",initial_platform="custom",target="low-power",ppd_same_value_noop=True)
        self.assertTrue(result.persistent)
        self.assertEqual(result.final,"low-power")
        self.assertIn(("powerprofilesctl","set","balanced"),calls)

    def test_diverged_ppd_or_platform_still_restores_quiet_baseline(self) -> None:
        for ppd_changed, platform_changed in ((False, "performance"), (True, "quiet"), (True, "low-power")):
            with self.subTest(ppd_changed=ppd_changed, platform_changed=platform_changed), \
                    tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                write(root, "class/dmi/id/product_name", "Alienware x17 R1")
                write(root, "class/dmi/id/bios_version", "1.27.0")
                base = "class/platform-profile/platform-profile-0"
                write(root, f"{base}/name", "alienware-wmi")
                write(root, f"{base}/choices", "low-power quiet balanced balanced-performance performance custom")
                physical = write(root, f"{base}/profile", "quiet")
                active = "balanced"

                def command(args, **_kwargs):
                    nonlocal active
                    if args[1] == "set":
                        if args[-1] == "performance":
                            physical.write_text(platform_changed)
                            if ppd_changed:
                                active = "performance"
                        else:
                            active = args[-1]
                        return subprocess.CompletedProcess(args, 0, "", "")
                    return subprocess.CompletedProcess(args, 0, active, "")

                controller = ProfileController(root, sleeper=lambda _: None, daemon_runner=command)
                result = controller.set_profile("performance", via_ppd=True)
                self.assertFalse(result.persistent)
                self.assertTrue(result.restored)
                self.assertEqual(result.final, "quiet")
                self.assertEqual(physical.read_text().strip(), "quiet")
                self.assertEqual(active, "balanced")


if __name__ == "__main__":
    unittest.main()
