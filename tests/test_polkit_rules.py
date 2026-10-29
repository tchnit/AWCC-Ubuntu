"""Evaluate optional local authorization rules without contacting PolicyKit."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node.js unavailable for optional PolicyKit rule scope check")
class LocalProfilePolicyTests(unittest.TestCase):
    def test_permanent_control_center_rule_is_exact_and_session_scoped(self):
        rule = Path(__file__).resolve().parents[1] / "data/48-awcc-merlin-control-center.rules"
        script = """
const fs = require('fs'), vm = require('vm'), assert = require('assert');
let rule;
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), {
  polkit: { addRule: fn => { rule = fn; }, Result: { YES: 'yes' } }
});
const subject = {user:'merlin', local:true, active:true};
const helpers = {
  'io.github.awcclinux.ControlCenter.set-profile':'/usr/libexec/awcc-profile-helper',
  'io.github.awcclinux.ControlCenter.fan-session':'/usr/libexec/awcc-fan-helper',
  'io.github.awcclinux.ControlCenter.max-speed-once':'/usr/libexec/awcc-max-speed-helper'
};
for (const [id, program] of Object.entries(helpers)) {
  const action = {id, lookup: key => key === 'program' ? program : undefined};
  assert.strictEqual(rule(action, subject), 'yes');
  for (const change of [{user:'root'}, {user:'other'}, {local:false},
                        {local:'true'}, {active:false}, {active:'true'}]) {
    assert.strictEqual(rule(action, {...subject, ...change}), undefined);
  }
  for (const wrong of [undefined, '/bin/sh', '/usr/bin/python3',
                       '/tmp/awcc-fan-helper', program+'-extra',
                       ...Object.values(helpers).filter(p => p !== program)]) {
    assert.strictEqual(rule({id, lookup: () => wrong}, subject), undefined);
  }
}
for (const id of ['org.freedesktop.policykit.exec', 'another.action',
                  'io.github.awcclinux.ControlCenter.future', '__proto__', 'toString']) {
  assert.strictEqual(rule({id, lookup: () => '/bin/sh'}, subject), undefined);
}
"""
        result = subprocess.run(["node", "-e", script, str(rule)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_temporary_fan_rule_checks_action_helper_subject_and_expiry(self):
        rule = Path(__file__).resolve().parents[1] / "data/49-awcc-merlin-fan-temporary.rules"
        script = """
const fs = require('fs'), vm = require('vm'), assert = require('assert');
let rule, now = 1793075400000;
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), {
  Date: { now: () => now },
  polkit: { addRule: fn => { rule = fn; }, Result: { YES: 'yes' } }
});
const action = {
  id: 'io.github.awcclinux.ControlCenter.fan-session',
  lookup: key => key === 'program' ? '/usr/libexec/awcc-fan-helper' : undefined
};
const subject = { user: 'merlin', local: true, active: true };
assert.strictEqual(rule(action, subject), 'yes');
for (const change of [{user:'root'}, {user:'another-user'}, {local:false},
                      {local:'true'}, {active:false}, {active:'true'}]) {
  assert.strictEqual(rule(action, {...subject, ...change}), undefined);
}
for (const id of ['io.github.awcclinux.ControlCenter.set-profile',
                  'org.freedesktop.policykit.exec', 'another.action']) {
  assert.strictEqual(rule({...action, id}, subject), undefined);
}
for (const program of [undefined, '/bin/sh', '/tmp/awcc-fan-helper']) {
  assert.strictEqual(rule({...action, lookup: () => program}, subject), undefined);
}
now = 1793161799999;
assert.strictEqual(rule(action, subject), 'yes');
for (now of [1793161800000, 1793161800001]) {
  assert.strictEqual(rule(action, subject), undefined);
}
"""
        result = subprocess.run(["node", "-e", script, str(rule)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_only_active_local_merlin_gets_profile_authorization(self):
        rule = Path(__file__).resolve().parents[1] / "data/49-awcc-merlin-profiles.rules"
        script = """
const fs = require('fs'), vm = require('vm'), assert = require('assert');
let rule;
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), {
  polkit: { addRule: fn => { rule = fn; }, Result: { YES: 'yes' } }
});
const action = { id: 'io.github.awcclinux.ControlCenter.set-profile' };
const subject = { user: 'merlin', local: true, active: true };
assert.strictEqual(rule(action, subject), 'yes');
for (const change of [{user:'another-user'}, {local:false}, {active:false}, {active:'true'}]) {
  assert.strictEqual(rule(action, {...subject, ...change}), undefined);
}
for (const id of ['io.github.awcclinux.ControlCenter.fan-session', 'org.freedesktop.policykit.exec']) {
  assert.strictEqual(rule({id}, subject), undefined);
}
"""
        result = subprocess.run(["node", "-e", script, str(rule)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
