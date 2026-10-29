# Installed fan candidate fault recovery — 2026-10-27

The operator explicitly approved closing five identified old previews and
running EOF, heartbeat-loss and fixed-lease trials. Only preview PIDs 20461,
136099, 144283, 224293 and 338401 were terminated after matching their user
and exact script paths. Main app PID 5545 was preserved; no file was deleted.
The preview scripts can be relaunched. CPU fell from approximately 63 C to
59 C before the first trial; its NVML GPU reading was 49 C. An advisory
48 C cooling target was not reached during a 30-second read-only wait;
the subsequent snapshot passed the unchanged real startup policy (non-CPU
sensors at most 50 C, all temperatures below 70 C). No guard was relaxed.

## Payload and method

Read-only checks confirmed Alienware x17 R1 / BIOS 1.27.0 / kernel
7.0.0-38-generic, matching installed desktop/source and protected helper,
stock driver, AC online, no awccd/i8kmon, Performance/PPD Performance,
boosts 0 and four BIOS-auto channels. Candidate digest remains:
`8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.

All trials used the installed desktop interpreter and the existing
`research/fan_helper_e2e.py` validation route, with local PolicyKit auth.
Sessions ran sequentially. Each helper armed its independent guardian,
entered Low Power then Custom, initialized all four boosts to raw 100 and
performed its fault scenario without additional set/raw sweep commands.
The existing 60-second active lease and all other guards were unchanged.
The helper owns recovery to Performance and clears boosts only after
verifying the standard profile. Every trial had four independent restored
observations after helper exit, and all four fans were spinning.

## Results and root-audit verification

| Trial | Runner exit | Helper exit | Hardware/recovery result |
| --- | --- | --- | --- |
| EOF run1 | 0 | 0 | Real session; closing stdin caused verified restoration |
| Heartbeat run1 | 0 | 1, expected | Guardian fired with parent alive; verified restoration |
| Lease run1 | 0 | 1, expected | Owner detected its lease boundary after a read; verified restoration |

Root audit was read separately via authenticated read-only Python and copied
to local evidence. Heartbeat audit recorded `watchdog-fired` at
1793072135.948, followed by `recovery-start` and `restore-complete: true`.
The helper reported `Signal 15; restoring.`; this was the guardian's designed
action, not manual termination. Lease audit recorded recovery at
1793072223.595, approximately 60.19 seconds after Custom write began, then
`restore-complete: true`. Its helper message was `Đọc phần cứng kéo dài vượt
lease.`. Heartbeats continued in the lease trial; no lease was extended.

The EOF trial's Custom sysfs write took **27.209529 seconds**, leaving
26.789 seconds at ready. This met the EOF test's existing 15-second margin;
no timing criterion was changed to pass it. Custom writes in the other two
trials took 0.061097 and 0.069994 seconds. This confirms intermittent write
latency, not its cause or a kernel fix. No new soft/hard lockup, BUG, hung-task
or blocked-task warning was found in the trial interval.

Final read-only state: Performance/PPD Performance; boosts 0/0/0/0;
AWCC RPM 5000/5000/3000/3000; BIOS-auto 2/2/2/2; CPU 54 C and GPU 46 C.

## Evidence and limits

Local, gitignored evidence under `research/results/`:

- `hardware-fan-helper-2026-10-27-validation-fan1-eof-run1.jsonl`
- `hardware-fan-helper-2026-10-27-validation-fan1-heartbeat-run1.jsonl`
- `hardware-fan-helper-2026-10-27-validation-fan1-lease-run1.jsonl`
- `hardware-fan-recovery-2026-10-27-root-audits-run1.json`

No source behavior, installer, kernel, driver, service configuration,
permission rule or production verification record changed. No privileged
recovery owner was killed by the operator/observer. Full no-write suite:
**382 tests, 0 failures, 0 errors, 0 skipped**, exit 0 (19.658 seconds).
Installed-helper compatibility and `git diff --check` passed. Unit tests
are not hardware validation.

Together with the 26 October four-channel 64/100/64 trials, this completes
the current candidate's ordinary stop and these three fault scenarios.
It does not validate all raw values, endpoints, sustained/multi-channel
operation or the production client/UI path. The historical fan3 raw-0
guard failure is unresolved. The production gate remains closed; no
certification was created. Endpoint diagnostics or a separately scoped
limited-range design need a further explicit plan before hardware writes.
