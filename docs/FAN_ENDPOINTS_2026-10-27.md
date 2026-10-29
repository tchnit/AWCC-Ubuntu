# Endpoint retry — 2026-10-27: failed, restored

## Follow-up: skip fan3 endpoint, fan4/raw0 also failed

The operator then requested skipping fan3 and testing the other channels.
The announced sequence was fan4 → fan1 → fan2, raw 0 then 255 as separate
35-second holds, stopping the batch on any guard failure. Fan3 was excluded
from endpoint commands, not removed from session initialization: it stayed
at raw 100 in Custom and returned to baseline 0 during recovery.

Fan4/raw0/run1 was the only executed trial in this batch. Baseline was
Performance, CPU 51 C / NVML GPU 44 C, boosts 0, BIOS auto, and unchanged
matching payload. Ready margin was 53.853 seconds. The raw-0 write was ACKed,
then the helper's own RPM/boost guard initiated recovery **1.237 seconds**
after the write finished. Runner/helper both exited 1. The observer's first
sample was already Balanced, all boosts 0, RPM 4000/4100/2700/0; root audit
confirms that recovery had begun before that sample. It therefore does not
identify the helper's rejected snapshot or establish a physical fan stop.

The batch stopped: no raw255, fan1 or fan2 endpoint writes were attempted.
Root `restore-complete: true` and four independent post-exit samples confirmed
Performance/PPD Performance, boosts 0, BIOS auto and spinning fans. Final later
RPM 5000/5000/3000/3000, CPU 52 C / GPU 44 C; no new kernel warning found.
No guard, payload, certificate, permission rule or deadline changed.

Evidence in `research/results/` (gitignored):

- `hardware-fan-helper-2026-10-27-validation-fan4-hold-raw0-run1.jsonl`
- `hardware-fan-helper-2026-10-27-validation-fan4-hold-raw0-run1-root-audit.jsonl`

The helper's rejected snapshot is still not recorded. Detailed pre-recovery
diagnostics remain the next step, rather than disabling the guard. No full
suite rerun for this unchanged-code hardware trial; whitespace/helper checks
passed afterward.

## Earlier fan3 endpoint retry

The operator explicitly approved endpoint trials in order fan3 → fan4 →
fan1 → fan2, each at raw 0 then 255 in separate 35-second holds, with the
other channels at 100. The plan required stopping the entire sequence on
any guard failure. This was endpoint testing, not an exhaustive 256-value
sweep or authorization to bypass guards.

Read-only preflight confirmed AC, matching installed/source helper candidate
`8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`,
Performance in both APIs, boost 0 and four BIOS-auto/spinning channels.
First runner baseline CPU 52 C / NVML GPU 44 C. The prior failure's local
transcript was reviewed: its rejected observer sample was missing. The new
runner logs every observer sample before validation, allowing a repeat to
capture whether the observed failure is in raw operation or recovery.

## Actual result

Only fan3/raw0/run1 was executed. Helper initialization to all-100 completed
with 53.880 seconds remaining, so the existing 48-second margin check passed.
Custom entry took 0.069847 seconds, not a long stall. The raw-0 write was
ACKed; the first independent sample reported Custom, fan3 boost 0 and
2700 RPM, with the other channels at 100 and positive RPM.

The helper then rejected its own snapshot with:
`RPM/boost không hợp lệ hoặc quạt dừng sau settle.`
Root audit shows recovery began **1.655 seconds after the raw-0 write
finished**, before the observer's second sample. The observer's second
sample was Balanced with all four RPM/boost readings 0 and also failed its
guard. That sample was taken **during recovery**, not stable raw operation:
it does not establish that raw 0 physically stopped all fans or even identify
the original offending channel. The helper's rejected snapshot is not logged,
so its exact bad RPM/boost value remains unknown. The new evidence establishes
an independent helper-side failure, not merely the old observer failure.

The runner stopped the batch immediately. Raw 255 and all remaining channels
were **not attempted**. The planned 35-second hold was not completed and no
stability pass was recorded. Runner exit 1, helper exit 1, `passed: false`.

## Recovery and evidence

Root audit confirms guardian armed before writes; recovery started, used
Balanced then Performance, and cleared boosts only after verifying the
standard profile. It ended with `restore-complete: true`. The helper returned
`restored: true`; four independent post-exit samples confirmed Performance/
PPD Performance, boosts 0, BIOS auto and spinning fans. A later read-only
check found RPM 5000/5000/3000/3000, CPU 54 C and GPU 44 C. No new kernel
soft/hard lockup, BUG or blocked-task warning was found during the trial.
No recovery owner was manually terminated.

Local gitignored evidence:

- `research/results/hardware-fan-helper-2026-10-27-validation-fan3-hold-raw0-run1.jsonl`
- `research/results/hardware-fan-helper-2026-10-27-validation-fan3-hold-raw0-run1-root-audit.jsonl`

Production fan control remains locked and certification absent. No source,
installer, guard, lease, driver or permission configuration changed. The
full no-write suite was not repeated for this hardware-only trial; its most
recent result is 382 tests passed, recorded in the recovery report, not new
validation here. `git diff --check` passed after documentation updates.

Next: preserve a detailed rejected helper snapshot (channel, RPM, boost,
profile and freshness) **before recovery** without changing guard decisions.
Review that instrumentation and its payload/deployment implications before
another endpoint attempt; do not repeatedly send raw 0 or suppress the guard
based on the observer's recovery-time zeros.

## Read-only cause analysis

Source/log correlation and fake-state checks identify the immediate stop
condition in `fan_policy.check_snapshot`: the observed message can only come
from an invalid/missing/out-of-range boost, invalid/missing/out-of-range RPM,
or zero RPM while `require_spinning` is true. The session checks all four
channels, not only the selected channel. Raw 0 itself is accepted by the
protocol and this policy when valid spinning telemetry is supplied; a
fake Custom/raw0/spinning snapshot passed. Five fake variations (zero,
missing or >20000 RPM; missing or >255 boost) reproduced the identical error.
These are no-write software checks, not hardware proof.

Both raw writes completed in about 0.0012 seconds and were ACKed. Neither
audit has `watchdog-fired`; the error is not the lease/heartbeat branch,
temperature branch or production gate. Recovery began 1.654524 seconds after
fan3/raw0 and 1.237343 seconds after fan4/raw0. The observer's bad samples
followed recovery by 0.871643 and 0.263964 seconds respectively. Balanced is
explicitly commanded by recovery, not evidence that the firmware autonomously
changed profile before the helper error.

Two observability gaps prevent an exact hardware/firmware root-cause claim:
the helper does not retain the rejected snapshot/channel/value, and the
backend converts sysfs I/O or integer-parse failures to `None`, losing the
original read error. The retained driver source propagates WMI read errors
and returns firmware RPM values; it does not guarantee a positive RPM.
Thus a transient read failure, an invalid firmware value or a real zero-RPM
report remain distinguishable hypotheses, not established causes. There were
no kernel entries in the endpoint trial interval to resolve them.

Minimal next diagnostic change: retain channel, RPM, boost and rejection
reason in the helper error before recovery, keeping every rejection and
recovery decision unchanged. That would change the helper fingerprint and
needs a reviewed, separately approved deployment before any new hardware
trial. This analysis made no source change and ran no setters or probes.
