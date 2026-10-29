# Installed fan candidate validation — 2026-10-26

The operator requested manual fan unlocking and then gave standing approval
to continue the described project work without repeated permission questions.
This authorized the scoped candidate trials, not falsifying certification,
disabling guards or bypassing PolicyKit. Codex performed the safety-critical
work directly; no Agy delegation occurred.

## Preflight and scope

Read-only checks confirmed x17 R1 / BIOS 1.27.0 / kernel 7.0.0-38-generic,
stock driver, matching installed desktop/helper and source, AC online,
Performance in both APIs, boosts 0, four BIOS-auto channels, and inactive
awccd/i8kmon. Initial CPU 46–47 C and NVML GPU 40 C. Candidate digest:
`8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.
Production certification was absent and the gate remained closed.

Each trial used the installed desktop interpreter and the existing
`research/fan_helper_e2e.py` validation route, authenticated by PolicyKit.
The helper owns all writes, shared locking, guardian and recovery. It first
sets Low Power, enters Custom and initializes all four fans to raw 100;
only the selected channel then changes 64 → 100 → 64. No sysfs writer was
added to the observer. No simultaneous sessions or raw endpoint sweeps ran.

## Results

| Channel | Run | Median tail RPM at 64 → 100 → 64 | Outcome |
| --- | --- | --- | --- |
| 1 | stop/run1 | 3300 → 4100 → 3300 | Pass, restored |
| 2 | stop/run1 | 3200 → 4100 → 3300 | Pass, restored |
| 3 | stop/run1 | No write | Not started: PolicyKit/GUI failure, exit 126 |
| 3 | stop/run2 | 1700 → 2700 → 1700 | Pass, restored |
| 4 | stop/run1 | 1200 → 2000 → 1200 | Pass, restored |
| 1 | eof/run1 | No write | Not started: PolicyKit/GUI failure, exit 126 |

Every passed trial had 15 independent observations per level, matching
boost/ACK, stable tails and repeated low response, and four independent
post-exit samples confirming Performance/PPD Performance, boost 0 and BIOS
auto. Final spinning-fan checks passed. Tail medians and the 15-sample counts
were separately recomputed from retained transcripts. Helper exits were 0.

GNOME's user journal explicitly recorded `Failed to show modal dialog` for
the fan-session action on both failed attempts. Neither received a start
handshake or mutated hardware. The runner's `restored: true` for those
attempts means the original baseline was still observed; it is **not** proof
of a real recovery. The first authentication-only failure was retried once,
with a fresh transcript, and succeeded. The later EOF failure stopped the
fault-test sequence: heartbeat-loss and fixed-lease trials were not started.
No permission rule was changed to bypass this problem.

Final independent read-only check: Performance/PPD Performance, all boost 0,
AWCC RPM 5000/5000/3000/3000, BIOS-auto 2/2/2/2, CPU 57 C and GPU 46 C.
Kernel-journal checks from the first preflight through final observation
found no new soft/hard lockup, BUG or blocked-task warning. No privileged
recovery owner was killed. No installer, driver/kernel change, guard change,
lease extension or production verification record was performed.

## Evidence and remaining blockers

Local JSONL files are retained and ignored by Git under `research/results/`:
`hardware-fan-helper-2026-10-26-validation-fan{1,2,4}-stop-run1.jsonl`,
`hardware-fan-helper-2026-10-26-validation-fan3-stop-run{1,2}.jsonl`, and
`hardware-fan-helper-2026-10-26-validation-fan1-eof-run1.jsonl`.
These brace forms describe filenames, not a single combined transcript.

This validates physical response at the two tested raw levels and ordinary
stop recovery on this exact candidate. It does **not** validate raw 0–255,
intermediate values, the production client/UI path, or current-payload
EOF/heartbeat/lease recovery. The earlier fan3 raw-0 guard failure remains
unresolved and was not repeated without a new diagnosis. Raw values are not
RPM percentages. Production manual fan control remains locked.

Post-trial no-write suite: **321 tests, 0 failures, 0 errors, 0 skipped**,
exit 0 (8.487 seconds). `git diff --check` and the read-only installed-helper
checker passed. Unit tests are not additional hardware validation.

Next: resolve the GUI authentication availability without broadening fan
permissions, then complete current-payload fault recovery. Investigate the
earlier endpoint failure before any further endpoint write; do not promote
these two-level results to an all-range certification.
