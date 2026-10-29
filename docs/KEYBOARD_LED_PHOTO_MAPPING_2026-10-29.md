# BABC keyboard photo-mapping trial — prepared, not installed or run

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

Nine focused mock tests and the complete 570-test no-write suite pass. The
helper is not installed and no BABC feature report has been sent. Installation
and the 52-report trial require explicit approval after review of this exact
sequence.
