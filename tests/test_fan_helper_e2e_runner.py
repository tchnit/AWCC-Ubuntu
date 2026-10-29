import importlib.util
from contextlib import redirect_stderr
from datetime import date
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("fan_e2e_runner", Path(__file__).resolve().parents[1]/"research/fan_helper_e2e.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class InstalledFanE2ERunnerTests(unittest.TestCase):
    def test_record_preserves_all_four_channels_in_both_independent_numberings(self):
        state=SimpleNamespace(profile=SimpleNamespace(current="custom"),temperatures=[],
            awcc_fans=[SimpleNamespace(channel=i,rpm=i*1000,boost=100) for i in range(1,5)],
            fans=[SimpleNamespace(channel=i,rpm=v,pwm_enable=2) for i,v in enumerate((1000,3000,2000,4000),1)])
        record=runner.record(state)
        self.assertEqual([f['rpm'] for f in record['fans']],[1000,2000,3000,4000])
        self.assertEqual([f['rpm'] for f in record['smm_fans']],[1000,3000,2000,4000])
        self.assertEqual([f['channel'] for f in record['smm_fans']],[1,2,3,4])
        self.assertEqual(record['pwm_enable'],[2]*4)

    def test_kernel_monitor_accepts_empty_grep_but_rejects_warnings_and_query_failure(self):
        for code, text in ((0, ""), (1, "-- No entries --\n")):
            run = Mock(return_value=SimpleNamespace(returncode=code, stdout=text, stderr=""))
            runner.kernel_warnings_since(123.0, run)
            self.assertIn("@123.000000", run.call_args.args[0])
        for code, text, err in ((0, "watchdog: BUG: soft lockup", ""), (1, "", "permission denied"), (2, "", "")):
            run = Mock(return_value=SimpleNamespace(returncode=code, stdout=text, stderr=err))
            with self.assertRaises(RuntimeError): runner.kernel_warnings_since(123, run)

    def test_new_attempt_uses_its_actual_date_without_overwriting_old_transcripts(self):
        args = SimpleNamespace(route="validation", channel=2, end="stop", run=1, low=64, high=100)
        result = runner.transcript_path(args, date(2026, 10, 24))
        self.assertEqual(result.name, "hardware-fan-helper-2026-10-24-validation-fan2-stop-run1.jsonl")
        self.assertNotEqual(result.name, "hardware-fan-helper-2026-10-15-validation-fan2-stop-run1.jsonl")

    def test_endpoint_attempt_names_levels_and_rejects_reversed_range(self):
        args = runner.arguments([runner.CONFIRM, "--channel", "4", "--end", "stop", "--run", "1",
                                 "--low", "0", "--high", "255"])
        self.assertEqual((args.low, args.high), (0, 255))
        self.assertEqual(runner.transcript_path(args, date(2026, 10, 24)).name,
                         "hardware-fan-helper-2026-10-24-validation-fan4-stop-raw0-255-run1.jsonl")
        for low, high in ((255, 0), (-1, 100), (64, 256)):
            with self.subTest(low=low, high=high), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                runner.arguments([runner.CONFIRM, "--channel", "4", "--end", "stop", "--run", "1",
                                  "--low", str(low), "--high", str(high)])

    def test_lease_trial_is_explicit_and_gets_a_separate_transcript(self):
        args = runner.arguments([runner.CONFIRM, "--channel", "1", "--end", "lease", "--run", "1"])
        self.assertEqual(args.end, "lease")
        self.assertEqual(runner.transcript_path(args, date(2026, 10, 24)).name,
                         "hardware-fan-helper-2026-10-24-validation-fan1-lease-run1.jsonl")

    def test_hold_requires_bounded_raw_and_full_stable_samples(self):
        args = runner.arguments([runner.CONFIRM, "--channel", "1", "--end", "hold", "--run", "1", "--hold-raw", "0"])
        self.assertEqual(runner.transcript_path(args, date(2026, 10, 24)).name,
                         "hardware-fan-helper-2026-10-24-validation-fan1-hold-raw0-run1.jsonl")
        self.assertTrue(runner.assess_hold([2500] * runner.HOLD_SECONDS)["stable_tail"])
        self.assertFalse(runner.assess_hold([2500] * (runner.HOLD_SECONDS - 1))["stable_tail"])
        self.assertFalse(runner.assess_hold([2500] * (runner.HOLD_SECONDS - 4) + [2500, 2900, 3300, 3700])["stable_tail"])
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            runner.arguments([runner.CONFIRM, "--channel", "1", "--end", "hold", "--run", "1", "--hold-raw", "256"])

    def test_fault_outcome_cannot_promote_failed_hold_to_pass(self):
        self.assertFalse(runner.completed_trial_passes("hold", False, "Restored"))
        self.assertFalse(runner.completed_trial_passes("stop", False, "Restored"))
        self.assertTrue(runner.completed_trial_passes("hold", True, "Restored"))
        self.assertTrue(runner.completed_trial_passes("eof", False, "Restored"))
        self.assertTrue(runner.completed_trial_passes("heartbeat", False, "Heartbeat missed"))
        self.assertTrue(runner.completed_trial_passes("lease", False, "Lease expired"))
        self.assertFalse(runner.completed_trial_passes("lease", False, "Heartbeat missed"))

    def test_explicit_confirmation_and_nonroot_are_required_before_work(self):
        with patch.object(runner.subprocess,"Popen") as start:
            self.assertEqual(runner.main([]),64)
            with patch.object(runner.os,"geteuid",return_value=0):
                self.assertEqual(runner.main([runner.CONFIRM,"--channel","1","--end","stop","--run","1"]),64)
            start.assert_not_called()

    def test_stage_evaluator_preserves_direction_stability_and_sample_count_gates(self):
        self.assertTrue(runner.assess({"A1":[3300]*15,"B":[4100]*15,"A2":[3300]*15})["responsive"])
        for phases in ({"A1":[3300]*15,"B":[3300]*15,"A2":[3300]*15},
                       {"A1":[3300]*15,"B":[4100]*15,"A2":[3300]*2},
                       {"A1":[3300]*11+[4500,4200,3800,3300],"B":[4100]*15,"A2":[3300]*15}):
            self.assertFalse(runner.assess(phases)["responsive"])

    def test_request_requires_matching_channel_raw_and_full_levels_ack(self):
        conn = runner.Connection(Mock(),Mock())
        conn.send = Mock()
        conn.wait_for = Mock()
        conn.messages = [{"event":"applied","seq":1,"channel":3,"raw":64,"levels":{"1":100,"2":100,"3":64,"4":100}}]
        conn.request(1,3,64)
        conn.send.assert_called_once_with({"op":"set","seq":1,"channel":3,"raw":64})
        with self.assertRaises(RuntimeError):
            conn.request(1,2,64)
