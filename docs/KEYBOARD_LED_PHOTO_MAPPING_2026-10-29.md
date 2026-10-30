# BABC keyboard photo-mapping trial — run once, photographs pending

## Scope and evidence boundary

The current machine passively exposes one internal Darfon keyboard at
`0d62:babc`, interface `3-9:1.0`, with a 154-byte descriptor whose SHA-256 is
`b552e49c3a7ed64aba7c2f1889a2563b17bf80ad270430ad4d5954237c9bb24f`.
Its vendor collection declares feature report ID `0xcc` with 63 data bytes,
matching the 64-byte AlienFX API-v5 transport selected by the upstream SDK for
Darfon devices. This supports the protocol family, not a BABC physical key map.

The upstream x17 R1 mapping is for PID `cabc`, not `babc`, and is not copied as
hardware truth. It only bounds the first discovery range to candidate indices
0–95; the trial exists specifically to determine which BABC index lights which
physical key. No BABC entry was found in the current upstream device table.

Primary references:

- T-Troll AlienFX-Tools SDK API-v5 detection and feature-report transport.
- T-Troll AlienFX-Tools x17 R1 `cabc` mapping, used only to bound candidates.
- The independent API-v5 protocol write-up for Darfon `0d62:0a1c`, consistent
  with the local BABC report descriptor but not treated as a BABC key map.

## Fixed visible sequence

`keyboard_led_helper.py` accepts only
`test-babc-photo-map-3x15s-cyan-final`. It emits three static frames, each held
for 15 seconds. Candidate index `i` receives one of five bright colors in each
frame according to the three base-5 digits of `i`. The three-color tuple is
unique for every index 0–95, so three top-down photographs can identify the
index associated with each lit key. The helper then sets all 96 candidates to
cyan.

Each frame uses only the reviewed volatile API-v5 sequence: reset, custom mode,
update, reset, seven color batches, loop, update. There is no save, startup,
firmware, flash, arbitrary index/color, driver detach or generic HID command.
The three frames and cyan final total 52 fixed feature reports. Every report has
a three-second pre-write deadline; there is no retry. Interrupt or failure stops
the remaining mapping frames and attempts the cyan final frame once.

## Safety gates

- Root-only wrapper and PolicyKit action; no password-free rule.
- Exact x17 R1, BIOS 1.27.0, kernel 7.0.0-38, `0d62:babc`, internal interface
  and descriptor hash checks before any write.
- Root-owned non-writable character node, raw HID identity, single lock and
  competing-handle rejection.
- Separate installer only copies the helper, wrapper and PolicyKit action; it
  never opens the controller or invokes the trial.

Nine focused mock tests and the complete 570-test no-write suite passed when
the helper was prepared. The current repository later passed its complete
576-test no-write suite before this trial.

## Approved run — 2026-10-29

After the exact 52-report scope, three-photo sequence, cyan-final recovery
attempt, and residual recovery limitation were presented, the operator replied
`bắt đầu đi`. Passive preflight again matched the pinned x17 R1, BIOS 1.27.0,
kernel 7.0.0-38, internal `3-9:1.0` BABC device, descriptor hash, root-only
character node, and absence of a competing handle.

The reviewed helper, wrapper, and PolicyKit action were installed with matching
source/installed hashes. Installer backup:
`/var/backups/awcc-keyboard-led-helper.19aKPD`.

The fixed command was then run exactly once. All three 15-second photo frames
and the cyan final frame each returned 13 host acknowledgements with
`ioctl_return=64`; the command exited 0 with an empty error and
`final_cyan_sent=true`. This is host transport evidence only:
`color_verified=false`, and it is not a verified physical key map. The next
step is to decode the three operator photographs; no further BABC write is
needed for that analysis.

At the operator's explicit request (`thử gửi lại 3 frame lại đi`), the same
fixed sequence was repeated once after another successful no-write preflight.
The repeat also completed all three 15-second frames and cyan final with 13
host acknowledgements per phase, `ioctl_return=64`, exit 0, empty error, and
`final_cyan_sent=true`. No additional report was sent after that repeat. The
replacement photographs remain the required evidence for physical mapping.

## Replacement photograph review

The three replacement images were supplied in capture order, but visual color
topology shows that capture lag shifted them by one phase: image 1 contains the
five-index color groups of pattern 2, image 2 contains the 25-index color bands
of pattern 3, and image 3 is the uniform cyan final state. These images are
useful evidence, but pattern 1 is missing. Patterns 2 and 3 identify only an
index group of five; pattern 1 is required to select the exact member. No exact
BABC physical key map is claimed from this incomplete tuple.

The operator then supplied the previously captured pattern 1 image. The full
three-pattern tuple confirms that BABC candidate IDs in the tested 0–95 range
are the keyboard's logical key IDs directly:

- Function row: `Esc=0`, `F1–F12=1–12`, `Home=13`, `End=14`, `Del=15`.
- Media column, top to bottom: `Mic=19`, `Mute=16`, `Vol+=18`, `Vol−=17`.
- Number row: `` `=20``, `1–0=21–30`, `-=31`, `==32`, `Backspace=34`.
- Q row: `Tab=40`, `Q–]=42–53`, `\\=55`.
- A row: `Caps=60`, `A–'=62–72`, `Enter=74`.
- Z row: `Left Shift=80`, `Z–/=83–92`, `Right Shift=94`.

This gives 73 unique photo-verified keys/zones. The up arrow and bottom row
remained cyan because their logical IDs are above95; they are deliberately
recorded as unverified rather than copied from the CABC reference map. No
additional hardware report was needed for this decode.

## High-ID follow-up prepared, not run

The operator requested trying another mapping. Offline preparation added one
separate exact command for candidate IDs 96–135; this range follows the highest
logical key ID in the CABC reference and is a bounded discovery range, not a
claim that BABC uses the same map. The existing 0–95 command is unchanged.

Each of three 15-second frames assigns a unique base-5 color tuple to the 40
high-ID candidates. A frame contains nine fixed feature reports. On normal
completion or failure, one 16-report cyan frame covering IDs 0–135 is attempted
once, for 43 reports total on a complete run. The command has no arbitrary
ID/color input, retry, save, startup, firmware or flash path. Cyan is the known
operator-selected baseline, but the controller cannot read back or guarantee
restoration of the prior effect program.

The new command has not been installed or invoked. A fresh read-only preflight,
installation review and explicit approval of this different write scope are
required before one photographed run.

Focused mock tests passed 9/9. The complete required no-write suite passed
577/577 in 36.262 seconds. These tests validate formatting and gates only, not
the effect of high IDs on hardware.

## Approved high-ID run

After the exact 96–135 scope, 43-report count, three 15-second frames and cyan
recovery limitation were presented, the operator replied `phê duyệt chạy
mapping ID 96–135`. Passive inventory again matched the reviewed x17 R1, BIOS,
kernel, internal BABC interface and descriptor. The installed old helper was
backed up to `/var/backups/awcc-keyboard-led-helper.V1ywIr`; all installed files
then matched the reviewed source hashes and retained root ownership/modes. The
installed preflight returned `hardware_writes=false` with no competing handle.

The fixed command ran once and exited 0. Each of the three frames returned nine
64-byte host acknowledgements with `ioctl_return=64`; cyan recovery returned
16/16, `error` was empty and `final_cyan_sent=true`. Post-run passive inventory
was unchanged and a three-minute kernel query found no matching USB/HID/error/
stall/lockup/warning entry. These remain host-side results with
`color_verified=false`; the three operator photographs are required to map the
remaining physical keys. No further feature report was sent.

Derived evidence summary:
`research/results/keyboard-led-high-id-photo-map-2026-10-29-run1-summary.json`.

The operator then explicitly requested the same three patterns again (`thử gửi
lại 3 pattern được không`). Fresh installed-helper hashes matched source and a
new no-write preflight passed. The identical fixed command was repeated once:
frames 1–3 again returned 9/9 acknowledgements each, cyan recovery returned
16/16, all `ioctl_return=64`, exit 0, empty error and
`final_cyan_sent=true`. Post-run inventory was unchanged and the kernel query
again had no matching entry. No third run or further report was sent. Replacement
photographs remain required; summary:
`research/results/keyboard-led-high-id-photo-map-2026-10-29-run2-summary.json`.

## High-ID photograph decode

The three replacement photographs, in frame order, visibly match the fixed
base-5 palette. Their SHA-256 values are:

- frame 1: `745015a7d761f19aba62b577387c0b0c95a680796aa4cabb33b38d79cc614d71`;
- frame 2: `f4cf1df14738bcb3e9d2596cf8c9ab637c0cbc3fe76d82766b35a8dc0eb31b65`;
- frame 3: `afe3cd278c0d76c64bff2d4e1987bfd9a64a6b757108369183e522da1eee51fa`.

Decoding the three-color tuples establishes these BABC IDs:

- `Left Ctrl=100`, `Fn=101`, `Left Windows=103`, `Left Alt=104`;
- `Menu/WinLock=109`, `Right Alt=111`, `Right Ctrl=112`;
- `Up=114`, `Left=133`, `Down=134`, `Right=135`.

The observed `Left Windows=103` is intentionally retained even though the CABC
reference uses logical ID102; the BABC photographs are the governing evidence.
Space remained dark in all three frames, and the operator subsequently confirmed
that it has no independent LED. Combined with the earlier tuple, all 84 illuminated
keyboard zones are mapped; Space intentionally remains `None`. No additional
hardware report was required for this decode.

Focused LED/helper regressions passed 17/17. The complete required no-write
suite passed 577/577 in 36.244 seconds. This validates the integrated metadata
and guards, not a general production keyboard transport.

## Separately approved 136-color frame

The operator explicitly approved `phê duyệt thử 136 màu cho ID 0–135 và phục
hồi cyan`. The exact command `test-babc-unique-0-135-15s-cyan-final` assigns
one deterministic RGB value to each ID0–135, holds the frame for15 seconds,
and then attempts cyan for the same range once. The colors are the136-step HSV
wheel at hue `(ID + 0.5) / 136`, full saturation/value, rounded to8-bit RGB.
All136 tuples are unique and none equals cyan. There is no arbitrary input,
retry, save, startup, firmware, or flash path.

The fixed color frame and fixed cyan frame each contain16 API-v5 feature
reports, for32 total. Focused helper tests passed9/9 and the full required
no-write suite passed577/577 in36.442 seconds. Installation created backup
`/var/backups/awcc-keyboard-led-helper.zoT0Lc`; source and installed hashes
matched, and fresh installed preflight returned `hardware_writes=false`.

The command ran exactly once. The color frame returned16/16 host
acknowledgements and the cyan frame returned16/16; every acknowledgement had
`ioctl_return=64`. The process exited0 with empty error and
`final_cyan_sent=true`. Post-run passive inventory was unchanged and the
three-minute kernel query returned no matching warning. Host acknowledgements
do not verify visible colors or recovery; the operator photograph is the
remaining visual evidence.

## Explicit no-recovery repeat

After being told that a partial or complete frame could remain until another
write or controller reset, the operator explicitly approved `phê duyệt chạy
một frame 136 màu không tự phục hồi`. The new exact token
`test-babc-unique-0-135-no-recovery` reuses `UNIQUE_FRAME` but sends it exactly
once. It has no hold/sleep, cyan call, retry, save, startup, firmware, flash,
or arbitrary argument path. Its result explicitly reports
`recovery_requested=false` and `final_cyan_sent=false`.

Focused helper tests passed10/10, including success and simulated frame-failure
checks that `set_frame` is called once only. The complete no-write suite passed
578/578 in36.169 seconds. Installation created backup
`/var/backups/awcc-keyboard-led-helper.CjviPn`; source/installed hashes matched
and fresh preflight issued no write.

The command ran exactly once. Its only frame returned16/16 host
acknowledgements, all `ioctl_return=64`, with exit0 and empty error. No
subsequent report was sent. Passive inventory was unchanged and the
three-minute kernel query returned no matching warning. Colors were
intentionally left active for photography; host ACKs do not validate their
visible appearance.

## 136-color photograph decode and visual verification — 2026-10-30

The operator provided the photograph of the keyboard holding the 136-color
HSV frame (`research/results/keyboard-led-unique-136-2026-10-30.png`, SHA-256
`5b10e795751fa6ab6c7b311ddd97144dcdeea32747f21ef1bbbd75be9c4e178d`).

Visual inspection confirms that all 84 illuminated physical keys match their
assigned unique HSV wheel color according to their BABC ID:
- Function row: `Esc=0` (Red), `F1–F5=1–5` (Red to Red-Orange), `F6–End=6–14`
  (Orange to Yellow-Orange), `Del=15` (Yellow).
- Media column: `Mic=19`, `Vol+=16`, `Vol−=18`, `Mute=17` all display the expected
  warm Yellow palette (IDs 16–19).
- Number row: `` `=20`` and `1–4=21–24` (Electric Yellow/Chartreuse),
  `5–Backspace=25–34` (transitioning to bright Lime Green).
- Q row: `Tab=40` (Pure Green), `Q–P=42–50` (Green), `[–\=51–55` (Spring Green / Teal).
- A row: `Caps=60` and `A–Enter=62–74` (Aqua / Cyan / Sky Blue).
- Z row: `Left Shift=80` (Sky Blue), `Z–/=83–92` and `Right Shift=94` (Royal Blue to Deep Blue).
- Bottom row modifiers and Up arrow:
  - `Left Ctrl=100`, `Fn=101`, `Left Windows=103`, `Left Alt=104` (Violet / Indigo);
  - `Space` has no independent LED and remains dark as expected;
  - `Right Alt=111`, `Menu/WinLock=109`, `Right Ctrl=112` (Magenta / Violet);
  - `Up=114` (distinct Rose / Magenta / Pink, visually contrasting with surrounding blue keys).
- Navigation arrows: `Left=133`, `Down=134`, `Right=135` display Crimson / Pure Red,
  completing the 360-degree HSV cycle back to `Esc=0`.

Summary: `research/results/keyboard-led-unique-136-2026-10-30-summary.json`. All 84
illuminated keys are visually verified as functioning and correctly mapped. No further
hardware report or write was sent.
