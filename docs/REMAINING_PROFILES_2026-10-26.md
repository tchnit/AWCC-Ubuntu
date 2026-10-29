# Remaining profile validation — 2026-10-26

This section preserves the earlier 20-second-timeout failure. A later,
separately authorized installation/trial passed Performance → Low Power →
Performance on the follow-up payload, without reproducing the long delay.
See `DEPLOYMENT_2026-10-26.md`, follow-up section. That success does not erase
this failure or validate timeout recovery, Balanced+, Custom or manual fans.

User requested Low Power, Balanced+ and Custom validation and unlocking all
controls. Current-payload compatibility was checked again before any command.
The installed desktop and root helper matched digest
`0cdfbea57690fe639920f85bd68dbd002d8628c876f81fc036e2a097fa76ab63`.
Initial baseline was Performance/PPD Performance, AC online, boost 0 on all
four AWCC fans, SMM BIOS-auto 2/2/2/2, no awccd/i8kmon, valid AWCC CPU and
NVML GPU readings. The fan production record was absent.

Plan: use installed normal-user clients for Low Power → Balanced+ → Custom,
observe four independent snapshots after each target, retain Custom's 50 C
entry guard, then restore the original Performance baseline. No manual boost
was part of this profile trial.

| Target | Actual result |
| --- | --- |
| Low Power, PPD route | **Failed**: `powerprofilesctl set power-saver` exceeded the existing 20-second timeout. Helper returned failure and reported verified restoration to Performance. |
| Balanced+ | Not attempted after the Low Power failure and kernel warning. |
| Custom | Not attempted after the Low Power failure and kernel warning. |

The request began around 16:30:14 local log time. At 16:30:42, the kernel
reported `watchdog: BUG: soft lockup - CPU#5 stuck for 26s! [swapper/5:0]`.
Its stack was in `cpuidle_enter_state` / `intel_idle`; it did not identify
an Alienware WMI call. The events overlap, but this is **not proof** that the
profile request caused the lockup. No PPD service journal explanation was
available. The service remained active. The current-boot journal search found
one matching soft-lockup event.

The runner exited 1 and preserved its failed transcript. It made no further
profile requests after the failure because the helper had already restored
Performance. Four independent post-result samples confirmed Performance in
both interfaces, boost 0 and BIOS-auto. Four later health samples confirmed the
same baseline, with AWCC RPM 5000/5000/3000/3000 and AC online. CPU was 53 C;
coretemp package also read 53 C during the subsequent read-only check. These
readings establish the observed restored state, not a cause for the lockup.

Additional read-only check: the installed native fan reader returned a real
Performance snapshot in 1.725 seconds, below its 3-second read limit. No fan
port was armed, no guardian/session started, and no boost was written. This
does not validate fan actuation or recovery.

Local evidence (ignored by Git):

- `research/results/hardware-remaining-profiles-2026-10-26-run1.jsonl`
- `research/results/low-power-post-failure-health-2026-10-26-run1.jsonl`
- `research/results/low-power-kernel-2026-10-26-run1.txt`

The software source, installed policy, timeouts, temperature guards, kernel,
drivers and services were not changed in this trial. No verification record
was created, and the production fan gate remains closed. The earlier fan3
raw-0 guard failure is also unresolved. All-range fan control cannot be marked
verified from this result.

Next: investigate the PPD timeout and coincident idle-CPU lockup using the
saved evidence before any more hardware trials. Do not merely increase the
timeout, suppress a stopped-fan/temperature guard, or turn this failure into
an E2E pass. Balanced+ and Custom remain pending on this payload.
