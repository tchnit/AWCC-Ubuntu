# Fan PPD startup fix: deployment and bounded validation — 2026-10-28

Operator authorized the proposed backup, installation, no-start checks, fan1
raw100/150/100, EOF, heartbeat and fixed-lease trials. Production remains closed.
These results supersede the earlier workspace-only status, not historical logs.

## Deployment and recovery paths

- Desktop/venv and desktop-entry backup:
  `/home/merlin/.local/share/awcc-ppd-fix-20261028.zbj2jq/desktop` and
  `application.desktop` beside it. Deployment script/console logs retained there.
- Root backup: `/var/backups/awcc-ppd-fix-20261028.i7824xcs` contains the full
  previous library, unchanged experimental record, deployment script and manifest.
- Closed the ordinary desktop after confirming no helper child. Root deployment
  acquired the existing shared singleton lock, verified the old payload and
  reviewed source SHA256, backed up, atomically replaced **only fan_hardware.py**,
  and checked candidate identity/closed gates in a fresh isolated interpreter.
  Its exception path restores that module from backup. The successful deployment
  did not exercise rollback. Root ownership0644 verified afterwards.
- Desktop rebuilt/reinstalled offline. Source, installed desktop and root fan
  payload now match: `a30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048`.
- New actuation core: `f5aec6274cdffc6385456af774a47117bdc8e94b70ec7589d7febcc5e43e9ded`.
  Historical measured pin remains `46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615`.
  No pin, opt-in, production certificate, PolicyKit rule, driver or service changed.
  Existing experimental opt-in is deliberately stale and cannot authorize this core.
- Used the existing authenticated **validation-session**, never production or
  experimental dispatch. No UI fallback, new gate bypass or raw-range expansion.

For a separately requested rollback: close the desktop, ensure restoration and
no active session, acquire the shared lock, restore the manifest's saved module
and backed-up desktop/entry, then verify matching payload and closed production.
Do not terminate a recovery owner or run installation/rollback during a session.

## Validation

Machine freshly checked: x17 R1, BIOS1.27.0, kernel7.0.0-38-generic, stock AWCC
srcversion28A4134FBF8432C66D7C668, AC1. Ordinary Performance baseline: boost0,
SMM-auto2 on all four channels; awccd/i8kmon inactive. An editor had the user's
legacy fan-hold script open, but no executing instance was found. Desktop stayed
closed throughout the hardware trials.

No-start probe gained an explicit validation-route option, retaining its default
experimental behavior and strict mode/outcome/audit checks. One new regression
proves fixed routes/no start and rejects mismatched mode/status. Actual candidate
probe: **4 passed/0 failed**, production denied77, EOF-before-start0, premature-set1,
malformed-JSON1. No start sent, no setters, empty audits, unchanged controls.
Evidence: `research/results/fan-no-start-validation-2026-10-28-run1.jsonl`.
An additional actual experimental-session request with EOF/no start was denied77
with the core-mismatch error, as required. Evidence:
`research/results/ppd-fix-2026-10-28-experimental-denied.jsonl`.

| Trial on this exact payload | Result | Helper exit | Independent restoration |
| --- | --- | ---: | --- |
| Fan1 raw100→150→100, 15 samples/phase at1Hz, then Stop | RPM4100→5100→4100, stable/repeated tails | 0 | 4/4 samples |
| EOF after actual startup | Recovered | 0 | 4/4 samples |
| Heartbeat withheld, input kept open | Root watchdog fired; `Signal 15; restoring.` | 1, expected fault | 4/4 samples |
| Heartbeats maintained until fixed lease | `Đọc phần cứng kéo dài vượt lease.`; recovery about60.024s after Custom write-start | 1, expected fault | 4/4 samples |

All four runners exited0 with passed=true/restored=true. Fault trials use only
all100 initialization, not the unused low64 metadata in their transcripts. Every
post-exit sample confirmed original Performance/PPD, all boosts0 and SMM-auto2;
final fan RPMs positive. Later observations returned5000/5000/3000/3000RPM.
Root audits independently record restore-complete=true in every trial. No
recovery process was forcibly killed by the controller. Heartbeat watchdog's
existing signal/recovery behavior is not a controller kill of the guardian.

In all45 normal-trial samples, other AWCC fans2/3/4 stayed4100/2700/2000RPM.
This is target-phase isolation only: startup initializes all four boosts and
recovery affects all fans. Root restore samples showed temporary high RPMs
(up to6600 in the normal trial), not a guarantee of a transient-free transition.
No new matching lockup/blocked-task/Xid/WARNING/BUG kernel entries were found
from the first preflight through the final checks. All12 logged PPD requests
returned0, with no timeout. Therefore the new timeout branch was NOT exercised
on hardware; mock regressions, not these trials, establish its failure behavior.

Transcripts: `research/results/hardware-fan-helper-2026-10-28-validation-fan1-`
with suffixes `stop-raw100-150-run4.jsonl`, `eof-run4.jsonl`,
`heartbeat-run4.jsonl`, `lease-run4.jsonl`. Original root audits were copied
without alteration to `research/results/ppd-fix-2026-10-28-{stop,eof,heartbeat,lease}-root-audit.jsonl`.

No-write suite before deployment:444 passed,0 failures/errors/skips,20.178s.
After deployment/trials: **444 passed,0 failures/errors/skips,21.117s**, exit0,
G_DEBUG=fatal-criticals. GTK deprecation warnings remain non-failing. Retained
log: `research/results/ppd-fix-2026-10-28-no-write-tests.log`.
Desktop reopened as normal user, PID606377, with no helper/research writer left
running at handoff. Final read-only baseline was AC1,Performance,boost0 on all
fans and5000/5000/3000/3000RPM. No monitoring automation was started.

## Remaining limits

This is validation-route evidence for a bounded fan1 experiment and all100
recovery, not certification of the production UI, all four targeted channels,
all raw values, hard75s fallback or a late D-Bus commit. PPD/firmware stalling
did not reproduce. Unrelated writers remain outside the advisory lock.
Raw0 failures on fans3/4 remain unresolved. Do not rebase the historical core
pin or create a production certificate from these partial results. A separately
reviewed evidence/policy update and remaining channel/UI/timeout/recovery work
are needed before any production activation. Monitoring remains off.
