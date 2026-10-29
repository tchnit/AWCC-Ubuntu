# Limited experiment installation — 2026-10-28

Operator approved backup, desktop/helper installation and limited opt-in only.
No hardware trial, hardware setting change or production unlock was performed.

## Backups and installation

- User desktop/venv and launcher entry:
  `/home/merlin/.local/share/awcc-deployment-20261028.W2gSYV/desktop`
  and `application.desktop` in the same directory.
- Root library, six changed module originals/absence, helper launcher, PolicyKit
  action and prior experimental-record absence:
  `/var/backups/awcc-limited-20261028.dvh3gfr1`. `manifest.json` maps each
  target to its saved original; null means originally absent. Deployment script
  is retained in the user backup as `deploy-root.py` for audit, not autorun.
- Installer also retained `/var/backups/awcc-fan-helper.RMdghC`.
- Existing desktop PID18344 had no children/helper session and was closed
  before installation. No privileged recovery owner was terminated.
- Desktop built/installed offline using PIP_NO_INDEX=1. Version remains
  0.1.2+fanraw255.2; distinguish this revision by payload hash, not version alone.
- Root deployment held the existing `/run/awcc-x17r1-native-boost.lock`
  nonblocking across backup, install, opt-in and checks. The installer checked
  matching common/profile modules first. Its wrapper restores changed targets
  on an installation/check exception. No new service, driver or PolicyKit rule.

## Read-only verification

Machine reports Alienware x17 R1, BIOS1.27.0, kernel7.0.0-38-generic.
Source, installed desktop package and root fan modules match.
Common helper check passed. Full fan payload SHA256:
`7135fa07d499f6124ba1b347a3403156b4839602d0a0ca7a6a492d04a1601b45`.
Measured actuation/recovery core remains
`46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615`.

Root checks and normal-user client checks report experimental available,
production unavailable. `fan-experimental-enabled.json` is root:root0644,
exactly payload/hardware-bound with status operator-opt-in. Initial atomic
creation used0600, which blocked user-side gate reads; corrected to0644 and
verified again as the normal user. Root remains the only writer. Production
`fan-control-verified.json` remains absent. No helper session was invoked.

Full no-write suite:422 passed,0 failures/errors/skipped,exit0,22.899s, with
G_DEBUG=fatal-criticals. Log: `/tmp/awcc-limited-experimental-install-tests.log`.
Installed UI imports successfully; desktop restarted PID190957. Experimental
checkbox stays default-off and does not start a session by being selected.

## Recovery and remaining limits

For rollback, first stop the session normally and confirm restoration; never
kill its privileged recovery owner. Close desktop, acquire the shared lock,
restore root targets according to the manifest (remove only newly introduced
targets marked null), and restore the backed-up desktop/launcher entry. Recheck
hashes and closed gates before reopening. Revoking the experimental record
prevents new sessions; it does not terminate an active session.

No real hardware validation of the new dispatch/UI/opt-in occurred. The106
allow-listed sampled points do not certify all1024 values or future behavior.
Raw0 for fans3/4 stays blocked; thermal/RPM/heartbeat/lease/recovery guards stay
unchanged. Intermittent profile stalls and outside-controller races remain.
Monitoring was not restarted. Any new hardware trial needs a separate approved
bounded test/recovery plan.
