# AI handoff: AlienFX LED state — 2026-10-30

This is the canonical short handoff for the next AI session. Treat dated phase
reports as historical evidence; recheck the live machine read-only before any
new hardware action.

## Scope and evidence labels

- `VISUAL_VERIFIED`: the operator observed the physical lighting result.
- `TRANSPORT_ONLY`: the host/controller acknowledged reports; this does not
  prove the visible color or effect.
- `STATIC_ONLY`: inferred from code, DLLs, or offline packet tests and not
  demonstrated on this machine.

## Last verified machine identity

- Model: Alienware x17 R1; BIOS `1.27.0`; kernel `7.0.0-38-generic`.
- Chassis controller: internal interface `3-4:1.0`; descriptor remained equal
  to pinned SHA-256
  `820072bd2329c68c6bb5c3c07272778a63fb8f0c999bcf4cb355e7167eb6c1b1`
  after the native-effect trial.
- Keyboard controller: USB `0d62:babc`; the BABC mapping below is specific to
  this photographed machine and must not be replaced with the CABC reference.

These values were checked before the approved trials. They are not permission
to skip a fresh identity, descriptor, lock, and competing-handle preflight.

## Hardware facts

### Keyboard — `VISUAL_VERIFIED`

- 84 independently illuminated BABC zones are photo-mapped.
- Row IDs in physical left-to-right order:
  - `0..15`
  - `20..32, 34, 19`
  - `40, 42..53, 55, 16`
  - `60, 62..72, 74, 18`
  - `80, 83..92, 94, 114, 17`
  - `100, 101, 103, 104, null, 111, 109, 112, 133, 134, 135`
- The `null` entry is Space: the operator confirmed it has no independent LED.
- Left Windows is BABC ID `103`; CABC ID `102` is not valid for this machine.
- Canonical code: `src/awcc_linux/led_page.py::BABC_KEY_IDS`.
- Photo evidence:
  `research/results/keyboard-led-unique-136-2026-10-30.png`, SHA-256
  `5b10e795751fa6ab6c7b311ddd97144dcdeea32747f21ef1bbbd75be9c4e178d`.

### Chassis zones

- Logo is zone ID `1`.
- Stadium is IDs `10..19`; the clockwise physical layout is in
  `src/awcc_linux/led_page.py::STADIUM_LAYOUT`.
- Stadium per-ID colors/order were visually verified in the earlier bounded
  palette trial. Do not infer untested chassis IDs from this.

### Native logo Morph — `VISUAL_VERIFIED`

The operator visually confirmed logo ID `1` changing red ↔ blue after exactly
one approved volatile API-v4 trial. The fixed program was:

- remove volatile slot `ffff`;
- create volatile slot `ffff`;
- select logo ID `1`, loop flag `1`;
- add two Morph actions: type `02`, phase `07`, opcode `cf`, tempo `64`, RGB
  red then blue;
- finish/play slot `ffff`.

The helper returned exit `0`, `ack_count=5`, empty error,
`recovery_requested=false`, and `persistence_requested=false`. The ACKs are
`TRANSPORT_ONLY`; the operator observation is the visual proof. No second
report or recovery frame was sent. The effect is volatile and may stop or be
replaced after another lighting write or controller reset.

Exact offline bytes: `research/led_packet_draft.py::volatile_logo_morph_packets`.
Fixed helper token: `test-api4-logo-red-blue-morph-no-recovery` in
`src/awcc_linux/led_helper.py`. Detailed evidence:
`docs/LED_NATIVE_EFFECT_REVIEW_2026-10-30.md`.

## Installed/source state at handoff

- `src/awcc_linux/led_helper.py` and the installed root module matched SHA-256
  `80f83615c9a04b0a24b8404dfadb0a5b792b41b5cc5d8ab521a3a96fc15a0a4b`.
- `src/awcc_linux/keyboard_led_helper.py` and its installed root module matched
  SHA-256
  `b98b4ebadebcaa3058d68966798e3f721feff761fc321a34c7ad365d56e68c4c`.
- Chassis helper backup from the Morph install:
  `/var/backups/awcc-led-helper.ZHhlQ3`.
- `awcc-led-gui.service` was active at this handoff check.
- Last complete no-write suite before the Morph install: `592/592` passed in
  `48.356s`. Focused native-effect packet/helper tests: `35/35` passed.

## Safety and authorization boundary

- Previous approvals covered only the exact completed trials. They do not
  authorize another report, another zone, persistence, firmware/flash access,
  startup/default changes, retries, or continuous streaming.
- Dynamic effects in the GTK page remain preview-only. `Gửi 1 frame` sends one
  sampled frame only; it does not stream the 30 FPS preview.
- Keep the fan-control production gate closed. LED evidence is not fan safety
  validation.
- A new real write requires a fresh passive preflight, an exact report count
  and recovery/state-impact explanation, then explicit operator approval.
- Never treat unit tests, builds, helper ACKs, or unchanged descriptors as
  visible-effect proof.

## Still unverified

- Native effect opcodes other than the tested Morph action.
- Native Morph on Stadium, keyboard, power button, or any zone other than logo
  ID `1`.
- Exact wall-clock Morph period for phase `07` / tempo `64`.
- Persistence across reboot/controller reset; no persistence command was sent.
- Safe behavior of arbitrary action chains, effect parameters, or additional
  IDs.

## Read order for the next AI

1. `AGENTS.md`
2. `README.md`, `PROJECT_STATUS.md`, `docs/ARCHITECTURE.md`
3. This file
4. `docs/LED_NATIVE_EFFECT_REVIEW_2026-10-30.md`
5. `docs/KEYBOARD_LED_PHOTO_MAPPING_2026-10-29.md`
6. Relevant source and tests named above

