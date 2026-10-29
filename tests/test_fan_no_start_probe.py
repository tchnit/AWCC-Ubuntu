import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('no_start',Path(__file__).resolve().parents[1]/'research/fan_no_start_probe.py')
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)


class NoStartProbeTests(unittest.TestCase):
    def test_validation_probe_uses_existing_candidate_route_without_start(self):
        cases = probe.cases("validation-session")
        self.assertEqual([case[1] for case in cases], ["session"] + ["validation-session"] * 3)
        self.assertEqual([case[2:] for case in cases], [case[2:] for case in probe.CASES])
        events = self.events(); events[0]['mode'] = 'validation-session'
        self.assertTrue(probe.acceptable('cancel-before-start', 0, events, [], 'validation-session'))
        self.assertFalse(probe.acceptable('cancel-before-start', 0, self.events(), [], 'validation-session'))
        self.assertFalse(probe.acceptable('cancel-before-start', 77, events, [], 'validation-session'))
        with self.assertRaises(ValueError): probe.cases('session')

    def events(self):
        return [dict(protocol=1,event='starting',mode='experimental-limited'),
                dict(protocol=1,event='stopped',mutated=False,restored=False)]

    def test_all_cases_have_no_start_command_and_premature_set_is_not_a_handshake(self):
        import json
        for _,_,request,_ in probe.CASES:
            if request:
                try: value=json.loads(request)
                except ValueError: continue
                self.assertNotEqual(value.get('op'),'start')

    def test_only_exact_unmutated_closed_handshake_outcomes_pass(self):
        for name,_,_,code in probe.CASES[1:]:
            self.assertTrue(probe.acceptable(name,code,self.events(),[]))
            self.assertFalse(probe.acceptable(name,code,self.events(),[dict(event='write-start')]))
            events=self.events();events[-1]['mutated']=True
            self.assertFalse(probe.acceptable(name,code,events,[]))
            events=self.events();events[-1]['restored']=True
            self.assertFalse(probe.acceptable(name,code,events,[]))
            self.assertFalse(probe.acceptable(name,code,self.events()+[dict(event='ready')],[]))

    def test_production_must_reject_before_constructing_any_session(self):
        events=[dict(protocol=1,event='error',message='gate closed')]
        self.assertTrue(probe.acceptable('production-denied',77,events,[]))
        self.assertFalse(probe.acceptable('production-denied',0,events,[]))
        self.assertFalse(probe.acceptable('production-denied',77,self.events(),[]))
