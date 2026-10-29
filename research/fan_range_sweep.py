#!/usr/bin/python3
"""Explicitly approved, checkpointed raw validation; never certifies production."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import fan_helper_e2e as trial

CONFIRM = "--confirm-guarded-fan-range-sweep"
RESEARCH = Path(__file__).resolve().parent
PLAN = tuple((channel, raw) for channel in (1, 2, 3, 4) for raw in range(256))


def make_plan(raw_step):
    if type(raw_step) is not int or raw_step not in (1, 10, 20):
        raise RuntimeError("Raw step must be 1, 10 or 20")
    if raw_step == 1:
        return PLAN
    levels = (*range(0, 256, raw_step), 255)
    return tuple((channel, raw) for channel in (1, 2, 3, 4) for raw in levels)


def save(path, state):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(state, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temporary.unlink()
            raise
    os.replace(temporary, path)


def classify(rows, code, channel, raw, payload):
    """Only ordinary level failures with proven restoration may advance."""
    try:
        first, end = rows[0], rows[-1]
        if (first["event"] != "preflight" or first["digest"] != payload
                or first["channel"] != channel or first["hold_raw"] != raw
                or first["route"] != "validation" or first["end"] != "hold"
                or end["event"] != "complete" or code not in (0, 1)
                or end["helper_exit"] not in (0, 1)):
            return "paused", "Unresolved process, authentication or transcript mismatch"
        baseline = first["snapshot"]["profile"]
        final = end["final"]
        if (baseline not in ("balanced", "performance") or end["restored"] is not True
                or final["restored"] is not True or final["mutated"] is not True):
            return "paused", "Restoration or a real session was not confirmed"
        restored = [r for r in rows if r["event"] == "after-restore"]
        if len(restored) != 4:
            return "paused", "Need four independent restored observations"
        for row in restored:
            s = row["snapshot"]
            fans = s["fans"]
            if (row["ok"] is not True or s["profile"] != baseline
                    or s["pwm_enable"] != [2] * 4
                    or sorted(f["channel"] for f in fans) != [1, 2, 3, 4]
                    or any(type(f["boost"]) is not int or f["boost"] != 0
                           or type(f["rpm"]) is not int or not 0 < f["rpm"] <= 20000 for f in fans)):
                return "paused", "Independent recovery checks failed"
        requested = any(r["event"] == "send" and r["command"] ==
                        {"op": "set", "seq": 1, "channel": channel, "raw": raw} for r in rows)
        if not requested:
            return "paused", "Target was not requested; initialization is not a level test"
        if end["passed"] is True and code == 0 and end["helper_exit"] == 0:
            samples = [r for r in rows if r["event"] == "sample" and r["phase"] == "H"]
            evaluations = [r for r in rows if r["event"] == "evaluation"]
            expected = {str(i): raw if i == channel else 100 for i in range(1, 5)}
            ack = any(r["event"] == "helper-event" and r["payload"].get("event") == "applied"
                      and r["payload"].get("seq") == 1 and r["payload"].get("channel") == channel
                      and r["payload"].get("raw") == raw and r["payload"].get("levels") == expected for r in rows)
            if (len(samples) == trial.HOLD_SECONDS and len(evaluations) == 1
                    and evaluations[0]["stable_tail"] is True and ack
                    and all(r["snapshot"]["profile"] == "custom"
                            and {str(f["channel"]): f["boost"] for f in r["snapshot"]["fans"]} == expected
                            and all(type(f["rpm"]) is int and 0 < f["rpm"] <= 20000 for f in r["snapshot"]["fans"])
                            for r in samples)):
                return "passed", "35-sample hold, stable tail and verified recovery"
            return "paused", "Incomplete or inconsistent successful hold"
        if code != 1 or end["passed"] is not False:
            return "paused", "Inconsistent runner outcome"
        # A stop for temperature, AC, telemetry age, controller or deadline is not skippable.
        messages = [str(r.get("error", "")) for r in rows if r["event"] == "test-error"]
        messages.append(str(final.get("message", "")))
        if any("RPM/boost không hợp lệ hoặc quạt dừng sau settle." in message for message in messages) and all(not message or "RPM/boost không hợp lệ hoặc quạt dừng sau settle." in message
               or message == "Đã dừng và khôi phục profile chuẩn." for message in messages):
            return "failed", "RPM/boost guard rejected trial; restoration verified, not a safe-value claim"
        if (end["error"] is None and end["helper_exit"] == 0
                and any(r["event"] == "evaluation" and r.get("stable_tail") is False for r in rows)):
            return "failed", "Unstable hold; restoration verified"
        return "paused", "Safety, initialization or unexpected failure requires review"
    except (KeyError, IndexError, TypeError, ValueError):
        return "paused", "Incomplete or malformed evidence"


def warning_records(records):
    if not isinstance(records, list) or any(
            not isinstance(r, dict) or set(r) != {"cursor", "boot_id", "message"}
            or any(not isinstance(value, str) or not value for value in r.values()) for r in records):
        raise RuntimeError("Malformed kernel warning identities")
    if len({r["cursor"] for r in records}) != len(records):
        raise RuntimeError("Duplicate kernel warning cursor")
    return records


def kernel_warnings(started_at):
    output = subprocess.check_output(["journalctl", "-k", "-b", "--since", "@" + str(int(started_at)),
                                      "--no-pager", "-o", "json"], text=True, timeout=10)
    warnings = []
    for line in output.splitlines():
        row = json.loads(line)
        message = row["MESSAGE"]
        if not isinstance(message, str):
            raise RuntimeError("Unreadable kernel message")
        if any(word in message.lower() for word in ("soft lockup", "hard lockup", "bug:", "blocked for more than")):
            warnings.append(dict(cursor=row.get("__CURSOR"), boot_id=row.get("_BOOT_ID"), message=message))
    return warning_records(warnings)


def check_kernel_warnings(started_at, reviewed=()):
    reviewed = warning_records(list(reviewed))
    if any(row not in reviewed for row in kernel_warnings(started_at)):
        raise RuntimeError("New kernel warning; review before continuing")


def accept_kernel_review(path, state, payload):
    """Explicit operator-reviewed identities, never a timestamp reset or wildcard."""
    if state.get("status") != "paused" or state.get("reason") != "New kernel warning; review before continuing":
        raise RuntimeError("Kernel review requires a kernel-warning pause")
    review = json.loads(path.read_text())
    if (review.get("payload_sha256") != payload or review.get("checkpoint_started_at") != state["started_at"]
            or not isinstance(review.get("note"), str) or not review["note"].strip()):
        raise RuntimeError("Kernel review payload/checkpoint/note mismatch")
    old = warning_records(state.get("reviewed_kernel_warnings", []))
    if not isinstance(state.get("kernel_warning_reviews", []), list):
        raise RuntimeError("Malformed kernel review history")
    new = warning_records(review["warnings"])
    pending = [row for row in kernel_warnings(state["started_at"]) if row not in old]
    if not new or new != pending:
        raise RuntimeError("Kernel review must match every pending warning exactly")
    evidence = Path(review["evidence"])
    content = evidence.read_bytes()
    if hashlib.sha256(content).hexdigest() != review["evidence_sha256"]:
        raise RuntimeError("Profile cycle evidence hash mismatch")
    rows = [json.loads(line) for line in content.splitlines()]
    final = rows[-1]
    if (not any(row.get("event") == "preflight" and row.get("payload_sha256") == payload for row in rows)
            or final.get("event") != "complete" or final.get("passed") is not True
            or final.get("restored") is not True or final.get("kernel_exit") != 0
            or final.get("new_kernel_warnings") != [] or not 0 <= time.time() - final["time"] <= 300):
        raise RuntimeError("Need a fresh passed/restored profile cycle on this payload")
    # Recheck hardware and the full journal before recording the reviewed exception.
    preflight(payload, state["started_at"], [*old, *new])
    state["reviewed_kernel_warnings"] = [*old, *new]
    state.setdefault("kernel_warning_reviews", []).append(dict(
        **review, accepted_at=time.time(), review_file=str(path.resolve())))


def preflight(payload, started_at, reviewed=()):
    from awcc_linux.backend import HardwareBackend
    from awcc_linux.fan_integrity import fan_candidate_reason, fan_deployment_reason, payload_digest, DEPLOYMENT
    from awcc_linux.fan_policy import check_snapshot
    if fan_candidate_reason() is not None or payload_digest() != payload:
        raise RuntimeError("Installed/source candidate changed")
    if DEPLOYMENT.exists() or fan_deployment_reason() is None:
        raise RuntimeError("Production must stay closed")
    began = time.monotonic()
    s = HardwareBackend().snapshot()
    if time.monotonic() - began > 3:
        raise RuntimeError("Slow independent preflight snapshot")
    ac = any(p.read_text().strip() == "1" for p in Path("/sys/class/power_supply").glob("AC*/online"))
    check_snapshot(s, ac, starting=True, require_spinning=True)
    if any(f.boost != 0 for f in s.awcc_fans):
        raise RuntimeError("Baseline boosts are not zero")
    mode = subprocess.check_output(["powerprofilesctl", "get"], text=True, timeout=5).strip()
    if s.profile.current not in ("balanced", "performance") or s.profile.current != mode:
        raise RuntimeError("Baseline profile pair not recoverable")
    for unit in ("awccd.service", "i8kmon.service"):
        result = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True, timeout=5)
        if result.stdout.strip() != "inactive":
            raise RuntimeError("Competing controller: " + unit)
    check_kernel_warnings(started_at, reviewed)


def next_transcript(channel, raw):
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    for run in range(1, 10):
        args = SimpleNamespace(route="validation", channel=channel, end="hold", run=run,
                               low=64, high=100, hold_raw=raw)
        path = trial.transcript_path(args, today)
        if not path.exists():
            return path, run
    raise RuntimeError("All nine existing runner attempt slots used; do not overwrite evidence")


def run_trial(channel, raw, path, run):
    with path.with_suffix(".stderr.log").open("x") as errors:
        child = subprocess.Popen([sys.executable, "-B", str(RESEARCH / "fan_helper_e2e.py"), trial.CONFIRM,
                                  "--channel", str(channel), "--end", "hold", "--hold-raw", str(raw),
                                  "--run", str(run), "--route", "validation"],
                                 stdout=subprocess.DEVNULL, stderr=errors, stdin=subprocess.DEVNULL,
                                 start_new_session=True)
        # Never kill the observer or privileged recovery owner on a controller interruption.
        return child.wait()


def sweep(path, payload, review_path=None, raw_step=None):
    if path.exists():
        state = json.loads(path.read_text())
        if state.get("version") != 1 or state.get("payload_sha256") != payload:
            raise RuntimeError("Checkpoint payload/schema mismatch")
        if state.get("in_flight"):
            # shortcut: interrupted in-flight trials need manual reconciliation before a restart.
            raise RuntimeError("Unresolved in-flight trial; inspect its process/transcript first")
        if (not isinstance(state.get("results"), dict) or not set(state["results"]) <= {f"{c}:{r}" for c, r in PLAN}
                or any(not isinstance(value, dict) or value.get("outcome") not in ("passed", "failed")
                       for value in state["results"].values())):
            raise RuntimeError("Invalid checkpoint results")
    else:
        state = dict(version=1, payload_sha256=payload, started_at=time.time(), results={}, in_flight=None)
    raw_step = state.get("raw_step", 1) if raw_step is None else raw_step
    plan = make_plan(raw_step)
    state.update(raw_step=raw_step, planned_cases=len(plan),
                 plan_completed=sum(f"{c}:{r}" in state["results"] for c, r in plan))
    try:
        if review_path is not None:
            accept_kernel_review(review_path, state, payload)
            save(path, state)
            print(json.dumps(dict(event="kernel-review-accepted", review=str(review_path),
                                  count=len(state["reviewed_kernel_warnings"])), ensure_ascii=False), flush=True)
        for channel, raw in plan:
            key = f"{channel}:{raw}"
            if key in state["results"]:
                continue
            preflight(payload, state["started_at"], state.get("reviewed_kernel_warnings", []))
            transcript, run = next_transcript(channel, raw)
            state.update(status="running", reason="", in_flight=dict(key=key, transcript=str(transcript)))
            save(path, state)
            print(json.dumps(dict(event="begin", channel=channel, raw=raw, transcript=str(transcript)), ensure_ascii=False), flush=True)
            code = run_trial(channel, raw, transcript, run)
            rows = [json.loads(line) for line in transcript.read_text().splitlines()]
            outcome, reason = classify(rows, code, channel, raw, payload)
            # Unknown child state is deliberately retained so resume cannot start another writer.
            complete = rows[-1] if rows and rows[-1].get("event") == "complete" else {}
            final = complete.get("final") or {}
            if (complete.get("helper_exit") is not None and
                    (outcome in ("passed", "failed") or
                     complete.get("restored") is True and final.get("restored") is True or
                     complete.get("start_handshake_sent") is False and complete.get("helper_exit") in (126, 127, 77))):
                state["in_flight"] = None
            if outcome == "paused":
                raise RuntimeError(reason)
            state["results"][key] = dict(outcome=outcome, reason=reason, transcript=str(transcript),
                                         runner_exit=code, finished_at=time.time())
            state["plan_completed"] += 1
            save(path, state)
            print(json.dumps(dict(event="result", channel=channel, raw=raw, outcome=outcome,
                                  completed=len(state["results"]), total=len(PLAN), raw_step=raw_step,
                                  plan_completed=state["plan_completed"], planned_cases=len(plan)), ensure_ascii=False), flush=True)
            time.sleep(5)
        state.update(status="complete" if raw_step == 1 else "sampled-complete",
                     reason=("All trials recorded" if raw_step == 1 else "Sampled plan recorded; untested raw values remain")
                     + ", NOT a production certification")
        save(path, state)
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        state.update(status="paused", reason=str(exc) or "Controller interrupted; recovery owner preserved")
        save(path, state)
        print(json.dumps(dict(event="paused", reason=state["reason"], completed=len(state["results"])), ensure_ascii=False), flush=True)
        return 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] != CONFIRM or os.geteuid() == 0:
        return 64
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--kernel-review", type=Path,
                        help="Explicit reviewed warning identities and fresh profile-cycle evidence")
    parser.add_argument("--raw-step", type=int, choices=(1, 10, 20),
                        help="Raw sampling step; defaults to saved checkpoint step, initially 1")
    args = parser.parse_args(argv[1:])
    import awcc_linux
    from awcc_linux.fan_integrity import payload_digest
    from awcc_linux.profile_recovery import acquire_singleton
    if "/.local/share/alienware-control-center/venv/" not in awcc_linux.__file__:
        raise RuntimeError("Use the installed desktop interpreter, without checkout PYTHONPATH")
    path = args.state.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = acquire_singleton(RESEARCH / "results/fan-range-sweep.lock")
    try:
        return sweep(path, payload_digest(), args.kernel_review, args.raw_step)
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
