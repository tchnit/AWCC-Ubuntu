#!/usr/bin/python3
"""Explicit 904-point SMM study, bounded child leases; stop on first failure."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

CONFIRM = "--confirm-all-four-pwm-0-225"
CONFIRM_REMAINING = "--confirm-all-four-pwm-64-225"
PROJECT = Path(__file__).resolve().parents[1]


def plan(start=0):
    if type(start) is not int or start not in (0, 64):
        raise ValueError("Only explicitly confirmed original or nonzero-state plans")
    return [(channel, first, min(first + 7, 225))
            for channel in range(1, 5) for first in range(start, 226, 8)]


def chunk_ok(events, code, channel, first, last):
    passed = [e["pwm"] for e in events if e.get("event") == "point-passed"]
    writes = [(e.get("node"), e.get("value")) for e in events
              if e.get("event") == "write-start" and e.get("node", "").startswith("pwm")
              and not e["node"].endswith("_enable")]
    restored = [e for e in events if e.get("event") == "restored"]
    return (code == 0 and passed == list(range(first, last + 1))
            and writes == [(f"pwm{channel}", raw) for raw in range(first, last + 1)]
            and len(restored) == 1 and restored[0].get("ok") is True
            and restored[0].get("test_error") is None
            and not any(e.get("event") in {"test-error", "recovery-error", "watchdog-fired",
                                           "watchdog-recovery-error"} for e in events))


def recovery_confirmed(events):
    outcomes = [e for e in events if e.get("event") in {
        "restored", "watchdog-restored", "recovery-error", "watchdog-recovery-error"}]
    return bool(outcomes and outcomes[-1].get("event") in {"restored", "watchdog-restored"}
                and outcomes[-1].get("ok") is True)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args not in ([CONFIRM], [CONFIRM_REMAINING]) or os.geteuid() != 0:
        return 64
    start = 64 if args == [CONFIRM_REMAINING] else 0
    total = 4 * (226 - start)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(PROJECT / "research"))
    from dell_smm_pwm_recheck import RANGE_CONFIRM, check_warnings

    name = "dell-smm-pwm-64-225-2026-10-28-run2" if start else "dell-smm-pwm-0-225-2026-10-28-run1"
    directory = PROJECT / "research/results" / name
    directory.mkdir(mode=0o755)  # Never overwrite a previous experiment.
    state = dict(status="running", pid=os.getpid(), total=total, passed=0, attempted=0,
                 failed=0, in_flight=None, restored=None, error=None, completed_chunks=0,
                 first=start, last=225, excluded_points=start*4,
                 directory=str(directory), dwell_seconds=1, chunk_deadline_seconds=65)

    def checkpoint():
        state["updated_at"] = time.time()
        temporary = directory / ".checkpoint-next"
        with temporary.open("x") as stream:
            json.dump(state, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(directory / "checkpoint.json")

    checkpoint()
    epoch = time.time()
    script = PROJECT / "research/dell_smm_pwm_recheck.py"
    reviewed = script.read_bytes()
    try:
        for channel, first, last in plan(start):
            if script.read_bytes() != reviewed:
                raise RuntimeError("Probe changed while running")
            state["in_flight"] = dict(channel=channel, first=first, last=last)
            checkpoint()
            transcript = directory / f"fan{channel}-pwm{first}-{last}.jsonl"
            events = []
            print(json.dumps(dict(event="chunk-start", **state["in_flight"])), flush=True)
            # No timeout/kill: the root child and its guardian own restoration.
            child = subprocess.Popen(["/usr/bin/python3", "-I", "-B", str(script), RANGE_CONFIRM,
                                      "--channel", str(channel), "--first", str(first), "--last", str(last)],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            with transcript.open("x") as stream:
                for line in child.stdout:
                    stream.write(line)
                    stream.flush()
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue  # Tracebacks are retained; chunk validation will fail.
                    events.append(event)
                    if event.get("event") == "write-start" and event.get("node", "").startswith("pwm") and not event["node"].endswith("_enable"):
                        state["attempted"] += 1
                        checkpoint()
                    if event.get("event") == "point-passed":
                        state["passed"] += 1
                        checkpoint()
            code = child.wait()
            child.stdout.close()
            state["restored"] = recovery_confirmed(events)
            starts = [e for e in events if e.get("event") == "start"]
            if starts:
                audit = Path(starts[0]["audit"])
                if audit.parent.parent != Path("/run") or not audit.parent.name.startswith("awcc-smm-range.") or audit.name != "audit.jsonl":
                    raise RuntimeError("Unexpected root audit path")
                shutil.copyfile(audit, directory / f"fan{channel}-pwm{first}-{last}-root-audit.jsonl")
            state["failed"] = state["attempted"] - state["passed"]
            state["in_flight"] = None
            state["last_transcript"] = str(transcript)
            checkpoint()
            if not chunk_ok(events, code, channel, first, last):
                errors = [e for e in events if e.get("event") in {"test-error", "recovery-error", "watchdog-recovery-error"}]
                raise RuntimeError(f"Chunk failed exit={code}: {errors}")
            result = subprocess.run(["journalctl", "-k", "-b", "--since", f"@{epoch:.6f}",
                                     "--no-pager", "-o", "cat", "--grep=soft lockup|hard LOCKUP|blocked for more|NVRM: Xid|watchdog: BUG|WARNING:|BUG:"],
                                    capture_output=True, text=True, timeout=3, check=False,
                                    env={**os.environ, "LC_ALL": "C"})
            check_warnings(result)
            state["completed_chunks"] += 1
            checkpoint()
            print(json.dumps(dict(event="chunk-complete", passed=state["passed"], total=total)), flush=True)
        state["status"] = "complete-short-dwell"
    except Exception as exc:
        state["status"] = "stopped"
        state["error"] = repr(exc)
    checkpoint()
    print(json.dumps(state, ensure_ascii=False), flush=True)
    return 0 if state["status"] == "complete-short-dwell" else 1


if __name__ == "__main__":
    raise SystemExit(main())
