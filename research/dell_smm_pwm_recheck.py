#!/usr/bin/python3
"""Explicit bounded single-channel SMM trials; no module/profile/manual takeover."""
from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

READ = '''
import json, sys
from pathlib import Path
sys.path.insert(0, "/usr/lib/alienware-control-center")
from awcc_linux.backend import HardwareBackend
s = HardwareBackend().snapshot()
roots = [p.parent for p in Path("/sys/class/hwmon").glob("hwmon*/name") if p.read_text().strip() == "dell_smm"]
if len(roots) != 1:
    raise RuntimeError("Ambiguous SMM provider")
pwm = {}
for i in range(1, 5):
    try:
        pwm[str(i)] = int((roots[0] / f"pwm{i}").read_text())
    except OSError as exc:
        if exc.errno != 61:
            raise
        pwm[str(i)] = None  # ENODATA is expected when firmware reports auto.
print(json.dumps(dict(model=s.model, bios=s.bios_version, kernel=s.kernel,
    profile=s.profile.current, controller=s.capabilities.external_awccd_controller,
    ac=Path("/sys/class/power_supply/ACAD/online").read_text().strip(),
    temperatures={t.label: t.celsius for t in s.temperatures},
    sources={t.label: t.source for t in s.temperatures},
    smm={f.channel: dict(rpm=f.rpm, enable=f.pwm_enable) for f in s.fans},
    awcc={f.channel: dict(rpm=f.rpm, boost=f.boost) for f in s.awcc_fans}, pwm=pwm)))
'''


def assess(s, baseline=None, *, auto=False, channel=1, kernel="7.0.0-38-generic"):
    if kernel not in ("7.0.0-38-generic", "7.0.0-43-generic", "7.0.0-44-generic"):
        raise RuntimeError("Unsupported trial kernel")
    if (s["model"], s["bios"], s["kernel"], s["profile"], s["ac"]) != (
            "Alienware x17 R1", "1.27.0", kernel, "performance", "1"):
        raise RuntimeError("Machine/profile/AC changed")
    if s["controller"] or s["sources"].get("CPU") != "AWCC WMI" or s["sources"].get("GPU") != "NVIDIA NVML":
        raise RuntimeError("Competing controller or invalid temperature providers")
    if set(s["smm"]) != {"1", "2", "3", "4"} or set(s["awcc"]) != {"1", "2", "3", "4"}:
        raise RuntimeError("Changed fan topology")
    if not {"CPU", "GPU"} <= set(s["temperatures"]) or (baseline is not None and set(s["temperatures"]) != set(baseline)):
        raise RuntimeError("Missing/changed sensors")
    if any(s["smm"][str(i)]["enable"] != 2 for i in range(1, 5) if i != channel):
        raise RuntimeError("Other channels left BIOS-auto")
    for label, value in s["temperatures"].items():
        limit = 80 if kernel in ("7.0.0-43-generic", "7.0.0-44-generic") and label == "CPU" else 70
        if type(value) not in (int, float) or not math.isfinite(value) or not 10 <= value < limit:
            raise RuntimeError("Invalid/hot temperature")
        if baseline is not None and (label not in baseline or value - baseline[label] >= 10):
            raise RuntimeError("Temperature rose >=10C or sensor set changed")
    for group in (s["smm"], s["awcc"]):
        if any(type(f["rpm"]) is not int or not 0 < f["rpm"] <= 20000 for f in group.values()):
            raise RuntimeError("Invalid/stopped fan")
    if any(f["boost"] != 0 for f in s["awcc"].values()):
        raise RuntimeError("AWCC boost changed")
    if auto and any(f["enable"] != 2 for f in s["smm"].values()):
        raise RuntimeError("BIOS-auto not confirmed")


def due_writes(elapsed, count):
    return count < 5 and elapsed < 15 and elapsed >= count * 3


KERNEL43_CONFIRM = "--confirm-kernel43-fan1-pwm192-once"


def kernel43_channel(args):
    for channel in range(1, 5):
        if args == [f"--confirm-kernel43-fan{channel}-pwm192-once"]:
            return channel
    return None


def kernel44_channel(args):
    for channel in range(1, 5):
        if args == [f"--confirm-kernel44-fan{channel}-pwm192-once"]:
            return channel
    return None


def single_stages(kernel43):
    return (("single", 10),) if kernel43 else (("single", 10), ("repeat", 15))


def check_warnings(result):
    text = result.stdout.strip()
    if result.returncode not in (0, 1) or result.stderr.strip():
        raise RuntimeError("Kernel journal query failed: " + result.stderr[:1000])
    if text and text != "-- No entries --":
        raise RuntimeError("New kernel warning: " + text[:1500])


def emit(log, line):
    # A disconnected observer must never prevent the owner/guardian restoring auto.
    try:
        os.write(log, line.encode())
    except OSError:
        pass
    try:
        print(line, end="", flush=True)
    except OSError:
        pass


def rpm_baseline_matches(s, reference):
    return all(abs(s["smm"][str(i)]["rpm"] - reference["smm"][str(i)]["rpm"])
               <= max(300, .1 * reference["smm"][str(i)]["rpm"]) for i in range(1, 5))


def trial_targets(args):
    plans = {"--confirm-one-channel-pwm192": None,
             "--confirm-one-channel-aba-128-192-128": (128, 192, 128),
             "--confirm-one-channel-aba-100-150-100": (100, 150, 100)}
    if len(args) != 1 or args[0] not in plans:
        raise SystemExit("Requires an explicit bounded SMM trial confirmation")
    return plans[args[0]]


def allowed_setpoint(raw, aba, targets=(128, 192, 128)):
    return raw is None or (type(raw) is int and raw in (targets if aba else (192,)))


def aba_trial(sample, write, sleep=time.sleep, clock=time.monotonic, *, targets=(128, 192, 128)):
    if targets not in ((128, 192, 128), (100, 150, 100)):
        raise RuntimeError("Unapproved A/B/A target sequence")
    for stage, raw in zip(("A1", "B", "A2"), targets):
        sample(stage + "-prewrite", auto=stage == "A1")
        write(raw)
        started = clock()
        for index in range(1, 16):
            sleep(max(0, started + index - clock()))
            sample(stage)


RANGE_CONFIRM = "--confirm-pwm-range-0-225"
MANUAL_CONFIRM = "--confirm-per-fan-manual-state"
MANUAL_OFFSETS = (0, .1, .25, .5, 1, 2, 4)
FAST_READ = '''
import errno, json, sys
from pathlib import Path
root = Path(sys.argv[1])
enable, pwm = {}, {}
for i in range(1, 5):
    enable[str(i)] = int((root / f"pwm{i}_enable").read_text())
    try:
        pwm[str(i)] = int((root / f"pwm{i}").read_text())
    except OSError as exc:
        if exc.errno != errno.ENODATA:
            raise
        pwm[str(i)] = None
print(json.dumps(dict(enable=enable, pwm=pwm)))
'''


def manual_arguments(args):
    if not args or args[0] != MANUAL_CONFIRM:
        raise ValueError("Explicit per-fan manual confirmation required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", type=int, choices=range(1, 5), required=True)
    return parser.parse_args(args[1:])


def manual_trial(channel, sample, write, fast_read, event, sleep=time.sleep, clock=time.monotonic):
    if type(channel) is not int or channel not in range(1, 5):
        raise ValueError("Invalid manual channel")
    sample("manual-prewrite", auto=True)
    write(manual_request=True)
    started = clock()
    retained = True
    for offset in MANUAL_OFFSETS:
        sleep(max(0, started + offset - clock()))
        state = fast_read()
        if set(state["enable"]) != {"1", "2", "3", "4"} or any(type(v) is not int or v not in (1, 2) for v in state["enable"].values()):
            raise RuntimeError("Invalid fast mode telemetry")
        if any(state["enable"][str(i)] != 2 for i in range(1, 5) if i != channel):
            raise RuntimeError("Non-target fan left auto")
        retained = retained and state["enable"][str(channel)] == 1
        event("manual-observation", channel=channel, requested_offset=offset,
              elapsed=clock()-started, state=state)
        if offset in (.5, 2, 4):
            sample("manual-guard")
    event("manual-assessment", channel=channel, retained=retained,
          meaning="sampled4s mode observation, not stable RPM certification")


def range_arguments(args):
    if not args or args[0] != RANGE_CONFIRM:
        raise ValueError("Explicit range confirmation required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", type=int, choices=range(1, 5), required=True)
    parser.add_argument("--first", type=int, required=True)
    parser.add_argument("--last", type=int, required=True)
    parsed = parser.parse_args(args[1:])
    if not 0 <= parsed.first <= parsed.last <= 225 or parsed.last - parsed.first >= 8:
        parser.error("Require 0 <= first <= last <= 225, at most eight points per lease")
    return parsed


def range_trial(first, last, sample, write, event, sleep=time.sleep):
    if type(first) is not int or type(last) is not int or not 0 <= first <= last <= 225 or last - first >= 8:
        raise ValueError("Invalid bounded range")
    for raw in range(first, last + 1):
        sample(f"PWM{raw}-prewrite", auto=raw == first)
        write(raw)
        sleep(1)
        sample(f"PWM{raw}")
        event("point-passed", pwm=raw)


def main():
    selected_kernel43_channel = kernel43_channel(sys.argv[1:])
    selected_kernel44_channel = kernel44_channel(sys.argv[1:])
    bounded = selected_kernel43_channel is not None or selected_kernel44_channel is not None
    selected_kernel = ("7.0.0-44-generic" if selected_kernel44_channel is not None else
                       "7.0.0-43-generic" if selected_kernel43_channel is not None else "7.0.0-38-generic")
    manual = manual_arguments(sys.argv[1:]) if sys.argv[1:2] == [MANUAL_CONFIRM] else None
    interval = range_arguments(sys.argv[1:]) if sys.argv[1:2] == [RANGE_CONFIRM] else None
    channel = manual.channel if manual else interval.channel if interval else selected_kernel43_channel or selected_kernel44_channel or 1
    targets = None if interval or manual or bounded else trial_targets(sys.argv[1:])
    aba = targets is not None
    if os.geteuid() != 0:
        raise SystemExit("Requires root and an explicit bounded SMM trial confirmation")
    sys.dont_write_bytecode = True
    sys.path.insert(0, "/usr/lib/alienware-control-center")
    from awcc_linux.profile_recovery import acquire_singleton
    if interval or manual or bounded:
        from awcc_linux.fan_integrity import payload_digest
        if payload_digest() != "a30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048":
            raise RuntimeError("Installed monitoring payload changed")
        for module, expected in (("dell_smm_hwmon", "8458A40D2AFB98EBD7A8045" if bounded else "597467C636F648DDB75F4DC"),
                                 ("alienware_wmi", "28A4134FBF8432C66D7C668")):
            if Path(f"/sys/module/{module}/srcversion").read_text().strip() != expected:
                raise RuntimeError("Driver changed")
    held = acquire_singleton()
    roots = [p.parent for p in Path("/sys/class/hwmon").glob("hwmon*/name") if p.read_text().strip() == "dell_smm"]
    if len(roots) != 1:
        raise RuntimeError("Require exactly one dell_smm provider")
    hwmon = roots[0]
    prefix = "awcc-smm-manual." if manual else "awcc-smm-range." if interval else "awcc-smm-aba." if aba else "awcc-smm-pwm192."
    directory = Path(tempfile.mkdtemp(prefix=prefix, dir="/run"))
    fence, finished = directory / "fence", directory / "finished"
    log = os.open(directory / "audit.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)

    def event(kind, **data):
        line = json.dumps(dict(time=time.time(), event=kind, **data)) + "\n"
        emit(log, line)

    def kernel_warnings():
        p = subprocess.run(["journalctl", "-k", "-b", "--since", f"@{epoch:.6f}", "--no-pager", "-o", "cat",
            "--grep=soft lockup|hard LOCKUP|blocked for more|NVRM: Xid|watchdog: BUG|WARNING:|BUG:"],
            capture_output=True, text=True, timeout=3, check=False,
            env={**os.environ, "LC_ALL": "C"})
        check_warnings(p)

    def sample(stage, baseline=None, *, auto=False, check_kernel=True):
        p = subprocess.run(["/usr/bin/python3", "-I", "-B", "-c", READ], capture_output=True, text=True, timeout=3, check=True)
        s = json.loads(p.stdout)
        event("sample", stage=stage, snapshot=s)
        assess(s, baseline, auto=auto, channel=channel, kernel=selected_kernel)
        if check_kernel:
            kernel_warnings()
        return s

    def write(raw=None, *, manual_request=False):
        if manual_request and (manual is None or raw is not None):
            raise RuntimeError("Manual toggle outside explicit per-fan probe")
        if manual:
            allowed = raw is None
        elif interval:
            allowed = raw is None or (type(raw) is int and interval.first <= raw <= interval.last)
        else:
            allowed = allowed_setpoint(raw, aba, targets)
        if not allowed:
            raise RuntimeError("Setpoint outside the explicitly selected trial")
        # Serialize restoration with writes; a fenced writer may never resume.
        with (directory / "mutation.lock").open("a") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            if (raw is not None or manual_request) and (fence.exists() or time.monotonic() >= deadline):
                raise RuntimeError("Expired/fenced experiment")
            node, value = (f"pwm{channel}_enable", 1) if manual_request else (f"pwm{channel}", raw) if raw is not None else (f"pwm{channel}_enable", 2)
            event("write-start", node=node, value=value)
            if (raw is not None or manual_request) and (fence.exists() or time.monotonic() >= deadline):
                raise RuntimeError("Expired/fenced before write")
            (hwmon / node).write_text(f"{value}\n")
            event("write-finished", node=node, value=value)

    epoch = time.time()
    event("start", hwmon=str(hwmon), audit=str(directory / "audit.jsonl"),
          channel=channel, first=interval.first if interval else None, last=interval.last if interval else None,
          plan=("per-fan enable1 once; fast mode observations through4s; enable2 and4 recovery samples" if manual else
                "bounded PWM range; one write/point; 1s dwell; all-channel samples; BIOS-auto4 samples" if interval else
                f"baseline3samples; A1 PWM{targets[0]} 15s; B PWM{targets[1]} 15s; A2 PWM{targets[2]} 15s; 1Hz; one write/phase; BIOS-auto4 samples"
                if aba else "baseline3s; single PWM192 +10s; BIOS-auto4 samples" if bounded else
                "baseline3s; single PWM192 +10s; BIOS-auto4 samples; baseline wait <=20s; five PWM192 at3s +15s; BIOS-auto4 samples"))
    reference = sample("preflight", auto=True)
    baseline = reference["temperatures"]
    for _ in range(2):
        time.sleep(1)
        sample("baseline", baseline, auto=True)
    deadline = time.monotonic() + 65
    parent = os.getpid()
    guardian = os.fork()
    if guardian == 0:
        os.setsid()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, signal.SIG_IGN)
        try:
            while not finished.exists():
                if time.monotonic() >= deadline or os.getppid() != parent:
                    fence.touch()
                    event("watchdog-fired")
                    write()
                    for _ in range(4):
                        sample("watchdog-recovery", auto=True, check_kernel=False)
                        time.sleep(1)
                    event("watchdog-restored", ok=True)
                    break
                time.sleep(.1)
        except BaseException as exc:
            event("watchdog-recovery-error", error=repr(exc))
        os._exit(0)

    def interrupted(signum, _frame):
        raise RuntimeError(f"Signal {signum}: stop and restore")
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)
    error = None
    try:
        if manual:
            def fast_read():
                result = subprocess.run(["/usr/bin/python3", "-I", "-B", "-c", FAST_READ, str(hwmon)],
                                        capture_output=True, text=True, timeout=3, check=True)
                return json.loads(result.stdout)
            manual_trial(channel, lambda stage, **kw: sample(stage, baseline, **kw), write, fast_read, event)
        elif interval:
            range_trial(interval.first, interval.last,
                        lambda stage, **kw: sample(stage, baseline, **kw), write, event)
        elif aba:
            aba_trial(lambda stage, **kw: sample(stage, baseline, **kw), write, targets=targets)
        for stage, seconds in (() if aba or interval or manual else single_stages(bounded)):
            if stage == "repeat":
                until, consecutive = min(time.monotonic() + 20, deadline - 23), 0
                while time.monotonic() < until:
                    state = sample("repeat-baseline-wait", baseline, auto=True)
                    consecutive = consecutive + 1 if rpm_baseline_matches(state, reference) else 0
                    if consecutive == 3:
                        break
                    time.sleep(1)
                if consecutive != 3:
                    raise RuntimeError("RPM baseline did not settle with enough fixed lease margin; repeat not started")
            sample(stage + "-prewrite", baseline, auto=True)
            began, count = time.monotonic(), 0
            while time.monotonic() - began < seconds:
                elapsed = time.monotonic() - began
                if (stage == "single" and count == 0) or (stage == "repeat" and due_writes(elapsed, count)):
                    if count:
                        sample(stage + "-prewrite", baseline)
                    write(192)
                    count += 1
                sample(stage, baseline)
                time.sleep(.5)
            event("phase-ended", stage=stage, writes=count)
            write()
            for _ in range(4):
                sample(stage + "-restored", baseline, auto=True)
                time.sleep(1)
    except BaseException as exc:
        error = repr(exc)
        event("test-error", error=error)
    finally:
        fence.touch()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, signal.SIG_IGN)
        try:
            write()
            for _ in range(4):
                sample("final-restored", auto=True, check_kernel=False)
                time.sleep(1)
            finished.touch()
            event("restored", ok=True, test_error=error)
        except BaseException as exc:
            error = error or repr(exc)
            event("recovery-error", error=repr(exc))
        os.waitpid(guardian, 0)
        os.close(held)
        os.close(log)
    return 1 if error else 0


if __name__ == "__main__":
    raise SystemExit(main())
