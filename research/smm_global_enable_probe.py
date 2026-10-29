#!/usr/bin/python3
"""One explicitly approved 31a3 ENABLE-only trial, then return to stock.

No disable, speed/profile setter, persistent installation or production record.
Module operations and the write have no kill-on-timeout: the guardian fences
forward work, then waits for its transaction lock before restoring stock.
"""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

CONFIRM = "--confirm-temporary-driver-enable31-logging-only"
PROJECT = Path(__file__).resolve().parents[1]
STOCK = "dell_smm_hwmon"
CANDIDATE = "dell_smm_hwmon_x17r1_enable31_log"
VERSIONS = {STOCK: "597467C636F648DDB75F4DC", CANDIDATE: "4C7B7DAA92160EA4B3AA887",
            "alienware_wmi": "28A4134FBF8432C66D7C668"}
CANDIDATE_HASH = "b167165e76d9b26b46d6f9c33926a3dade0960cbf381a91915d279359a3d88c0"
PAYLOAD = "a30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def version(module):
    path = Path("/sys/module") / module / "srcversion"
    return path.read_text().strip() if path.exists() else None


def wait_provider():
    # WMI probe is asynchronous; kmod exit alone does not mean hwmon is ready.
    until = time.monotonic() + 3
    while True:
        roots = []
        for path in Path("/sys/class/hwmon").glob("hwmon*/name"):
            try:
                if path.read_text().strip() == "dell_smm":
                    roots.append(path.parent)
            except FileNotFoundError:
                pass
        if len(roots) == 1:
            return roots[0]
        if roots or time.monotonic() >= until:
            raise RuntimeError("Missing/ambiguous SMM provider after module operation")
        time.sleep(.05)


def require_forward(fenced, deadline, clock=time.monotonic):
    if fenced() or clock() >= deadline:
        raise RuntimeError("Expired/fenced: no further module swap or enable write")


def assess_snapshot(snapshot, assess, *, global_mode=False, baseline=None):
    if snapshot["daemon"] != "performance":
        raise RuntimeError("PPD route changed")
    expected = None if global_mode else 2
    if any(f["enable"] != expected for f in snapshot["smm"].values()):
        raise RuntimeError("Unexpected per-fan enable topology/state")
    # Global enable is write-only. Do NOT log fabricated per-fan observations.
    # Reuse temperature/RPM/source guards only after checking actual topology.
    checked = {**snapshot, "smm": {k: {**v, "enable": 2} for k, v in snapshot["smm"].items()}}
    assess(checked, baseline, auto=True)


def trial(remove_stock, load_candidate, sample_candidate, enable_once, check_forward):
    for action in (remove_stock, load_candidate, sample_candidate, enable_once, sample_candidate):
        check_forward()
        action()


def restore_modules(read_version, remove_candidate, load_stock):
    """Idempotent under the transaction lock; never send an unverified SMM command."""
    stock, candidate = read_version(STOCK), read_version(CANDIDATE)
    if stock not in (None, VERSIONS[STOCK]) or candidate not in (None, VERSIONS[CANDIDATE]):
        raise RuntimeError("Foreign module: recovery refuses to unload unknown code")
    if stock and candidate:
        raise RuntimeError("Both SMM modules present; manual review required")
    if candidate:
        remove_candidate()
    if not stock:
        load_stock()
    if read_version(STOCK) != VERSIONS[STOCK] or read_version(CANDIDATE) is not None:
        raise RuntimeError("Stock module restoration not confirmed")


class Probe:
    def __init__(self, held, directory, reader, assess, check_warnings):
        self.held, self.directory = held, directory
        self.reader, self.assess, self.check_warnings = reader, assess, check_warnings
        self.fence, self.finished = directory / "fence", directory / "finished"
        self.audit = os.open(directory / "audit.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self.deadline = time.monotonic() + 45
        self.epoch = time.time()
        self.baseline = None
        self.audit_failed = False

    def event(self, event, **values):
        data = (json.dumps(dict(time=time.time(), pid=os.getpid(), event=event, **values)) + "\n").encode()
        try:
            if os.write(self.audit, data) != len(data):
                self.audit_failed = True
        except OSError:
            self.audit_failed = True  # Fail closed for forward work, not recovery.
        try:
            os.write(1, data)
        except OSError:
            pass  # Observer loss must not interrupt restoration.

    def forward(self):
        if self.audit_failed:
            raise RuntimeError("Audit unavailable: forward work forbidden")
        require_forward(self.fence.exists, self.deadline)

    @contextlib.contextmanager
    def transaction(self):
        # Separate open descriptions in parent/guardian; flock serializes them.
        fd = os.open(self.directory / "transaction.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield fd
        finally:
            os.close(fd)

    def command(self, argv, txfd, *, forward=False):
        if forward:
            self.forward()
        self.event("command-start", argv=argv)
        if forward:
            self.forward()  # Includes time spent writing the audit.
        # Retain BOTH locks even if the owner dies while kmod is in the kernel.
        # Never kill a module/recovery process, even after the lease expires.
        with (self.directory / "commands.log").open("ab", buffering=0) as output:
            child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=output,
                                     stderr=subprocess.STDOUT, pass_fds=(self.held, txfd))
            code = child.wait()
        self.event("command-finished", argv=argv, code=code)
        if code:
            raise RuntimeError(f"Module operation failed ({code}): {argv}")

    def sample(self, stage, *, global_mode=False, warnings=True):
        result = subprocess.run(["/usr/bin/python3", "-I", "-B", "-c", self.reader],
                                capture_output=True, text=True, timeout=5, check=True)
        snapshot = json.loads(result.stdout)
        self.event("sample", stage=stage, snapshot=snapshot)
        assess_snapshot(snapshot, self.assess, global_mode=global_mode, baseline=self.baseline)
        if warnings:
            result = subprocess.run(["journalctl", "-k", "-b", "--since", f"@{self.epoch:.6f}",
                                     "--no-pager", "-o", "cat",
                                     "--grep=soft lockup|hard LOCKUP|blocked for more|NVRM: Xid|watchdog: BUG|WARNING:|BUG:"],
                                    capture_output=True, text=True, timeout=3, check=False,
                                    env={**os.environ, "LC_ALL": "C"})
            self.check_warnings(result)
        return snapshot

    def candidate_sample(self):
        self.forward()
        if version(CANDIDATE) != VERSIONS[CANDIDATE] or version(STOCK) is not None:
            raise RuntimeError("Wrong candidate driver")
        root = wait_provider()
        if ({p.name for p in root.glob("pwm*_enable")} != {"pwm1_enable"}
                or stat.S_IMODE((root / "pwm1_enable").stat().st_mode) != 0o200
                or {p.name for p in root.glob("pwm[1-4]")} != {"pwm1", "pwm2", "pwm3", "pwm4"}):
            raise RuntimeError("Wrong global write-only topology")
        self.sample("candidate", global_mode=True)
        return root

    def enable_once(self):
        root = self.candidate_sample()
        self.forward()
        self.event("write-start", node=str(root / "pwm1_enable"), value=2, command="31a3")
        self.forward()
        # This is the ONLY sysfs write in this harness. Never write 1 or any PWM.
        fd = os.open(root / "pwm1_enable", os.O_WRONLY)
        try:
            self.forward()
            if os.write(fd, b"2\n") != 2:
                raise RuntimeError("Short enable write")
        finally:
            os.close(fd)
        self.event("write-finished", value=2, command="31a3")

    def restore(self):
        with self.transaction() as txfd:
            if self.finished.exists():
                return
            restore_modules(version,
                            lambda: self.command(["/usr/sbin/rmmod", CANDIDATE], txfd),
                            lambda: self.command(["/usr/sbin/insmod", str(self.directory / "stock.ko.zst")], txfd))
            wait_provider()
            for _ in range(4):
                self.sample("stock-restored", warnings=False)
                time.sleep(1)
            self.event("restored", ok=True)
            self.finished.touch()

    def guardian(self, parent):
        os.setsid()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, signal.SIG_IGN)
        try:
            while not self.finished.exists():
                if time.monotonic() >= self.deadline or os.getppid() != parent:
                    self.fence.touch()
                    self.event("watchdog-fired", owner_alive=os.getppid() == parent)
                    self.restore()
                    break
                time.sleep(.1)
        except BaseException as exc:
            self.event("watchdog-recovery-error", error=repr(exc))
        finally:
            os._exit(0)


def main(argv=None):
    if (sys.argv[1:] if argv is None else argv) != [CONFIRM] or os.geteuid() != 0:
        return 64
    sys.dont_write_bytecode = True
    sys.path.insert(0, "/usr/lib/alienware-control-center")
    from awcc_linux.profile_recovery import acquire_singleton
    from awcc_linux.fan_integrity import payload_digest
    sys.path.insert(0, str(PROJECT / "research"))
    from dell_smm_pwm_recheck import READ, assess, check_warnings
    if payload_digest() != PAYLOAD:
        raise RuntimeError("Installed payload changed")
    if (any(version(m) != VERSIONS[m] for m in (STOCK, "alienware_wmi"))
            or version(CANDIDATE) or version("dell_smm_hwmon_x17r1_30a3")):
        raise RuntimeError("Driver baseline changed")
    held = acquire_singleton()
    directory = Path(tempfile.mkdtemp(prefix="awcc-enable31-log.", dir="/var/backups"))
    candidate = PROJECT / "research/module-enable31-log/dell-smm-hwmon-x17r1-enable31-log.ko"
    stock = Path("/lib/modules/7.0.0-38-generic/kernel/drivers/hwmon/dell-smm-hwmon.ko.zst")
    if stock.stat().st_uid != 0 or stat.S_IMODE(stock.stat().st_mode) & 0o022:
        raise RuntimeError("Unsafe stock module file")
    shutil.copyfile(stock, directory / "stock.ko.zst")
    shutil.copyfile(candidate, directory / "candidate.ko")
    shutil.copyfile(Path(__file__), directory / "probe-source.py")
    shutil.copyfile(PROJECT / "research/dell_smm_pwm_recheck.py", directory / "read-source.py")
    if digest(directory / "candidate.ko") != CANDIDATE_HASH or digest(directory / "stock.ko.zst") != digest(stock):
        raise RuntimeError("Backup/candidate hash mismatch")
    for path, expected in ((directory / "stock.ko.zst", VERSIONS[STOCK]),
                           (directory / "candidate.ko", VERSIONS[CANDIDATE])):
        if subprocess.check_output(["/usr/sbin/modinfo", "-F", "srcversion", str(path)], text=True, timeout=3).strip() != expected:
            raise RuntimeError("On-disk module does not match reviewed running/candidate version")
    reader = "import subprocess\n" + READ.replace("profile=s.profile.current,", "profile=s.profile.current, daemon=subprocess.check_output(['powerprofilesctl','get'], text=True, timeout=3).strip(),")
    probe = Probe(held, directory, reader, assess, check_warnings)
    probe.event("start", backup=str(directory), deadline=probe.deadline,
                hashes={p.name: digest(p) for p in directory.iterdir() if p.is_file() and p.suffix != ".jsonl"})
    probe.baseline = probe.sample("preflight")["temperatures"]
    # No recovery setters before this point. Both modules untouched on preflight failure.
    parent = os.getpid()
    guardian = os.fork()
    if guardian == 0:
        probe.guardian(parent)
    def interrupted(signum, _frame):
        raise RuntimeError(f"Signal {signum}: restore stock")
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)
    error = None
    try:
        with probe.transaction() as txfd:
            trial(lambda: probe.command(["/usr/sbin/rmmod", STOCK], txfd, forward=True),
                  lambda: probe.command(["/usr/sbin/insmod", str(directory / "candidate.ko")], txfd, forward=True),
                  probe.candidate_sample, probe.enable_once, probe.forward)
    except BaseException as exc:
        error = repr(exc)
        probe.event("test-error", error=error)
    finally:
        probe.fence.touch()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, signal.SIG_IGN)
        try:
            probe.restore()
        except BaseException as exc:
            error = error or repr(exc)
            probe.event("recovery-error", error=repr(exc))
        # Do not kill the guardian if it is waiting for an in-kernel operation.
        os.waitpid(guardian, 0)
        probe.event("complete", test_error=error, restored=probe.finished.exists())
        os.close(held)
        os.close(probe.audit)
    return 1 if error or not probe.finished.exists() else 0


if __name__ == "__main__":
    raise SystemExit(main())
