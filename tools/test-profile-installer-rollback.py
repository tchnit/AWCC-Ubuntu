#!/usr/bin/python3
"""Operator-approved system test: force installer post-check failure and compare targets."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys


PROJECT = Path(__file__).resolve().parents[1]
LIBRARY = Path("/usr/lib/alienware-control-center/awcc_linux")
WRAPPER = Path("/usr/libexec/awcc-profile-helper")
POLICY = Path("/usr/share/polkit-1/actions/io.github.awcclinux.ControlCenter.policy")
GATE = LIBRARY.parent / "fan-control-verified.json"


def snapshot(path: Path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise RuntimeError(f"Target is not a regular file: {path}")
    return (stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid,
            hashlib.sha256(path.read_bytes()).hexdigest())


def main():
    if os.geteuid() != 0 or sys.argv[1:] != ["--confirm-failed-postcheck"]:
        print("Requires root and --confirm-failed-postcheck.", file=sys.stderr)
        return 64
    sources = sorted((PROJECT / "src/awcc_linux").glob("*.py"))
    targets = [LIBRARY / path.name for path in sources] + [WRAPPER, POLICY, GATE]
    before = {path: snapshot(path) for path in targets}
    installer = (PROJECT / "tools/install-helper.sh").read_text()
    project_line = 'PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"'
    check_line = 'PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B "$PROJECT_DIR/tools/check-helper.py"'
    if installer.count(project_line) != 1 or installer.count(check_line) != 1:
        raise RuntimeError("Installer changed; test injection refused.")
    trial = installer.replace(project_line, "PROJECT_DIR=" + shlex.quote(str(PROJECT)))
    trial = trial.replace(check_line, 'echo "Injected post-check failure" >&2; false')
    env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
    result = subprocess.run(["/bin/bash"], input=trial, text=True, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    print(result.stdout, end="")
    print(result.stderr, end="", file=sys.stderr)
    after = {path: snapshot(path) for path in targets}
    mismatches = [str(path) for path in targets if before[path] != after[path]]
    if result.returncode == 0 or "Injected post-check failure" not in result.stderr:
        print("FAIL: intended post-check failure was not reached.", file=sys.stderr)
        return 1
    if "previous files restored" not in result.stderr or mismatches:
        print("FAIL: rollback was not verified; inspect backup and do not use helpers.", file=sys.stderr)
        for path in mismatches:
            print(f"Changed: {path}", file=sys.stderr)
        return 1
    print(f"PASS: intentional post-check failure rolled back; {len(targets)} targets match before state.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
