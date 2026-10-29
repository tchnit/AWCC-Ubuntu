import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("manual_probe",Path(__file__).resolve().parents[1]/"research/smm_manual_modes_probe.py")
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)


class ManualProbeTests(unittest.TestCase):
    def events(self,manual):
        return [dict(event="write-start",node="pwm3_enable",value=1),dict(event="write-finished",node="pwm3_enable",value=1),
                *[dict(event="manual-observation",channel=3,elapsed=t,state=dict(enable={"1":2,"2":2,"3":1 if manual else 2,"4":2})) for t in (.03,.13,.28,.53,1.03,2.03,4.03)],
                dict(event="manual-assessment",channel=3,retained=manual),dict(event="write-start",node="pwm3_enable",value=2),
                dict(event="write-finished",node="pwm3_enable",value=2),dict(event="restored",ok=True,test_error=None)]

    def test_safe_recovery_does_not_imply_manual_takeover(self):
        case=probe.summarize(self.events(False),0,3)
        self.assertTrue(case["guard_and_restore_passed"])
        self.assertFalse(case["manual_all_samples"])
        self.assertTrue(probe.summarize(self.events(True),0,3)["manual_all_samples"])

    def test_missing_recovery_wrong_channel_or_extra_pwm_cannot_pass(self):
        e=self.events(False)
        for events,code,channel in ((e[:-1],0,3),(e,1,3),(e,0,2),(e+[dict(event="write-start",node="pwm3",value=0)],0,3),
                                    (e+[dict(event="watchdog-fired")],0,3)):
            self.assertFalse(probe.summarize(events,code,channel)["guard_and_restore_passed"])

    def test_explicit_root_confirmation_is_required(self):
        with patch.object(probe.subprocess,"Popen") as launch:
            self.assertEqual(probe.main([]),64)
            with patch.object(probe.os,"geteuid",return_value=1000):
                self.assertEqual(probe.main([probe.CONFIRM]),64)
            launch.assert_not_called()
