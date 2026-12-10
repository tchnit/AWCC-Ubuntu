import copy
import importlib.util
from pathlib import Path
import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch
from subprocess import CompletedProcess

spec = importlib.util.spec_from_file_location("smm_recheck", Path(__file__).resolve().parents[1] / "research/dell_smm_pwm_recheck.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class SmmRecheckPolicyTests(unittest.TestCase):
    def test_kernel44_tokens_and_guards_are_separate_and_fail_closed(self):
        for channel in range(1, 5):
            token = f"--confirm-kernel44-fan{channel}-pwm192-once"
            self.assertEqual(runner.kernel44_channel([token]), channel)
            self.assertIsNone(runner.kernel43_channel([token]))
            self.assertIsNone(runner.kernel44_channel([token, "extra"]))
            with patch.object(runner.sys, "argv", ["trial", token]), \
                    patch.object(runner.os, "geteuid", return_value=1000), \
                    self.assertRaisesRegex(SystemExit, "Requires root"):
                runner.main()
        for args in ([], ["--confirm-kernel44-fan0-pwm192-once"],
                     ["--confirm-kernel44-fan5-pwm192-once"], [runner.KERNEL43_CONFIRM]):
            self.assertIsNone(runner.kernel44_channel(args))
        s = self.baseline()
        s["kernel"] = "7.0.0-44-generic"
        runner.assess(s, kernel="7.0.0-44-generic", auto=True)
        with self.assertRaises(RuntimeError):
            runner.assess(s, kernel="7.0.0-43-generic")
        s["temperatures"]["CPU"] = 79.9
        runner.assess(s, kernel="7.0.0-44-generic")
        s["temperatures"]["CPU"] = 80
        with self.assertRaises(RuntimeError):
            runner.assess(s, kernel="7.0.0-44-generic")
        s["temperatures"].update(CPU=75, GPU=70)
        with self.assertRaises(RuntimeError):
            runner.assess(s, kernel="7.0.0-44-generic")
        s["temperatures"].update(CPU=70, GPU=42)
        with self.assertRaises(RuntimeError):
            runner.assess(s, baseline={"CPU": 60, "GPU": 42}, kernel="7.0.0-44-generic")

    def test_kernel43_channel_requires_one_exact_confirmation(self):
        self.assertEqual(runner.kernel43_channel([runner.KERNEL43_CONFIRM]), 1)
        for channel in range(1, 5):
            token = f"--confirm-kernel43-fan{channel}-pwm192-once"
            self.assertEqual(runner.kernel43_channel([token]), channel)
            self.assertIsNone(runner.kernel43_channel([token, "extra"]))
        for args in ([], ["--confirm-kernel43-fan0-pwm192-once"],
                     ["--confirm-kernel43-fan5-pwm192-once"], ["--channel", "2"]):
            self.assertIsNone(runner.kernel43_channel(args))

    def test_kernel43_cpu_limit_does_not_change_other_sensor_or_legacy_limits(self):
        s = self.baseline()
        s["kernel"] = "7.0.0-43-generic"
        s["temperatures"]["CPU"] = 79.9
        runner.assess(s, kernel="7.0.0-43-generic")
        s["temperatures"]["CPU"] = 80
        with self.assertRaises(RuntimeError):
            runner.assess(s, kernel="7.0.0-43-generic")
        s["temperatures"].update(CPU=75, GPU=70)
        with self.assertRaises(RuntimeError):
            runner.assess(s, kernel="7.0.0-43-generic")
        s["kernel"] = "7.0.0-38-generic"
        s["temperatures"].update(CPU=70, GPU=42)
        with self.assertRaises(RuntimeError):
            runner.assess(s)

    def test_kernel43_trial_is_exactly_one_single_phase_and_not_a_legacy_token(self):
        self.assertEqual(runner.single_stages(True), (("single", 10),))
        self.assertEqual(runner.single_stages(False), (("single", 10), ("repeat", 15)))
        with self.assertRaises(SystemExit):
            runner.trial_targets([runner.KERNEL43_CONFIRM, "extra"])
        s = self.baseline()
        s["kernel"] = "7.0.0-43-generic"
        with self.assertRaises(RuntimeError):
            runner.assess(s)
        runner.assess(s, kernel="7.0.0-43-generic", auto=True)
        s["kernel"] = "7.0.0-38-generic"
        with self.assertRaises(RuntimeError):
            runner.assess(s, kernel="7.0.0-43-generic")
        with self.assertRaises(RuntimeError):
            runner.assess(s, kernel="anything")
        with patch.object(runner.sys, "argv", ["trial", runner.KERNEL43_CONFIRM]), \
                patch.object(runner.os, "geteuid", return_value=1000), \
                self.assertRaisesRegex(SystemExit, "Requires root"):
            runner.main()

    def test_manual_confirmation_allows_only_channel_not_pwm_arguments(self):
        self.assertEqual(runner.manual_arguments([runner.MANUAL_CONFIRM,"--channel","4"]).channel,4)
        with self.assertRaises(ValueError): runner.manual_arguments([])
        for args in (["--channel","5"],["--channel","1","--first","0"]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                runner.manual_arguments([runner.MANUAL_CONFIRM,*args])

    def manual_run(self, enable=1, bad_other=False, fail_guard=False):
        now, writes, events, stages = [0.], [], [], []
        def sleep(delay): now[0] += delay
        def fast():
            now[0] += .03
            return dict(enable={str(i):(1 if bad_other and i==1 else enable if i==4 else 2) for i in range(1,5)},pwm={str(i):None for i in range(1,5)})
        def sample(stage, **kw):
            stages.append(stage)
            if fail_guard and stage=="manual-guard": raise RuntimeError("thermal guard")
        runner.manual_trial(4,sample,lambda **kw:writes.append(kw),fast,
                            lambda event,**kw:events.append(dict(event=event,**kw)),sleep,lambda:now[0])
        return writes,events,stages

    def test_manual_probe_observes_subsecond_timing_without_any_pwm_write(self):
        writes,events,stages=self.manual_run()
        self.assertEqual(writes,[dict(manual_request=True)])
        observations=[e for e in events if e["event"]=="manual-observation"]
        self.assertEqual([e["requested_offset"] for e in observations],list(runner.MANUAL_OFFSETS))
        self.assertAlmostEqual(observations[0]["elapsed"],.03)
        self.assertAlmostEqual(observations[-1]["elapsed"],4.03)
        self.assertEqual(stages,["manual-prewrite"]+["manual-guard"]*3)
        self.assertTrue(events[-1]["retained"])

    def test_auto_observation_is_not_mistaken_for_manual_takeover(self):
        _,events,_=self.manual_run(enable=2)
        self.assertFalse(events[-1]["retained"])

    def test_manual_probe_stops_on_other_channel_or_thermal_guard(self):
        with self.assertRaises(RuntimeError): self.manual_run(bad_other=True)
        with self.assertRaises(RuntimeError): self.manual_run(fail_guard=True)

    def test_disconnected_observer_and_full_audit_cannot_block_recovery_logging(self):
        with patch.object(runner.os,"write",side_effect=OSError("disk full")), \
             patch("builtins.print",side_effect=BrokenPipeError()):
            runner.emit(123,"recovery-start\n")

    def test_range_confirmation_bounds_and_channel_are_explicit(self):
        args = runner.range_arguments([runner.RANGE_CONFIRM, "--channel", "4", "--first", "218", "--last", "225"])
        self.assertEqual((args.channel, args.first, args.last), (4, 218, 225))
        for first,last in ((-1, 0), (0, 8), (225, 226), (10, 9)):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                runner.range_arguments([runner.RANGE_CONFIRM,"--channel","1","--first",str(first),"--last",str(last)])
        with self.assertRaises(ValueError): runner.range_arguments([])

    def test_range_writes_every_integer_once_and_checks_before_after(self):
        writes, stages, passes, delays = [], [], [], []
        runner.range_trial(0, 7, lambda stage, **kw: stages.append((stage,kw)), writes.append,
                           lambda event, **kw: passes.append(kw["pwm"]), delays.append)
        self.assertEqual(writes, list(range(8)))
        self.assertEqual(passes, writes)
        self.assertEqual(delays, [1]*8)
        self.assertEqual(len(stages), 16)
        self.assertEqual(stages[0], ("PWM0-prewrite", {"auto": True}))
        self.assertEqual(stages[2], ("PWM1-prewrite", {"auto": False}))

    def test_range_guard_failure_never_sends_next_value_or_marks_point_passed(self):
        writes, passed = [], []
        def sample(stage, **kw):
            if stage == "PWM0": raise RuntimeError("Stopped fan")
        with self.assertRaises(RuntimeError):
            runner.range_trial(0, 7, sample, writes.append, lambda *a, **kw: passed.append(kw), lambda _: None)
        self.assertEqual(writes, [0]); self.assertEqual(passed, [])
        for first,last in ((0,8),(-1,0),(225,226),(True,2)):
            with self.assertRaises(ValueError): runner.range_trial(first,last,sample,writes.append,lambda *a,**kw:None)

    def test_non_target_auto_guard_tracks_selected_channel_not_hardcoded_one(self):
        for target in range(1,5):
            s = self.baseline(); s["smm"][str(target)]["enable"] = 1
            runner.assess(s, channel=target)
            for other in range(1,5):
                if other == target: continue
                s["smm"][str(other)]["enable"] = 1
                with self.assertRaises(RuntimeError): runner.assess(s, channel=target)
                s["smm"][str(other)]["enable"] = 2

    def test_same_value_confirmation_is_explicit_and_legacy_cannot_accept_it_implicitly(self):
        self.assertEqual(runner.trial_targets(["--confirm-one-channel-aba-100-150-100"]), (100,150,100))
        self.assertEqual(runner.trial_targets(["--confirm-one-channel-aba-128-192-128"]), (128,192,128))
        self.assertIsNone(runner.trial_targets(["--confirm-one-channel-pwm192"]))
        for args in ([], ["--confirm-one-channel-aba-0-255-0"], ["--confirm-one-channel-pwm192", "extra"]):
            with self.assertRaises(SystemExit): runner.trial_targets(args)

    def test_same_value_trial_has_exactly_one_command_and_fifteen_samples_per_phase(self):
        now, writes, phases = [0.0], [], []
        def sleep(delay): now[0] += delay
        runner.aba_trial(lambda stage, **kw: phases.append(stage), writes.append, sleep,
                         lambda: now[0], targets=(100,150,100))
        self.assertEqual(writes, [100,150,100]); self.assertEqual(now[0],45)
        for phase in ("A1","B","A2"): self.assertEqual(phases.count(phase),15)
        self.assertFalse(runner.allowed_setpoint(192, True, (100,150,100)))
        self.assertFalse(runner.allowed_setpoint(100, False))
        for bad in (True,100.0,"100",0,255):
            self.assertFalse(runner.allowed_setpoint(bad,True,(100,150,100)))
        with self.assertRaises(RuntimeError):
            runner.aba_trial(lambda *a,**kw: None, writes.append, targets=(0,255,0))

    def test_aba_has_three_writes_fifteen_samples_each_and_no_midphase_restoration(self):
        now, observations, writes = [0.0], [], []
        def sleep(delay): now[0] += delay
        def sample(stage, **kwargs): observations.append((stage, now[0], kwargs))
        runner.aba_trial(sample, lambda raw: writes.append((raw, now[0])), sleep, lambda: now[0])
        self.assertEqual(writes, [(128, 0), (192, 15), (128, 30)])
        self.assertEqual(now[0], 45)
        for phase in ("A1", "B", "A2"):
            self.assertEqual(sum(x[0] == phase for x in observations), 15)
        self.assertEqual(observations[0], ("A1-prewrite", 0, {"auto": True}))

    def test_aba_aborts_before_next_write_on_bad_sample(self):
        writes = []
        def sample(stage, **kwargs):
            if stage == "A1": raise RuntimeError("thermal guard")
        with self.assertRaises(RuntimeError):
            runner.aba_trial(sample, writes.append, lambda seconds: None, lambda: 0)
        self.assertEqual(writes, [128])

    def test_aba_and_legacy_setpoints_cannot_expand_to_other_values(self):
        for aba in (False, True):
            for raw in (None, 128, 192, 0, 255, True, 128.0, "192"):
                expected = raw is None or (type(raw) is int and (raw == 192 or (aba and raw == 128)))
                self.assertEqual(runner.allowed_setpoint(raw, aba), expected)

    def baseline(self):
        return dict(model="Alienware x17 R1", bios="1.27.0", kernel="7.0.0-38-generic",
                    profile="performance", ac="1", controller=False,
                    temperatures={"CPU": 48., "GPU": 42.}, sources={"CPU": "AWCC WMI", "GPU": "NVIDIA NVML"},
                    smm={str(i): dict(rpm=3000, enable=2) for i in range(1, 5)},
                    awcc={str(i): dict(rpm=3000, boost=0) for i in range(1, 5)})

    def test_baseline_and_channel1_transient_manual_do_not_require_takeover(self):
        s = self.baseline()
        runner.assess(s, auto=True)
        s["smm"]["1"]["enable"] = 1
        runner.assess(s)
        with self.assertRaises(RuntimeError): runner.assess(s, auto=True)

    def test_fail_closed_for_changed_hardware_and_sensors(self):
        for field, value in (("profile", "custom"), ("ac", "0"), ("controller", True), ("model", "other")):
            s = self.baseline(); s[field] = value
            with self.assertRaises(RuntimeError): runner.assess(s)
        for value in (70, 0, None, float("nan"), float("inf")):
            s = self.baseline(); s["temperatures"]["CPU"] = value
            with self.assertRaises(RuntimeError): runner.assess(s)
        for field in ("smm", "awcc", "temperatures", "sources"):
            s = self.baseline(); s[field].clear()
            with self.assertRaises(RuntimeError): runner.assess(s)

    def test_abort_on_rise_other_channel_manual_stopped_fan_or_awcc_write(self):
        original = self.baseline()
        for change in (
                lambda s: s["temperatures"].update(CPU=58),
                lambda s: s["smm"]["2"].update(enable=1),
                lambda s: s["smm"]["1"].update(rpm=0),
                lambda s: s["awcc"]["1"].update(boost=100)):
            s = copy.deepcopy(original); change(s)
            with self.assertRaises(RuntimeError): runner.assess(s, original["temperatures"])

    def test_repeat_is_five_writes_only_inside_fifteen_seconds(self):
        for count in range(5):
            self.assertTrue(runner.due_writes(count * 3, count))
            if count: self.assertFalse(runner.due_writes(count * 3 - .01, count))
        self.assertFalse(runner.due_writes(15, 4))
        self.assertFalse(runner.due_writes(12, 5))

    def test_repeat_baseline_requires_all_four_fans_not_only_channel_one(self):
        reference = self.baseline()
        s = copy.deepcopy(reference)
        self.assertTrue(runner.rpm_baseline_matches(s, reference))
        s["smm"]["2"]["rpm"] = 5000
        self.assertFalse(runner.rpm_baseline_matches(s, reference))
        s["smm"]["2"]["rpm"] = 3300
        self.assertTrue(runner.rpm_baseline_matches(s, reference))

    def test_empty_grep_exit_one_is_not_a_warning_but_errors_still_abort(self):
        for code in (0, 1):
            for out in ("", "-- No entries --\n"):
                runner.check_warnings(CompletedProcess([], code, out, ""))
        for code, out, err in ((0, "watchdog: BUG: soft lockup", ""),
                               (1, "", "Failed to parse timestamp"), (2, "", "")):
            with self.assertRaises(RuntimeError):
                runner.check_warnings(CompletedProcess([], code, out, err))
