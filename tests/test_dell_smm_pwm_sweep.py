import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("smm_sweep", Path(__file__).resolve().parents[1]/"research/dell_smm_pwm_sweep.py")
sweep = importlib.util.module_from_spec(spec); spec.loader.exec_module(sweep)


class SmmSweepTests(unittest.TestCase):
    def test_remaining_plan_has_648_points_and_never_reissues_known_zero_state(self):
        points = [(c,raw) for c,first,last in sweep.plan(64) for raw in range(first,last+1)]
        self.assertEqual(points, [(c,raw) for c in range(1,5) for raw in range(64,226)])
        self.assertEqual(len(points),648)
        self.assertTrue(all(last-first < 8 for _,first,last in sweep.plan(64)))
        for bad in (1,63,65,True):
            with self.assertRaises(ValueError): sweep.plan(bad)

    def test_guardian_recovery_is_reported_without_promoting_failed_trial(self):
        events = [dict(event="recovery-error"),dict(event="watchdog-fired"),
                  dict(event="watchdog-restored",ok=True)]
        self.assertTrue(sweep.recovery_confirmed(events))
        self.assertFalse(sweep.chunk_ok(events,1,1,0,7))
        self.assertFalse(sweep.recovery_confirmed(events+[dict(event="watchdog-recovery-error")]))
        self.assertFalse(sweep.recovery_confirmed([]))

    def test_plan_covers_all_904_distinct_points_without_changing_deadline(self):
        points = [(c,raw) for c,first,last in sweep.plan() for raw in range(first,last+1)]
        self.assertEqual(points, [(c,raw) for c in range(1,5) for raw in range(226)])
        self.assertTrue(all(last-first < 8 for _,first,last in sweep.plan()))

    def test_chunk_requires_exact_writes_passes_and_recovery(self):
        events = [dict(event="write-start",node="pwm4",value=225),dict(event="point-passed",pwm=225),
                  dict(event="restored",ok=True,test_error=None)]
        self.assertTrue(sweep.chunk_ok(events,0,4,225,225))
        self.assertFalse(sweep.chunk_ok(events,1,4,225,225))
        self.assertFalse(sweep.chunk_ok(events,0,1,225,225))
        for bad in (events[:-1], events+[dict(event="test-error")],events+[dict(event="watchdog-fired")],
                    events+[dict(event="point-passed",pwm=225)]):
            self.assertFalse(sweep.chunk_ok(bad,0,4,225,225))

    def test_no_root_or_confirmation_cannot_start_sweep(self):
        with patch.object(sweep.subprocess,"Popen") as launch:
            self.assertEqual(sweep.main([]),64)
            with patch.object(sweep.os,"geteuid",return_value=1000):
                self.assertEqual(sweep.main([sweep.CONFIRM]),64)
                self.assertEqual(sweep.main([sweep.CONFIRM_REMAINING]),64)
            self.assertEqual(sweep.main([sweep.CONFIRM_REMAINING,"extra"]),64)
            launch.assert_not_called()
