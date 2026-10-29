import fcntl
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("enable31_probe", Path(__file__).resolve().parents[1] / "research/smm_global_enable_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class GlobalEnableTests(unittest.TestCase):
    def test_only_new_reviewed_logging_identity_and_confirmation_are_accepted(self):
        self.assertEqual(probe.CANDIDATE, "dell_smm_hwmon_x17r1_enable31_log")
        self.assertEqual(probe.VERSIONS[probe.CANDIDATE], "4C7B7DAA92160EA4B3AA887")
        self.assertEqual(probe.CANDIDATE_HASH, "b167165e76d9b26b46d6f9c33926a3dade0960cbf381a91915d279359a3d88c0")
        self.assertEqual(probe.CONFIRM, "--confirm-temporary-driver-enable31-logging-only")
        with patch.object(probe.tempfile, "mkdtemp") as create:
            self.assertEqual(probe.main(["--confirm-temporary-driver-enable31-only"]), 64)
            self.assertEqual(probe.main([probe.CONFIRM, "--module", "/tmp/untrusted.ko"]), 64)
            create.assert_not_called()

    def test_no_mutation_without_exact_root_confirmation(self):
        with patch.object(probe.tempfile, "mkdtemp") as create:
            self.assertEqual(probe.main([]), 64)
            with patch.object(probe.os, "geteuid", return_value=1000):
                self.assertEqual(probe.main([probe.CONFIRM]), 64)
            create.assert_not_called()

    def test_deadline_and_fence_fail_closed_including_equal_deadline(self):
        for fenced, now in ((True, 1), (False, 10), (False, 11)):
            with self.assertRaisesRegex(RuntimeError, "Expired/fenced"):
                probe.require_forward(lambda: fenced, 10, lambda: now)
        probe.require_forward(lambda: False, 10, lambda: 9)

    def test_exact_sequence_one_enable_no_speed_or_disable(self):
        calls = []
        def action(name):
            return lambda: calls.append(name)
        probe.trial(*[action(n) for n in ("remove-stock", "load", "sample", "enable31", "guard")])
        self.assertEqual(calls, ["guard", "remove-stock", "guard", "load", "guard", "sample",
                                 "guard", "enable31", "guard", "sample"])

    def test_each_failed_forward_step_stops_all_later_steps(self):
        for fail in range(4):
            calls = []
            def action(index):
                def run():
                    calls.append(index)
                    if index == fail:
                        raise OSError("original failure")
                return run
            with self.assertRaises(OSError):
                probe.trial(*[action(i) for i in range(4)], lambda: None)
            self.assertEqual(calls, list(range(fail + 1)))
        sample = Mock(side_effect=[None, OSError("post-write read failed")])
        with self.assertRaises(OSError):
            probe.trial(Mock(), Mock(), sample, Mock(), Mock())

    def test_restore_after_partial_swaps_and_repeated_restore(self):
        for initial in ({probe.STOCK: probe.VERSIONS[probe.STOCK]}, {},
                        {probe.CANDIDATE: probe.VERSIONS[probe.CANDIDATE]}):
            modules = dict(initial)
            calls = []
            def unload():
                calls.append("unload-candidate")
                modules.pop(probe.CANDIDATE)
            def load():
                calls.append("load-stock")
                modules[probe.STOCK] = probe.VERSIONS[probe.STOCK]
            probe.restore_modules(modules.get, unload, load)
            count = len(calls)
            probe.restore_modules(modules.get, unload, load)
            self.assertEqual(len(calls), count)
            self.assertEqual(modules, {probe.STOCK: probe.VERSIONS[probe.STOCK]})

    def test_recovery_refuses_foreign_modules_and_reports_failed_load(self):
        unload, load = Mock(), Mock()
        with self.assertRaisesRegex(RuntimeError, "Foreign"):
            probe.restore_modules({probe.CANDIDATE: "unexpected"}.get, unload, load)
        unload.assert_not_called(); load.assert_not_called()
        with self.assertRaisesRegex(RuntimeError, "not confirmed"):
            probe.restore_modules(lambda _: None, unload, load)

    def test_global_write_only_state_is_not_claimed_as_readable_auto(self):
        assess = Mock()
        state = dict(daemon="performance", smm={str(i): dict(enable=None, rpm=3000) for i in range(1, 5)})
        probe.assess_snapshot(state, assess, global_mode=True)
        self.assertIsNone(state["smm"]["1"]["enable"])
        with self.assertRaises(RuntimeError):
            probe.assess_snapshot(state, assess)
        state["daemon"] = "balanced"
        with self.assertRaises(RuntimeError):
            probe.assess_snapshot(state, assess, global_mode=True)

    def test_enable_is_exactly_two_and_rechecks_after_open(self):
        p = object.__new__(probe.Probe)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            node = root / "pwm1_enable"
            node.touch()
            p.candidate_sample = lambda: root
            p.event = Mock(); p.forward = Mock()
            p.enable_once()
            self.assertEqual(node.read_bytes(), b"2\n")
            p.forward = Mock(side_effect=[None, None, RuntimeError("expired")])
            node.write_bytes(b"")
            with self.assertRaisesRegex(RuntimeError, "expired"):
                p.enable_once()
            self.assertEqual(node.read_bytes(), b"")

    def test_separate_transaction_descriptions_serialize(self):
        p = object.__new__(probe.Probe)
        with tempfile.TemporaryDirectory() as temp:
            p.directory = Path(temp)
            with p.transaction():
                other = os.open(p.directory / "transaction.lock", os.O_RDWR)
                try:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                finally:
                    os.close(other)
            with p.transaction():
                pass

    def test_slow_child_keeps_both_locks_without_timeout_or_kill(self):
        p = object.__new__(probe.Probe)
        p.event = Mock(); p.forward = Mock()
        with tempfile.TemporaryDirectory() as temp:
            p.directory = Path(temp)
            p.held = os.open(p.directory / "singleton", os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(p.held, fcntl.LOCK_EX)
            try:
                with p.transaction() as txfd:
                    real = subprocess.Popen
                    def launch(argv, **kwargs):
                        self.assertEqual(set(kwargs["pass_fds"]), {p.held, txfd})
                        self.assertNotIn("timeout", kwargs)
                        return real(argv, **kwargs)
                    started = time.monotonic()
                    with patch.object(probe.subprocess, "Popen", side_effect=launch):
                        p.command(["/usr/bin/python3", "-c", "import time;time.sleep(.08)"], txfd)
                    self.assertGreaterEqual(time.monotonic() - started, .08)
            finally:
                os.close(p.held)

    def test_inherited_locks_outlive_owner_fds_until_child_exits(self):
        p = object.__new__(probe.Probe)
        with tempfile.TemporaryDirectory() as temp:
            p.directory = Path(temp)
            held = os.open(p.directory / "singleton", os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(held, fcntl.LOCK_EX)
            with p.transaction() as txfd:
                child = subprocess.Popen(["/usr/bin/python3", "-c", "import time;time.sleep(.3)"], pass_fds=(held, txfd))
            os.close(held)  # Simulate owner losing its descriptors.
            try:
                for path in (p.directory / "singleton", p.directory / "transaction.lock"):
                    fd = os.open(path, os.O_RDWR)
                    try:
                        with self.assertRaises(BlockingIOError):
                            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    finally:
                        os.close(fd)
            finally:
                child.wait()  # No kill, including on assertion failure.
            with p.transaction():
                pass

    def test_guardian_fences_and_restores_on_deadline_or_owner_loss(self):
        for now, parent in ((50, 100), (1, 200)):
            p = object.__new__(probe.Probe)
            with tempfile.TemporaryDirectory() as temp:
                p.directory = Path(temp)
                p.finished = p.directory / "finished"
                p.fence = p.directory / "fence"
                p.deadline = 45
                p.event = Mock()
                p.restore = Mock(side_effect=lambda: self.assertTrue(p.fence.exists()))
                with patch.object(probe.os, "setsid"), patch.object(probe.signal, "signal"), \
                        patch.object(probe.time, "monotonic", return_value=now), \
                        patch.object(probe.os, "getppid", return_value=parent), \
                        patch.object(probe.os, "_exit", side_effect=SystemExit):
                    with self.assertRaises(SystemExit):
                        p.guardian(100)
                p.restore.assert_called_once()

    def test_audit_loss_blocks_new_mutation_but_does_not_raise_during_recovery_log(self):
        p = object.__new__(probe.Probe)
        p.audit, p.audit_failed, p.deadline = -1, False, time.monotonic() + 10
        p.fence = Mock()
        p.fence.exists.return_value = False
        with patch.object(probe.os, "write", side_effect=OSError("disk full")):
            p.event("recovery-start")  # Must not prevent restoration.
        with self.assertRaisesRegex(RuntimeError, "Audit unavailable"):
            p.forward()


if __name__ == "__main__":
    unittest.main()
