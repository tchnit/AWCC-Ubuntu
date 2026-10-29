# API v4 chassis session trial — 2026-10-29

The operator authorized one bounded hardware trial based on the supplied
AlienFX-Tools LightFX emulator and pinned `T-Troll/alienfx-tools` source at
commit `8171ac38b97400fd433c09090638af6d87c6fdcb`.

## Reviewed scope

- Exact x17 R1 chassis controller `187c:0550`, internal interface `3-4:1.0`,
  BIOS `1.27.0`, kernel `7.0.0-38-generic`, and the previously recorded HID
  descriptor hash.
- One fixed candidate zone, ID 1. No keyboard, power-button or ring sweep.
- One control input status request using `HIDIOCGINPUT(34)` followed by the
  upstream API-v4 sequence over `HIDIOCSOUTPUT(34)`: remove (`04`), new
  (`01`), fixed direct color (`27`), finish/play (`03`). Cyan was held for
  three seconds, then the complete sequence was repeated with violet as the
  fallback.
- No finish/save (`02`), set-default (`06`), set-startup (`07`), arbitrary
  packet/color/zone input, driver detach, fan/profile command or production
  gate change.

The Windows SDK's unbounded ready loop was not copied. Each four-report
session has a pre-write monotonic deadline. The helper retains its root-only
lock, machine/device identity checks and competing-handle refusal. Signals
that could interrupt the main attempt are ignored once fallback begins.

## Offline verification and installation

Seventeen focused helper tests passed. The complete no-write suite passed
544/544 in 32.448 seconds, with no failures, errors or skips. The helper was
backed up to `/var/backups/awcc-led-helper.LQHkHj` and installed after
PolicyKit authentication. Installed and source module SHA-256 both equal
`666ff94910ba64ab769c150c3b4de4d5382cf4a45de59a1e32e2c992c1767b94`.
The installed preflight completed successfully and issued no LED report.

## Hardware result

The authorized command exited successfully. `HIDIOCGINPUT(34)` returned a
34-byte all-zero buffer (`status_code=0`); this differs from the documented
ready/busy values and is not treated as a physical acknowledgement. All four
cyan reports and all four violet fallback reports returned 34 from
`HIDIOCSOUTPUT(34)`. The helper reported `fallback_sent=true`, no error,
`color_verified=false`, and `original_state_restored=false`. No new USB/HID,
warning, error, stall or lockup entry appeared in the ten-minute post-trial
kernel-log query.

The operator subsequently observed that the **front logo changed color**.
This establishes a visible hardware effect and maps chassis zone ID 1 to the
front logo on this tested x17 R1. The observation did not separately identify
both the cyan and violet phases, so exact RGB fidelity and timing remain
unverified. The previous RGB/effect program cannot be read back through this
API, so violet is a chosen fallback rather than restoration of the original
state.

Transcript:
`research/results/led-api4-session-trial-2026-10-29-run1.jsonl`, SHA-256
`556fd2ed3f49d9ebc6fbcc9bafccffedb741274f89c62ed63c442a2360f41369`.

## Fixed RGB-order follow-up

After the operator authorized the proposed next steps, a second fixed command
was added for zone ID 1 only: red, green and blue for two seconds each, followed
by the same violet fallback. Every color used a complete remove/new/color/
finish-play session. It does not accept user RGB or zone input.

Nineteen focused tests and the complete 546-test no-write suite passed, with no
failures, errors or skips. The previous helper was backed up at
`/var/backups/awcc-led-helper.Q3ZZUQ`; installed and source helper SHA-256 both
equal `27550d67081545153626f013674eea64b309936a3352358160ab04cc739c7889`.
Preflight passed without writes.

The real command exited successfully. The initial input report returned API-v4
ready status 33. All four reports in each red, green, blue and violet session
returned 34; fallback completed and no relevant new kernel warning appeared.
The operator missed run 1, so the unchanged command was repeated. Run 2
produced the same transcript hash, and the operator confirmed that the front
logo visibly followed red, green, blue and violet in the requested order. This
verifies RGB byte order and fixed-color behavior for zone ID 1.

Transcript:
`research/results/led-front-logo-rgb-trial-2026-10-29-run1.jsonl`, SHA-256
`d24c6c696c78170aeb9548d0144f40f56eecd87aed39db9ef3493a34610dc60f`.

## Stadium candidate sweep

After RGB confirmation, one fixed command swept candidate Stadium IDs 10
through 19 in ascending order. Each ID received red for two seconds through
its own remove/new/color/finish-play session. A final zone-1 violet session was
the fallback. The helper accepts no zone argument and rejects every chassis
zone outside the reviewed allow-list `1,10..19`.

Twenty-two focused tests and the complete 549-test no-write suite passed, with
no failures, errors or skips. The prior helper was backed up at
`/var/backups/awcc-led-helper.hZDfgc`; installed and source helper SHA-256 both
equal `655e6ddf95427fe1da22955788d5b6da06c9ded87282a5a41f67798803b7f83b`.

The real sweep exited successfully with initial ready status 33. All 40 Stadium
output reports and four logo-fallback reports returned 34. A post-run kernel
query contained no USB/HID error or lockup, but did contain one generic perf
message lowering `perf_event_max_sample_rate` after an interrupt exceeded its
threshold. Causation is not established; the message is retained rather than
treated as an LED success or failure. Physical Stadium coverage and order
remain pending operator observation.

Transcript:
`research/results/led-stadium-zone-sweep-2026-10-29-run1.jsonl`, SHA-256
`8af90658966e23238effe6eead4a34b5131890ad7b2afd5f4b9006ffc6f3eaa5`.

## Fixed Stadium palette

Because the operator did not observe the timed sweep and the cluster remained
red, a fixed ten-color mapping session was used. One API-v4 session assigned:

- 10 red, 11 orange, 12 yellow, 13 lime, 14 green;
- 15 cyan, 16 blue, 17 purple, 18 magenta, 19 white.

On success the helper intentionally leaves this non-persistent session active
for visual inspection. It only attempts the violet logo fallback if the palette
session fails. No save/default/startup command or arbitrary palette/zone input
was added.

Twenty-six focused tests and the complete 553-test no-write suite passed, with
no failures, errors or skips. The installed helper backup is
`/var/backups/awcc-led-helper.7rlAjs`; installed/source SHA-256 both equal
`86b68ef052e465d4aeff8173c93bad06a996176fcae5c5e8c8fc34ad788036d7`.

The real command exited successfully with ready status 33. Its single session
completed all 13 reports (remove, new, ten colors, finish/play), each returning
34. `palette_sent=true`, `fallback_sent=false`, and no relevant kernel message
appeared in the post-run query. Physical zone order remains pending operator
inspection.

The operator then reported that the Stadium palette changed successfully. This
verifies simultaneous per-ID color control for reviewed IDs 10 through 19 on
this machine. The operator identified ID 10 at the center of the top edge, with
IDs 11 through 19 continuing clockwise. This is the verified physical order
used by the v2 preview layout.

Transcript:
`research/results/led-stadium-fixed-palette-2026-10-29-run1.jsonl`, SHA-256
`d0ea943d23a53d35c34471202a17dae9360184c676b8093aa66e64eb29355a46`.
