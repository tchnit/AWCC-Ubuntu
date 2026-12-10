"""No hardware: pipe clients and privileged transactions use inert children/fake sysfs."""
import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, PropertyMock, patch

from awcc_linux import privileged, power_profiles, profile_helper
from awcc_linux.privileged import ProfileClient
from awcc_linux.profile_control import ProfileChangeResult
from test_profile_control import write


class ProfileLifecycleTests(unittest.TestCase):
    def test_timeout_preserves_recovery_owner_and_busy_until_final_ack(self):
        client = ProfileClient()
        child = Mock(args=["fake-helper"], returncode=0)
        child.communicate.side_effect = [subprocess.TimeoutExpired("fake-helper", 75),
            (json.dumps({"ok": True, "requested": "quiet", "final": "quiet"}), "")]
        pending, results = [], []
        def thread(target, args=(), **kwargs):
            pending.append(lambda: target(*args))
            return Mock()
        with patch.object(ProfileClient, "available", new_callable=PropertyMock, return_value=True), \
             patch.object(privileged.subprocess, "Popen", return_value=child), \
             patch.object(privileged.threading, "Thread", side_effect=thread), \
             patch.object(privileged.GLib, "idle_add", side_effect=lambda fn, *args: fn(*args)):
            self.assertTrue(client.set_profile("quiet", results.append))
            pending.pop(0)()
            self.assertTrue(client.busy)
            self.assertFalse(results[0].ok)
            self.assertFalse(client.set_profile("balanced", results.append))
            child.kill.assert_not_called()
            child.terminate.assert_not_called()
            child.wait.assert_not_called()
            pending.pop(0)()
            self.assertFalse(client.busy)
            self.assertTrue(results[-1].ok)

    def test_ppd_client_only_delegates_to_the_guarded_helper(self):
        client = object.__new__(power_profiles.PowerProfilesClient)
        client._writer = Mock(busy=False)
        client.state = power_profiles.PowerProfilesState(True, "balanced", ("balanced", "performance"))
        client.set_platform_profile("performance", Mock())
        self.assertEqual(client._writer.set_profile.call_args.args[0], "performance")
        self.assertEqual(client._writer.set_profile.call_args.kwargs, {"via_ppd": True})
        self.assertEqual(profile_helper._parser().parse_args(["set-power-profile", "performance"]).profile, "performance")

    def test_helper_dispatches_only_daemon_profiles_to_the_ppd_transaction(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            profile_helper._parser().parse_args(["set-power-profile", "custom"])
        controller = Mock()
        controller.set_profile.return_value = ProfileChangeResult("performance", "balanced", ("performance",) * 4)
        with patch.object(profile_helper.os, "geteuid", return_value=0), \
             patch.object(profile_helper.signal, "signal"), patch.dict(profile_helper.os.environ), \
             patch.object(profile_helper, "ProfileController", return_value=controller), redirect_stdout(StringIO()):
            self.assertEqual(profile_helper.main(["set-power-profile", "performance"]), 0)
        controller.set_profile.assert_called_once_with("performance", via_ppd=True)

    def test_legacy_client_fault_injection_fails_before_any_spawn(self):
        with patch.object(privileged.subprocess, "Popen") as spawn:
            with self.assertRaises((TypeError, ValueError)):
                power_profiles.PowerProfilesClient(lambda: None)
            spawn.assert_not_called()

    def test_final_ack_must_match_the_requested_profile(self):
        for payload in ({"ok": True, "requested": "balanced", "final": "balanced"},
                        {"ok": True, "requested": "quiet", "final": "balanced"}):
            completed = subprocess.CompletedProcess([], 0, json.dumps(payload), "")
            self.assertFalse(ProfileClient._parse_result(completed, "quiet").ok)

    def test_gui_exit_does_not_abandon_ppd_rollback(self):
        helper_script = r'''
from pathlib import Path
import subprocess, sys, time
from awcc_linux.profile_control import ProfileController
root=Path(sys.argv[1]); physical=root/'class/platform-profile/platform-profile-7/profile'
active='balanced'
def command(args, **kwargs):
    global active
    if args[1]=='set':
        if args[-1]=='balanced': time.sleep(.3)
        active=args[-1]; physical.write_text(active)
        if active=='performance': (root/'mutated').touch()
    elif active=='performance':
        raise RuntimeError('fake failed verification')
    return subprocess.CompletedProcess(args,0,active,'')
r=ProfileController(root, sleeper=lambda _:None, daemon_runner=command, runtime_root=root).set_profile('performance', via_ppd=True)
(root/'done').write_text(str(r.restored))
'''
        gui_script = r'''
import subprocess, sys, time
from pathlib import Path
from awcc_linux import privileged
root=Path(sys.argv[2]); real_popen=subprocess.Popen
def launch(_args, **kwargs):
    return real_popen([sys.executable,'-B','-c',sys.argv[1],str(root)], **kwargs)
privileged.subprocess.Popen=launch
privileged.ProfileClient.available=property(lambda self:True)
c=privileged.ProfileClient(); c.set_profile('performance',lambda result:None,via_ppd=True)
deadline=time.monotonic()+3
while not (root/'mutated').exists() and time.monotonic()<deadline: time.sleep(.01)
raise SystemExit(0 if (root/'mutated').exists() else 1)
'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = "class/platform-profile/platform-profile-7"
            physical = write(root, f"{base}/profile", "balanced")
            write(root, f"{base}/choices", "balanced performance")
            write(root, f"{base}/name", "alienware-wmi")
            write(root, "class/dmi/id/product_name", "Alienware x17 R1")
            write(root, "class/dmi/id/bios_version", "1.27.0")
            gui = subprocess.run([sys.executable, "-B", "-c", gui_script, helper_script, str(root)],
                                 capture_output=True, text=True, timeout=5)
            self.assertEqual(gui.returncode, 0, gui.stderr)
            deadline = time.monotonic() + 3
            while not (root / "done").exists() and time.monotonic() < deadline:
                time.sleep(.02)
            self.assertEqual((root / "done").read_text(), "True")
            self.assertEqual(physical.read_text(), "balanced")
