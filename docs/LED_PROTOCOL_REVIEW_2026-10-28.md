# LED protocol review — offline only, 2026-10-28

## Result and limits

Passive inventory still finds the same187c:0550 chassis and0d62:babc keyboard,
with unchanged cached-descriptor hashes. No HID node opened,no vendor command,
installer,helper,PolicyKit/udev change or real LED write. This review produces
a packet encoder for offline tests only,not an operational controller.

## Pinned primary sources

AlienFX-Tools commit `8171ac38b97400fd433c09090638af6d87c6fdcb`:

- [Commands and report IDs](https://github.com/T-Troll/alienfx-tools/blob/8171ac38b97400fd433c09090638af6d87c6fdcb/AlienFX-SDK/AlienFX_SDK/alienfx-controls.h#L45).
- [Transport/reset/update/color/state code](https://github.com/T-Troll/alienfx-tools/blob/8171ac38b97400fd433c09090638af6d87c6fdcb/AlienFX-SDK/AlienFX_SDK/AlienFX_SDK.cpp#L94).
- [Device mapping CSV](https://github.com/T-Troll/alienfx-tools/blob/8171ac38b97400fd433c09090638af6d87c6fdcb/alienfx-gui/Mappings/devices.csv#L364).

OpenRGB commit `aac7e5511439e020ddae88e78bd400c71b8d4a9c`:

- [Direct color encoder](https://github.com/CalcProgrammer1/OpenRGB/blob/aac7e5511439e020ddae88e78bd400c71b8d4a9c/Controllers/AlienwareController/AlienwareController.cpp#L553).
- [Animation/control constants](https://github.com/CalcProgrammer1/OpenRGB/blob/aac7e5511439e020ddae88e78bd400c71b8d4a9c/Controllers/AlienwareController/AlienwareController.h#L60).
- [Persistent save path](https://github.com/CalcProgrammer1/OpenRGB/blob/aac7e5511439e020ddae88e78bd400c71b8d4a9c/Controllers/AlienwareController/AlienwareController.cpp#L909).

## Chassis candidate protocol

Both encoders agree on the34-byte host buffer for a single direct color:

| Byte | Meaning |
| --- | --- |
| 0 | zero report-ID prefix |
| 1–2 | `03 27`,direct color command |
| 3–5 | R,G,B |
| 6–7 | zone count,`00 01` for this draft |
| 8 | candidate zone ID |
| 9–33 | zero padding |

This buffer convention must not be confused with a33-byte descriptor payload.
OpenRGB checks a device response as well;successful host write alone cannot
prove color or correct target. Its default animation slot0061 uses an EEPROM
save route. Non-saved slotffff and finish/play are distinct from finish/save,
default/startup operations. The SDK's Reset path includes control operations,
not an assured return to the operator's original design.

Conservative classification: direct color and non-saved playback are candidates
for temporary changes,NOT a proven persistence guarantee on this firmware.
Save/default/startup/erase,power-state animation and global reset must be
excluded from a first color trial. A complete initialization sequence might
still alter other zones;not yet approved or implemented.

## Keyboard candidate protocol and mapping gap

SDK APIv5 uses feature reports with IDcc,64-byte host buffer. The per-key block
contains index+1 followed byRGB. Reset,color staging,loop and update are separate
operations. In particular,GetDeviceStatus sends a status request before GET
FEATURE;it is not passive cached-data reading. These observations identify a
candidate protocol family,not a verified BABC transport or key map.

Parsed every Darfon3426 entry in the pinned mapping CSV:there is no exact
PID47804 (`babc`) entry. The x17 R1 keyboard entry is51900 (`cabc`). Therefore
an exact BABC map remains unresolved after this search;this is not a claim that
no such map exists elsewhere. Do not translate UI row/column IDs directly into
firmware indices. Reference labels for media keys may also differ by variant.

## Offline artifact and verification boundary

`research/led_packet_draft.py` builds only the single direct-color packet.
It has no transport,CLI,device path,reset/save command or UI integration.
Candidates are lidID1 and RingIDs10–19 from the existing unverified source map;
power0,touchpad2–9 and unknown IDs are rejected. RGB validates three integer
bytes without coercion,bool acceptance or wraparound. No keyboard packet is
implemented while its mapping is unresolved.

Four tests cover golden packet bytes,all candidate IDs/edge colors,forbidden
zones and malformed inputs;file/process-open tripwires cover generation.
These establish software formatting only,not hardware correctness.

Full suite:527 passed in31.757s,0 failures/errors/skips. Four focused packet
tests passed separately. Log:`research/results/led-protocol-tests.log`.

## Proposed next implementation (not installed)

Keep lighting separate from fan/profile helpers. A future transport must
rediscover and pin DMI/VID/PID/interface/cached descriptor,hold its own singleton,
reject competing lighting controllers,and enforce bounded work. It must expose
semantic fixed operations,never arbitrary reports/paths/commands. Do not detach
the keyboard driver or alter keyboard input interfaces.

Before any separately authorized trial,resolve the readback/recovery limitation:
reviewed status functions do not provide a complete RGB/effect baseline. A known
fallback color is NOT exact restoration. If testing with an explicitly accepted
fallback later,the initial target should be a single non-power chassis zone,
not keyboard,nor all Stadium channels. No user permission or safety gate is
inferred from this offline research.
