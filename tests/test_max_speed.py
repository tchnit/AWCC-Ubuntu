import errno
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

from awcc_linux import max_speed
from awcc_linux.profile_recovery import acquire_singleton


class MaxSpeedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.hwmon = self.root / "class/hwmon/hwmon3"
        def write(name, text):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.write = write
        write("class/dmi/id/product_name", "Alienware x17 R1\n")
        write("class/dmi/id/bios_version", "1.27.0\n")
        (self.root / "module/dell_smm_hwmon").mkdir(parents=True, exist_ok=True)
        write("class/hwmon/hwmon3/name", "dell_smm\n")
        for channel in range(1, 5):
            write(f"class/hwmon/hwmon3/pwm{channel}", "old\n")
            write(f"class/hwmon/hwmon3/pwm{channel}_enable", "2\n")
        driver = self.hwmon / "device/driver"
        driver.mkdir(parents=True)
        (driver / "module").symlink_to(self.root / "module/dell_smm_hwmon", target_is_directory=True)
        self.lock = self.root / "shared.lock"
        self.addCleanup(patch.stopall)
        patch.object(max_speed, "acquire_singleton", side_effect=lambda: acquire_singleton(self.lock)).start()
        patch.object(max_speed.os, "uname", return_value=SimpleNamespace(release="7.0.0-38-generic")).start()

    def test_four_high_writes_once_no_post_read_toggle_or_profile_change(self):
        read, write = Path.read_text, os.write
        written = []
        def checked_read(path, *args, **kwargs):
            self.assertFalse(written, "No hardware read is allowed after first write")
            return read(path, *args, **kwargs)
        def record(fd, data):
            written.append((Path(os.readlink(f"/proc/self/fd/{fd}")).name, data))
            return write(fd, data)
        with patch.object(Path, "read_text", checked_read), patch.object(max_speed.os, "write", side_effect=record):
            self.assertEqual(max_speed.request_once(self.root), [1, 2, 3, 4])
        self.assertEqual(written, [(f"pwm{i}", b"255\n") for i in range(1, 5)])
        self.assertTrue(all((self.hwmon / f"pwm{i}_enable").read_text() == "2\n" for i in range(1, 5)))

    def test_any_kernel_and_srcversion_succeeds_with_loaded_dell_smm_module(self):
        for kernel in ("7.0.0-38-generic", "7.0.0-44-generic", "6.14.0-generic", "7.0.0-45-generic"):
            for srcversion in ("597467C636F648DDB75F4DC", "UNKNOWN_SRCVERSION", ""):
                for channel in range(1, 5):
                    self.write(f"class/hwmon/hwmon3/pwm{channel}", "old\n")
                self.write("module/dell_smm_hwmon/srcversion", f"{srcversion}\n")
                with patch.object(max_speed.os, "uname", return_value=SimpleNamespace(release=kernel)), \
                        patch.object(max_speed.os, "write", side_effect=os.write):
                    self.assertEqual(max_speed.request_once(self.root), [1, 2, 3, 4])
                self.assertTrue(all((self.hwmon / f"pwm{i}").read_text() == "255\n" for i in range(1, 5)))
                fd = acquire_singleton(self.lock)
                os.close(fd)

    def test_identity_topology_and_auto_fail_before_any_write(self):
        for relative, bad in (("class/dmi/id/product_name", "other"),
                              ("class/dmi/id/bios_version", "other"),
                              ("class/hwmon/hwmon3/pwm4_enable", "1")):
            path = self.root / relative
            original = path.read_text()
            path.write_text(bad)
            with patch.object(max_speed.os, "write") as write:
                with self.assertRaises(max_speed.MaxSpeedError):
                    max_speed.request_once(self.root)
                write.assert_not_called()
            path.write_text(original)
        self.write("class/hwmon/hwmon9/name", "dell_smm")
        with patch.object(max_speed.os, "write") as write:
            with self.assertRaises(max_speed.MaxSpeedError):
                max_speed.request_once(self.root)
            write.assert_not_called()

    def test_open_last_channel_failure_prevents_all_writes(self):
        path = self.hwmon / "pwm4"
        path.unlink()
        path.symlink_to(self.hwmon / "pwm3")
        with patch.object(max_speed.os, "write") as write:
            with self.assertRaises(max_speed.MaxSpeedError):
                max_speed.request_once(self.root)
            write.assert_not_called()

    def test_partial_error_stops_and_never_retries_or_rolls_back(self):
        real_write = os.write
        calls = []
        def fail(fd, data):
            calls.append(fd)
            if len(calls) == 3:
                raise OSError(errno.EIO, "synthetic failure")
            return real_write(fd, data)
        with patch.object(max_speed.os, "write", side_effect=fail):
            with self.assertRaises(max_speed.MaxSpeedError) as raised:
                max_speed.request_once(self.root)
        self.assertEqual(raised.exception.written, (1, 2))
        self.assertEqual(len(calls), 3)
        self.assertEqual((self.hwmon / "pwm4").read_text(), "old\n")
        fd = acquire_singleton(self.lock)
        os.close(fd)  # Failed transaction released its lock.

    def test_shared_lock_blocks_and_is_held_through_each_write(self):
        fd = acquire_singleton(self.lock)
        try:
            with patch.object(max_speed.os, "write") as write:
                with self.assertRaises(BlockingIOError):
                    max_speed.request_once(self.root)
                write.assert_not_called()
        finally:
            os.close(fd)
        real_write = os.write
        def locked_write(fd, data):
            with self.assertRaises(BlockingIOError):
                acquire_singleton(self.lock)
            return real_write(fd, data)
        with patch.object(max_speed.os, "write", side_effect=locked_write):
            max_speed.request_once(self.root)

    def test_expiry_stops_remaining_writes_without_killing_owner(self):
        with patch.object(max_speed.time, "monotonic", side_effect=[0, 0, 1, 10]):
            with self.assertRaises(max_speed.MaxSpeedError) as raised:
                max_speed.request_once(self.root)
        self.assertEqual(raised.exception.written, (1, 2))
        self.assertEqual((self.hwmon / "pwm3").read_text(), "old\n")

    def test_hold_deadline_crossed_during_first_channel(self):
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)
        with patch.object(max_speed.time, "monotonic", side_effect=[0, 0, 0, 2]):
            with self.assertRaises(max_speed.MaxSpeedError) as err:
                max_speed.run_hold(self.root, max_seconds=1, stop_fd=read_fd)
        self.assertEqual(err.exception.written, (1,))
        self.assertEqual((self.hwmon / "pwm2").read_text(), "old\n")

    def test_hold_deadline_reaches_second_batch_between_channels(self):
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)
        now = [0.0]
        writes = []

        def write_channel(fd, data):
            writes.append(Path(os.readlink(f"/proc/self/fd/{fd}")).name)
            if len(writes) == 5:
                now[0] = 5.0
            return len(data)

        def wait(_read, _write, _errors, timeout):
            now[0] += timeout
            return [], [], []

        with patch.object(max_speed.time, "monotonic", side_effect=lambda: now[0]), \
                patch.object(max_speed.select, "select", side_effect=wait), \
                patch.object(max_speed.os, "write", side_effect=write_channel):
            with self.assertRaises(max_speed.MaxSpeedError) as err:
                max_speed.run_hold(self.root, interval=3, max_seconds=5, stop_fd=read_fd,
                                   emit=lambda *_args, **_kwargs: None)
        self.assertEqual(writes, ["pwm1", "pwm2", "pwm3", "pwm4", "pwm1"])
        self.assertEqual(err.exception.written, (1,))

    def test_cli_requires_root_exact_command_and_reports_partial_ack(self):
        with patch.object(max_speed, "request_once") as write:
            self.assertEqual(max_speed.main([]), 64)
            self.assertEqual(max_speed.main(["max-once", "0"]), 64)
            with patch.object(max_speed.os, "geteuid", return_value=1000):
                self.assertEqual(max_speed.main(["max-once"]), 64)
            write.assert_not_called()
            write.side_effect = max_speed.MaxSpeedError("failed channel3", [1, 2])
            with patch.object(max_speed.os, "geteuid", return_value=0), redirect_stdout(StringIO()) as out:
                self.assertEqual(max_speed.main(["max-once"]), 1)
            ack = json.loads(out.getvalue())
            self.assertFalse(ack["ok"])
            self.assertEqual(ack["written"], [1, 2])

    def test_run_hold_loops_until_stop_command_and_aborts_if_auto_lost(self):
        r_fd, w_fd = os.pipe()
        self.addCleanup(lambda: os.close(r_fd))
        events = []
        write_count = 0
        real_write = os.write

        def record_write(fd, data):
            nonlocal write_count
            res = real_write(fd, data)
            if fd not in (r_fd, w_fd):
                write_count += 1
                if write_count == 8:
                    os.write(w_fd, b"STOP\n")
                    os.close(w_fd)
            return res

        with patch.object(max_speed.os, "write", side_effect=record_write):
            cycles = max_speed.run_hold(self.root, interval=0.01, max_seconds=5.0, stop_fd=r_fd,
                                        emit=lambda line, **_kw: events.append(json.loads(line)))
        self.assertGreaterEqual(cycles, 2)
        self.assertEqual(events[0]["event"], "ready")
        self.assertEqual(events[0]["operation"], max_speed.HOLD_OPERATION)
        fd = acquire_singleton(self.lock)
        os.close(fd)

        r2, w2 = os.pipe()
        self.addCleanup(lambda: os.close(r2))
        self.addCleanup(lambda: os.close(w2))
        calls = 0

        def flip_auto(fd, data):
            nonlocal calls
            res = real_write(fd, data)
            calls += 1
            if calls == 4:
                (self.hwmon / "pwm4_enable").write_text("1\n")
            return res

        with patch.object(max_speed.os, "write", side_effect=flip_auto):
            with self.assertRaises(max_speed.MaxSpeedError):
                max_speed.run_hold(self.root, interval=0.01, max_seconds=5.0, stop_fd=r2, emit=lambda *_a, **_k: None)

    def test_run_hold_starts_with_300s_limit_and_upgrades_to_permanent_until_stop(self):
        self.assertEqual(max_speed.HOLD_MAX_SECONDS, 300.0)
        r_fd, w_fd = os.pipe()
        self.addCleanup(lambda: os.close(r_fd))
        events = []
        write_count = 0
        real_write = os.write

        def record_write(fd, data):
            nonlocal write_count
            res = real_write(fd, data)
            if fd not in (r_fd, w_fd):
                write_count += 1
                if write_count == 4:
                    os.write(w_fd, b"PERMANENT\n")
                elif write_count == 16:
                    os.write(w_fd, b"STOP\n")
                    os.close(w_fd)
            return res

        with patch.object(max_speed.os, "write", side_effect=record_write):
            cycles = max_speed.run_hold(
                self.root, interval=0.01, max_seconds=0.025, stop_fd=r_fd,
                emit=lambda line, **_kw: events.append(json.loads(line)),
            )
        self.assertGreaterEqual(cycles, 4)
        self.assertEqual(events[0]["event"], "ready")
        self.assertEqual(events[0]["max_seconds"], 0.025)
        self.assertEqual(events[1]["event"], "permanent")
        self.assertIsNone(events[1]["max_seconds"])

    def test_run_hold_accepts_permanent_command_mid_write_cycle(self):
        r_fd, w_fd = os.pipe()
        self.addCleanup(lambda: os.close(r_fd))
        events = []
        write_count = 0
        real_write = os.write

        def record_write(fd, data):
            nonlocal write_count
            res = real_write(fd, data)
            if fd not in (r_fd, w_fd):
                write_count += 1
                if write_count == 2:
                    os.write(w_fd, b"PERMANENT\n")
                elif write_count == 12:
                    os.write(w_fd, b"STOP\n")
                    os.close(w_fd)
            return res

        with patch.object(max_speed.os, "write", side_effect=record_write):
            cycles = max_speed.run_hold(
                self.root, interval=0.01, max_seconds=0.025, stop_fd=r_fd,
                emit=lambda line, **_kw: events.append(json.loads(line)),
            )
        self.assertGreaterEqual(cycles, 3)
        self.assertTrue(any(e.get("event") == "permanent" and e.get("max_seconds") is None for e in events))

    def test_cli_accepts_root_max_hold_and_rejects_nonroot_or_extra_args(self):
        with patch.object(max_speed, "run_hold", return_value=3) as hold, \
                patch.object(max_speed.os, "geteuid", return_value=0), \
                redirect_stdout(StringIO()) as out:
            self.assertEqual(max_speed.main(["max-hold"]), 0)
        hold.assert_called_once()
        ack = json.loads(out.getvalue())
        self.assertTrue(ack["ok"])
        self.assertEqual(ack["operation"], max_speed.HOLD_OPERATION)
        self.assertEqual(ack["cycles"], 3)

        for uid, args in ((1000, ["max-hold"]), (0, ["max-hold", "extra"])):
            with patch.object(max_speed, "run_hold") as hold, \
                    patch.object(max_speed.os, "geteuid", return_value=uid), \
                    redirect_stdout(StringIO()) as out:
                self.assertEqual(max_speed.main(args), 64)
            hold.assert_not_called()
            self.assertEqual(out.getvalue(), "")

    def test_cli_accepts_root_max_once(self):
        with patch.object(max_speed, "request_once", return_value=[1, 2, 3, 4]) as once, \
                patch.object(max_speed.os, "geteuid", return_value=0), \
                redirect_stdout(StringIO()) as out:
            self.assertEqual(max_speed.main(["max-once"]), 0)
        once.assert_called_once_with()
        ack = json.loads(out.getvalue())
        self.assertTrue(ack["ok"])
        self.assertEqual(ack["operation"], max_speed.OPERATION)
        self.assertEqual(ack["value"], 255)
        self.assertEqual(ack["written"], [1, 2, 3, 4])


class MaxSpeedPackagingTests(unittest.TestCase):
    def test_installer_has_no_hardware_invocation_or_existing_gate_mutation(self):
        import subprocess
        project = Path(__file__).resolve().parents[1]
        script = (project / "tools/install-max-speed-helper.sh").read_text()
        subprocess.run(["bash", "-n"], input=script, text=True, check=True, timeout=5)
        for forbidden in ("/sys/", "modprobe ", "insmod ", "max-once", "fan-control-verified.json", "fan-experimental-enabled.json"):
            self.assertNotIn(forbidden, script)
        installs = [line for line in script.splitlines() if line.startswith("install ")]
        self.assertEqual(len(installs), 3)
        self.assertIn('lstat()', script)
        self.assertIn('meta.st_uid != 0', script)

    def test_wrapper_and_policy_pin_only_the_separate_helper(self):
        from awcc_linux.max_speed_client import WRAPPER
        from xml.etree import ElementTree
        project = Path(__file__).resolve().parents[1]
        self.assertEqual((project / "data/awcc-max-speed-helper").read_text(), WRAPPER)
        policy = ElementTree.parse(project / "data/io.github.awcclinux.MaxSpeed.policy")
        self.assertEqual(policy.findtext("action/annotate"), "/usr/libexec/awcc-max-speed-helper")
        self.assertEqual(policy.findtext("action/defaults/allow_active"), "auth_admin_keep")
