#!/usr/bin/python3
"""No start is sent; premature set must be rejected before hardware action."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

CASES = (
    ("production-denied", "session", b"", 77),
    ("cancel-before-start", "experimental-session", b"", 0),
    ("premature-set", "experimental-session", b'{"op":"set","channel":1,"raw":100,"seq":1}\n', 1),
    ("malformed-handshake", "experimental-session", b'{bad}\n', 1),
)


def cases(route):
    if route not in {"validation-session", "experimental-session"}:
        raise ValueError("Unsupported no-start route")
    return tuple((name, target if name == "production-denied" else route, request, code)
                 for name, target, request, code in CASES)


def acceptable(name, code, events, audit, mode="experimental-limited"):
    if any(x.get("protocol") != 1 for x in events):
        return False
    if name == "production-denied":
        return code == 77 and len(events) == 1 and events[0].get("event") == "error" and not audit
    expected = dict((case, status) for case, _, _, status in CASES)
    if name not in expected or code != expected[name] or audit or len(events) != 2:
        return False
    start, end = events
    return (start.get("event") == "starting" and start.get("mode") == mode
            and end.get("event") == "stopped" and end.get("mutated") is False
            and end.get("restored") is False)


def controls():
    roots = {}
    for path in Path("/sys/class/hwmon").glob("hwmon*/name"):
        name = path.read_text().strip()
        if name in {"alienware_wmi", "dell_smm"}:
            if name in roots:
                raise RuntimeError("Ambiguous hwmon provider")
            roots[name] = path.parent
    profiles = [p.parent for p in Path("/sys/class/platform-profile").glob("*/name")
                if p.read_text().strip() == "alienware-wmi"]
    if len(profiles) != 1:
        raise RuntimeError("Ambiguous profile provider")
    return dict(profile=(profiles[0] / "profile").read_text().strip(),
                boosts=[int((roots["alienware_wmi"] / f"fan{i}_boost").read_text()) for i in range(1, 5)],
                auto=[int((roots["dell_smm"] / f"pwm{i}_enable").read_text()) for i in range(1, 5)])


def main():
    if os.geteuid() != 0 or sys.argv[1:] not in (["--confirm-no-start-only"],
                                               ["--confirm-no-start-only", "--validation"]):
        return 64
    validation = sys.argv[1:] == ["--confirm-no-start-only", "--validation"]
    route = "validation-session" if validation else "experimental-session"
    mode = route if validation else "experimental-limited"
    sys.dont_write_bytecode = True
    sys.path.insert(0, "/usr/lib/alienware-control-center")
    from awcc_linux.fan_integrity import FAN_HELPER, fan_candidate_reason, fan_experimental_reason, DEPLOYMENT, payload_digest
    if DEPLOYMENT.exists() or fan_candidate_reason() is not None or (not validation and fan_experimental_reason() is not None):
        raise RuntimeError("Require closed production, matching candidate and experimental opt-in for experimental route")
    before = controls()
    if before["profile"] not in {"balanced", "performance"} or before["boosts"] != [0] * 4 or before["auto"] != [2] * 4:
        raise RuntimeError("Not an idle ordinary baseline; no probe started")
    print(json.dumps(dict(event="preflight", controls=before, payload_sha256=payload_digest())), flush=True)
    passed = 0
    for name, route, request, _ in cases(route):
        if controls() != before:
            raise RuntimeError("State changed externally; stop remaining probes")
        child = subprocess.Popen([str(FAN_HELPER), route], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True)
        try:
            out, err = child.communicate(request, timeout=30)
        except subprocess.TimeoutExpired:
            # Never kill an owner that might unexpectedly have armed recovery.
            print(json.dumps(dict(event="pending", case=name, pid=child.pid,
                                  message="No start sent; helper preserved, inspect before continuing")), flush=True)
            return 1
        events = [json.loads(line) for line in out.splitlines()]
        audit = []
        for event in events:
            if event.get("event") == "starting":
                path = Path(event["audit"])
                if path.name != "audit.jsonl" or path.parent.parent != Path("/run") or not path.parent.name.startswith("awcc-fan-lease."):
                    raise RuntimeError("Unexpected audit path")
                audit.extend(json.loads(line) for line in path.read_text().splitlines())
        after = controls()
        ok = acceptable(name, child.returncode, events, audit, mode) and after == before and not err.strip()
        print(json.dumps(dict(event="case-result", case=name, passed=ok, exit=child.returncode,
                              helper_events=events, root_audit=audit, after=after,
                              stderr=err.decode(errors="replace"))), flush=True)
        if not ok:
            return 1
        passed += 1
    print(json.dumps(dict(event="complete", passed=passed, failed=0,
                          hardware_setters_issued=0, start_commands_sent=0, controls=controls())), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
