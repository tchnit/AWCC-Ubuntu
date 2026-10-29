# Phase 5R — current-payload fan helper validation, 2026-10-24

The installed desktop package and root helper candidate matched the checkout
after the approved three-module synchronization. Candidate digest:
`b7609f9b2ac298a27dccd6b1f06fb61269adc3f323f2369d074d9cd2f51248e6`.
All sessions used the installed desktop interpreter and PolicyKit-authenticated
`validation-session`, not a direct sysfs writer or production activation.
Baseline was Performance in PPD/platform, boost 0 on all four AWCC channels,
SMM BIOS-auto 2/2/2/2, AC online, and no awccd/i8kmon process. The helper
armed its independent guardian before mutation. Evidence is in the local,
gitignored `research/results/hardware-fan-helper-2026-10-24-*.jsonl` files.

| Trial | Median RPM A1 → B → A2 | Outcome |
| --- | --- | --- |
| fan1, raw 64 → 100 → 64, run2 | 3300 → 4100 → 3300 | Pass; restore verified |
| fan2, raw 64 → 100 → 64 | 3200 → 4100 → 3200 | Pass; restore verified |
| fan3, raw 64 → 100 → 64 | 1700 → 2700 → 1700 | Pass; restore verified |
| fan4, raw 64 → 100 → 64 | 1200 → 2000 → 1200 | Pass; restore verified |
| fan1, raw 0 → 255 → 0 | 2800 → 4050 → 2800 | **Fail**: final RPM tails still moving; restore verified |
| fan1, raw 0 held 35 s | 2000, stable final four samples | Stable observed; restore verified |
| fan1, raw 255 held 35 s | 6500, stable final four samples | Stable observed; restore verified |
| fan2, raw 0 held 35 s | 1800, stable final four samples | Stable observed; restore verified |
| fan2, raw 255 held 35 s | 6600 median, final sample 6500 | Stable observed; restore verified |
| fan3, raw 0 held, run1 | No raw set sent | **Abort**: only 26.6 s of fixed lease remained at ready; restore verified |
| fan3, raw 0 held, run2 | ACK received; first sample 2800 | **Fail**: RPM/boost guard rejected the next sample; restore verified |

Every passed 64/100 trial had 15 independent samples at each level, matching
ACK/boost read-back, positive RPM, valid temperature/AC, a stable and repeated
RPM tail, and four independent post-exit samples confirming Performance,
PPD Performance, boost 0, BIOS-auto, and spinning fans. The 0/255 trial showed
directional RPM response but failed the pre-existing stability criterion; it
must not be reclassified as a pass. Its RPM kept moving through each 15-second
phase. The subsequently defined 35-second single-level holds showed stable
tails for fan1 and fan2 at both endpoints; they do not turn the failed A/B/A
trial into a pass or establish behavior on other channels. A runner bug found
after those holds could promote a failed stability result to `complete.passed`.
The original `evaluation.stable_tail` data for all four holds was independently
checked and was `true`; the runner's completion decision was then fixed and
covered by a regression test. The repaired path has not itself had a new
hardware hold run.

The EOF fault trial (run2) passed: closing stdin after ready caused helper
stop and verified restoration. The withheld-heartbeat trial passed with helper
exit 1 as expected; root audit `/run/awcc-fan-lease.ec2ozhvn/audit.jsonl`
recorded `watchdog-fired`, then `recovery-start`, then `restore-complete: true`.
The fixed 60-second lease-expiry trial also ended with the helper's lease
error, expected exit 1, and four independent restored snapshots. No privileged
recovery process was manually terminated.

The first fan3 endpoint hold entered Custom too slowly. Root audit
`/run/awcc-fan-lease.1kjkas_e/audit.jsonl` measured 28.186 seconds for the
Custom profile write, consuming the margin needed for a 35-second hold. The
runner closed stdin without sending raw 0. On the justified single retry,
raw 0 was ACKed and boost read-back matched at sample 1, but the next sample
failed `check_snapshot()`'s combined RPM/boost/spinning guard. That sample was
not captured in the old transcript, so **which value failed is unknown**;
do not claim a confirmed zero-RPM fan. Both attempts restored baseline with
four independent post-exit checks. Future runner samples are now recorded
before guard evaluation so a similar failure is diagnosable without repeat
writes solely for logging.

Two attempts ended before any hardware write: fan1 run1 was dismissed by
GNOME PolicyKit (`pkexec` exit 126, no `starting`/`start`), and EOF run1 failed
preflight when the required NVIDIA NVML sensor source was temporarily absent.
AC later briefly reported offline; the next attempt waited until 20 consecutive
read-only AC samples were online. These are genuine reliability observations,
not successful trials.

The production verification record remains **absent**. Fan3's raw-0 guard
failure blocks all-range approval. Fan4 endpoint behavior, other raw values,
direct desktop PPD/external-controller races, and the production client/UI
path remain unvalidated on the current payload. This report does not authorize
opening the production gate or claiming fixed RPM, a linear response, or
long-running fan control.
