# Static review of the supplied LightFX.dll — 2026-10-29

Scope: offline inspection of `research/lightfx-windows/LightFX.dll` with
`file`, `sha256sum`, `strings`, and `objdump`. The DLL was not executed or
installed. No HID device was opened and no hardware setting was changed.

## Identity

- PE32+ x86-64 Windows DLL, 181,248 bytes; SHA-256
  `aaa93006ea8e1665d6f1e36d16252067b0ec3af5a750b9ede55905b93cbc769c`.
- Its version resource identifies it as **LightFX emulator**, product
  **AlienFX Tools**, version **9.1.0.1**. It is not established to be Dell's
  original LightFX.dll.
- It exports 19 `LFX_*` functions, including `LFX_Initialize`,
  `LFX_SetLightColor`, `LFX_Update`, `LFX_Reset`, and `LFX_GetLightColor`.
  Imports include HID/SetupAPI operations and Win32 registry calls. It is
  therefore not just a forwarding DLL; it contains a HID implementation.

## Decoded chassis API-v4 path

Addresses below are virtual addresses with image base `0x180000000` (subtract
that base for an RVA). These are observations from this exact binary, not a
claim that the x17 R1 firmware accepts every command.

1. The common packet builder at `0x1800042a4` initializes a buffer to the
   device's output-report length, copies a length-prefixed command and its
   payload, then sets byte 0 to the report ID indexed by API version. For
   version 4, the lookup at `0x180027560` yields report ID `00`.
2. The steady-color version-4 branch at `0x1800056fb` assembles RGB, zone
   count `00 01`, and the requested zone ID. It passes command constant
   `02 03 27` at `0x18002750c` to the packet builder. The resulting 34-byte
   host buffer has the form
   `00 03 27 RR GG BB 00 01 ZZ 00 ... 00`.
   This matches the current Linux helper's direct-color packet format.
3. The version-4 send branch at `0x180004471` calls imported
   `HidD_SetOutputReport` (IAT `0x18001f050`), i.e. an output report through
   the Windows HID control path. The Linux helper has already tried both
   `write()` and `HIDIOCSOUTPUT(34)` for this direct packet; the latter is the
   corresponding control-output route. Both host calls succeeded but the
   operator saw no LED change (see `LED_HELPER_TRIAL_2026-10-28.md`).
4. Sending a color is not the whole DLL flow. The worker at `0x180001338`
   handles queued actions and calls `0x180004eb4`, which may first initialize
   controller state (`0x180004a28`), constructs/sends colors, then calls
   `0x180004c30` to complete an update. The exact effects of the associated
   control commands on this machine remain unverified. Their use cannot be
   inferred from a successful host write alone.
5. The version-4 status path at `0x1800067ed` calls imported
   `HidD_GetInputReport` (IAT `0x18001f068`) and, on success, returns byte 2
   of that report. `0x180006840` checks for status `0x10`, retrying with
   10-ms sleeps up to 100 times for some protocol branches. The Linux helper
   only polls interrupt-IN; it does not request this control input report.
   An empty interrupt-IN read therefore does **not** establish that the
   controller returned no status.

The exported `LFX_Update` at `0x180001fa0` enqueues work via `0x1800017a0`
and returns; it is not itself a synchronous proof of visible LED state.
`LFX_GetLightColor` at `0x1800022fc` writes zero to the output color pointer
after validation and does not read hardware, so this DLL does not provide a
reliable original RGB/effect baseline through that function.

## Implication and boundary

The direct packet bytes and control-output transport are supported by this
binary, so repeating those two trials unchanged has little diagnostic value.
The unresolved factors are controller session state, control-report status,
zone mapping, and the actual active lighting program. This binary alone does
not prove which one caused the failed visual trials. Reset/new/finish/play
operations could replace existing lighting state; they must not be silently
added to the installed helper without a separately reviewed trial and an
explicitly accepted recovery limitation. No keyboard mapping or production
LED-control capability has been established here.
