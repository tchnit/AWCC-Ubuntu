# AlienFX passive discovery — 2026-10-28

## Verified on this machine

Alienware x17 R1,BIOS1.27.0,kernel7.0.0-38-generic. No USB protocol probe,
feature GET/SET,device-node open,LED write,permission change,installer or helper
invocation. Used lsusb,sysfs uevents and kernel-cached report descriptors.

| Device | Current node (not stable) | Kernel name | Cached descriptor |
| --- | --- | --- | --- |
| `187c:0550` | `/dev/hidraw2` | Alienware AW-ELC | 25 bytes |
| `0d62:babc` | `/dev/hidraw6` | DELL Technologies Keyboard | 154 bytes |

Both device nodes were root:root0600. This is current permission information,
not a reason to chmod/chown them. Node numbers must be rediscovered,not pinned.
Descriptor hashes from `python3 -B tools/check-led-devices.py`:

- AW-ELC: `820072bd2329c68c6bb5c3c07272778a63fb8f0c999bcf4cb355e7167eb6c1b1`
- Keyboard: `b552e49c3a7ed64aba7c2f1889a2563b17bf80ad270430ad4d5954237c9bb24f`

AW-ELC descriptor advertises vendor-page input/output data33 bytes,without an
explicit report ID. Keyboard descriptor includes vendor feature report0xcc,
63 data bytes,as well as0x5a and standard keyboard/consumer collections.
Neither descriptor discloses physical Stadium positions or current LED colors.
No AlienFX RGB class LED is currently visible under `/sys/class/leds`;keyboard
lock indicators and network indicators are not RGB controllers.

## Source-backed candidates, NOT validated mapping

Inspected upstream AlienFX-Tools commit
`8171ac38b97400fd433c09090638af6d87c6fdcb` without executing its binaries.

- [SDK identification logic](https://github.com/T-Troll/alienfx-tools/blob/8171ac38b97400fd433c09090638af6d87c6fdcb/AlienFX-SDK/AlienFX_SDK/AlienFX_SDK.cpp#L195):
  HID output size34 for Alienware is classified APIv4;Darfon feature usage0xcc
  is classified APIv5. Cached descriptors are consistent with these candidates,
  accounting for report-ID byte conventions;no live protocol handshake was made.
- [x17 R1 mapping](https://github.com/T-Troll/alienfx-tools/blob/8171ac38b97400fd433c09090638af6d87c6fdcb/alienfx-gui/Mappings/devices.csv#L364):
  chassis187c:0550 lists Power Button ID0,AlienHead ID1,and Ring1–Ring10 IDs10–19.
  It also includes optional touchpad entries2–9,which must not be offered on
  this operator's non-RGB-touchpad configuration.
- That mapping's keyboard is decimalVID3426/PID51900 (`0d62:cabc`),NOT the
  observed `0d62:babc`. Do not copy its key IDs as verified for this keyboard.
  Device IDs are also reused across different Alienware models;VID/PID alone
  cannot validate zone count or model-specific map.

Mapping CSV SHA256:
`ccb34ba48866c87128033c2c154f192f3fb9484c4354f76c195de2e91539cf07`.
Upstream definitions give ten candidate Stadium channels,not a claim that all
ten work or have the reported physical order on this machine. Existing twelve
illustrative UI segments and versioned drafts are intentionally unchanged.

Local retained Ubuntu driver source (`research/sources/ubuntu-hwe-7.0/alienware/
alienware-wmi-wmax.c`,wmax_wmi_probe) branches between AWCC hwmon setup and old
AlienFX setup. The unknown-machine two-zone quirk is not evidence for two real
x17 lighting zones. Prefer investigating the independently enumerated USB HID
devices rather than treating thermal WMI as the lighting protocol.

## Added reusable read-only inventory

`src/awcc_linux/led_devices.py` reads only sysfs,filters exact known USB IDs,
reports cached-descriptor hashes and always labels mapping unverified. It never
opens `/dev`,runs probes,or grants write capability. `tools/check-led-devices.py`
prints JSON. Missing class/disappearing nodes/unreadable or oversized descriptors
are explicit errors;missing descriptor does not hide an enumerated identity.
No automated UI polling or controller integration was added.

Validation:4 focused inventory tests passed;full523-test no-write suite passed
in31.807s,0 failures/errors/skips. Real passive inventory returned both devices
and zero errors. Logs:`research/results/led-discovery-tests.log`;JSON evidence:
`research/results/led-discovery-2026-10-28.json`. Tests are not hardware-write
validation. Existing GTK deprecation warnings remain.

## Next boundary

Offline protocol review and candidate-only packet encoder are now recorded in
[follow-up](LED_PROTOCOL_REVIEW_2026-10-28.md). Exact BABC mapping and complete
baseline recovery remain unresolved;no real color trial has been performed.

1. Review exact packet formats and volatile-versus-persistent commands offline;
   identify keyboard BABC mapping,including current UI/media-label differences.
2. Design a narrowly scoped LED transport/helper;do not add permission to a
   general interpreter or expose arbitrary HID reports.
3. Separately approve a bounded single-zone volatile color test with recorded
   baseline,restoration method and observation. Reading a baseline may itself
   require protocol commands;cached descriptors do not supply it. Do not promise
   exact rollback before proving the controller can provide/restore that state.
4. Verify actual zones/positions before migrating the UI and saved draft schema.

No production fan gate,PolicyKit rule or existing root helper was changed.
