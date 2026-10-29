# Guarded 4×256 fan sweep — 2026-10-27

The operator explicitly confirmed testing all four channels at every integer
raw 0–255, allowing a failed value to be skipped only after verified recovery.
The controller is `research/fan_range_sweep.py`. It reuses the installed-helper
35-sample hold runner, makes no direct hardware writes, and does not create a
production certificate. No app/helper deployment or permission change occurred.

## Execution contract

- Order: fan1/raw0 through fan1/raw255, then fans 2, 3 and 4 likewise: 1,024
  distinct cases. Other channels initialize/remain at 100. Recovery returns
  all boosts to baseline 0 only after verifying the original standard profile.
- Separate session per level, existing guardian/deadlines and 35-second hold.
  A matching ACK, full hold, stable tail and four independent restored samples
  are required for a pass. Raw is not RPM percent.
- A generic RPM/boost rejection or unstable tail can be recorded as a failed
  trial and advanced past only after helper exit, authenticated helper restore
  acknowledgement, and four consistent baseline observations with all fans
  spinning. This is not a declaration that the rejected value is safe.
- Recheck candidate fingerprint, AC, telemetry, baseline/boost/BIOS-auto,
  competing controllers and new kernel warnings before **every** new session.
  Temperature, missing AC, stale data, deadline/initialization problems,
  unknown errors, authentication failure or incomplete recovery pause the
  sweep without counting the pending level as tested.
- PolicyKit remains active for each session. Failure/cancellation is not
  bypassed. An unattended machine cannot be promised to finish these prompts.
- A single user-owned sweep lock prevents concurrent controllers. Checkpoints
  are replaced atomically with fsync and bound to the exact helper payload.
  Completed pass/fail cases are skipped on resume, not silently repeated.
  An unresolved in-flight case requires manual process/transcript review;
  the controller will not automatically restart an unknown hardware state.
- Interrupting the controller never sends kill/terminate to the observer or
  privileged recovery owner. Detached per-trial observers can finish their
  existing session/recovery. Review a pending case before resuming afterward.

Minimum hold time alone is nearly ten hours; profile transitions, recovery,
observations, authentication and cooling add substantial time. Completion of
the sweep (including failed trials) is **not** production readiness or proof
of sustained/multi-channel safety.

## Validation and initial launch

Full no-write suite before launch: **393 tests, 0 failures, 0 errors,
0 skipped**, exit 0 (22.036 seconds). Eleven new tests cover plan coverage,
recovery-gated continuation, incomplete/mismatched ACK/hold/evidence rejection,
hard safety stops, checkpoint/resume, changed payload, explicit authorization
and preserving child processes on interruption. The classifier was separately
checked against both retained real fan3/fan4 raw-0 failure transcripts: both
are recorded as failed, recovered trials, not passes. Whitespace check passed.

Started controller PID **500354**, using the installed desktop interpreter,
on candidate `8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.
The process is a current user job, not an installed service or boot task.
Live local files (ignored by Git) are the authoritative progress:

- `research/results/fan-range-sweep-2026-10-27-run1.json`
- `research/results/fan-range-sweep-2026-10-27-run1.progress.jsonl`

Each result links its exclusive per-level transcript; stderr logs are separate.
PID/launch notes are historical, not evidence the process is still running.

Initial observed hardware progress: fan1/raw0 passed all 35 samples with
tail RPM 2200/2200/2200/2200 and four verified restored observations. Controller
then began fan1/raw1. Only 1/1,024 was complete at that checkpoint observation;
later progress must be read from the live files, not inferred from this note.

Resume after checking checkpoint status and any pending session:

```sh
PYTHONDONTWRITEBYTECODE=1 /home/merlin/.local/share/alienware-control-center/venv/bin/python -B \
  research/fan_range_sweep.py --confirm-guarded-fan-range-sweep \
  --state research/results/fan-range-sweep-2026-10-27-run1.json
```

Do not remove a live sweep lock, discard pending evidence, turn failed cases
into passes, or create `fan-control-verified.json` from a completion count.

## Explicit kernel-warning review (operator opt-in)

After the 12:50 two-CPU softlockup, the operator approved a narrow reviewed
warning mechanism. `--kernel-review PATH` accepts a manually prepared JSON
record only while paused specifically for a kernel warning, with no unresolved
in-flight trial. It requires the exact checkpoint epoch and payload, a note,
the exact pending journal records (`cursor`, `boot_id`, `message`), and a
SHA-256-bound, passed/restored profile-cycle log on that payload completed
within five minutes, with no new kernel warnings. It rechecks every existing
hardware preflight condition before saving acceptance under the sweep lock.
The cycle log is an operator diagnostic, not a production certificate.

The checkpoint keeps the original start time and all results. Accepted records
and review/evidence metadata are appended, not used to move the journal time
window. Each subsequent preflight reads the journal in JSON and rejects any
warning not matching all three fields. The same error on the same CPU with a
new journal cursor therefore still stops. No automatic warning collection,
wildcard exemption or retry loop is provided. Helper leases, guardians, thermal
limits, recovery and production gates are unchanged. Research files remain
user-owned evidence, not a privileged security boundary.

This is controlled research continuation after explicit risk review, **not a
fix or proof of safety for the intermittent stall**. Journal query/parse/identity
errors fail closed; inaccessible or missing journal history remains a logging
limitation. Preserve the pre-review checkpoint and diagnostic transcripts.

## Coarse raw sampling — separately approved 2026-10-27

Operator requested increments of 10–20 instead of 1; selected step **10**.
The research runner accepts `--raw-step 1|10|20`, persisting the chosen step
for later resumes. Default remains 1 for a new/old checkpoint without this
field. Steps 10/20 use raw0,10,20…250,255 (108 channel/level cases) or
raw0,20,40…240,255 (56 cases), respectively. These are firmware raw units,
not PWM percentages, linear physical speed or a maximum-speed calibration.

All existing pass/fail records remain; unselected values are neither attempted
nor marked passed. Switching after fan1/raw0–40 therefore next attempts fan1
raw50. The raw41 aborted initialization stays in its transcript, not a completed
level. With 41 dense results preserved, the 108-point plan has five already
completed selected cases and 103 remaining (144 distinct results if all finish).

`completed` in progress events remains actual distinct tested coverage out of
1,024; `plan_completed`/`planned_cases` separately report the selected plan.
Completing a coarse plan yields `sampled-complete`, never full-range completion
or a production certificate. Switching explicitly back to step1 can fill gaps.
Every selected case still gets the unchanged preflight, 35-sample hold, helper
guards, lease, recovery and independent restoration checks. There is no automatic
retry for initialization/lease/AC/kernel failures and no privileged deployment.
