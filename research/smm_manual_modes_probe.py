#!/usr/bin/python3
"""Explicit per-fan mode observations on stock driver; never loads a module."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

CONFIRM = "--confirm-four-per-fan-manual-probes"
PROJECT = Path(__file__).resolve().parents[1]


def summarize(events, code, channel):
    node = f"pwm{channel}_enable"
    writes = [(e.get("node"), e.get("value")) for e in events if e.get("event") == "write-start"]
    finished = [(e.get("node"), e.get("value")) for e in events if e.get("event") == "write-finished"]
    observations = [e for e in events if e.get("event") == "manual-observation"]
    assessments = [e for e in events if e.get("event") == "manual-assessment"]
    restored = [e for e in events if e.get("event") == "restored"]
    sampled_manual = (len(observations) == 7 and all(e.get("channel") == channel
                      and e["state"]["enable"][str(channel)] == 1 for e in observations))
    ok = (code == 0 and writes == finished == [(node, 1), (node, 2)]
          and len(observations) == 7 and len(assessments) == 1
          and assessments[0].get("channel") == channel
          and type(assessments[0].get("retained")) is bool
          and assessments[0]["retained"] == sampled_manual
          and len(restored) == 1 and restored[0].get("ok") is True
          and restored[0].get("test_error") is None
          and not any(e.get("event") in {"test-error", "recovery-error", "watchdog-fired",
                                         "watchdog-recovery-error"} for e in events))
    return dict(channel=channel, guard_and_restore_passed=ok, manual_all_samples=sampled_manual,
                observations=len(observations), helper_exit=code,
                first_observation_seconds=observations[0]["elapsed"] if observations else None,
                last_observation_seconds=observations[-1]["elapsed"] if observations else None)


def main(argv=None):
    if (sys.argv[1:] if argv is None else argv) != [CONFIRM] or os.geteuid() != 0:
        return 64
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(PROJECT / "research"))
    from dell_smm_pwm_recheck import MANUAL_CONFIRM, check_warnings
    directory = PROJECT / "research/results/smm-per-fan-manual-2026-10-28-run1"
    directory.mkdir(mode=0o755)
    cases = []
    epoch = time.time()
    for channel in range(1, 5):
        child = subprocess.Popen(["/usr/bin/python3", "-I", "-B",
                                  str(PROJECT / "research/dell_smm_pwm_recheck.py"),
                                  MANUAL_CONFIRM, "--channel", str(channel)],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        events = []
        with (directory / f"fan{channel}.jsonl").open("x") as stream:
            for line in child.stdout:
                stream.write(line); stream.flush()
                try:
                    events.append(json.loads(line))
                except ValueError:
                    pass
        # No timeout/kill of the owner/guardian responsible for restoration.
        code = child.wait(); child.stdout.close()
        starts = [e for e in events if e.get("event") == "start"]
        if starts:
            audit = Path(starts[0]["audit"])
            if audit.parent.parent != Path("/run") or not audit.parent.name.startswith("awcc-smm-manual.") or audit.name != "audit.jsonl":
                raise RuntimeError("Unexpected root audit")
            shutil.copyfile(audit, directory / f"fan{channel}-root-audit.jsonl")
        case = summarize(events, code, channel)
        cases.append(case)
        (directory / "summary.json").write_text(json.dumps(cases, indent=2) + "\n")
        print(json.dumps(case), flush=True)
        if not case["guard_and_restore_passed"]:
            return 1
        result = subprocess.run(["journalctl", "-k", "-b", "--since", f"@{epoch:.6f}",
                                 "--no-pager", "-o", "cat", "--grep=soft lockup|hard LOCKUP|blocked for more|NVRM: Xid|watchdog: BUG|WARNING:|BUG:"],
                                capture_output=True, text=True, timeout=3, check=False,
                                env={**os.environ, "LC_ALL": "C"})
        check_warnings(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
