# Fixed lid LED trial helper — 2026-10-28

User requested helper installation and a real LED write. Helper installation
completed after PolicyKit authentication. Backup:
`/var/backups/awcc-led-helper.Dt6hog`. The operator explicitly accepted the
cyan3s→violet fallback, and the fixed lid trial ran once. Exact old RGB/effect
state cannot currently be read or restored;violet may remain.

## Scope

- New module `src/awcc_linux/led_helper.py`,isolated wrapper
  `data/awcc-led-helper` and dedicated LedControl PolicyKit action.
- Only `check` and `test-lid-cyan-3s-violet-fallback` commands. No raw packets,
  user colors/paths/channels,keyboard,power button or Stadium iteration.
- Trial sends candidate lidID1 cyanRGB(32,96,128),waits3s,then attempts violet
  RGB(96,64,128). Host write acknowledgement is NOT physical color verification.
- No initialization/control/reset/save/default/startup/erase command. If a
  direct packet is ineffective,do not silently add broader control operations.

## Checks and recovery limitations

Pins exact x17 R1/BIOS1.27.0/kernel7.0.0-38-generic,chassisVID/PID,cached
descriptor hash and reviewed internal USB interface3-4:1.0. Rediscovery must
find exactly one match. Open uses O_NOFOLLOW/CLOEXEC/NONBLOCK;fstat device
number and cached HIDIOCGRAWINFO must match. Neither read opens keyboard HID.

Root-only no-symlink singleton lock is separate from fan/profile control.
Other open handles to the chassis cause refusal;permission/scan-timeout errors
fail closed. This is not exclusion against a noncooperating controller opening
the device after the scan. No software can guarantee a10s overall bound on a
stuck in-kernel USB operation;preflight deadline gates the first write and the
privileged process must not be killed while attempting fallback.

After any initial write attempt,including partial/error cases,the helper tries
the fixed fallback once. No retry of the initial color. SIGINT/TERM/HUP during
the main trial trigger fallback;signals are ignored during fallback. Lost log
output does not prevent fallback. Disconnect,USB errors,SIGKILL,power loss or
kernel stalls can still prevent it. No full-state recovery guarantee is made.
Input reports,if already queued,are logged as raw hex only;no ACK semantics or
physical color is inferred. Violet may remain after the trial.

## Installation boundary

`tools/install-led-helper.sh` backs up its three exact targets under
`/var/backups/awcc-led-helper.*`;numbered0/1/2.previous or.absent identify the
prior module/wrapper/policy. Installation failure rolls these targets back.
It does not invoke the helper,change udev,detach drivers,modify root fan/profile
modules or install a password-free rule. Existing user exemption does not
automatically include this new LED action. UI remains preview-only and the
manual fan production gate remains closed.

Installed hashes match the reviewed source;module/policy root:root0644 and
wrapper root:root0755. PolicyKit recognizes the dedicated action. Original root
fan/profile manifest passes unchanged;production certificate remains absent.
Ten targeted tests against the installed helper passed in0.010s with no hardware
writes. Preflight `pkexec /usr/libexec/awcc-led-helper check` completed exit0
after authorization,reporting `led-preflight`,hardware_writes=false and
mapping_verified=false. This command opens only the chassis for cached
identity/handle checks,not a color write.

## One authorized physical trial

At 23:04 local time on 2026-10-28,after explicit acceptance,the command
`pkexec /usr/libexec/awcc-led-helper test-lid-cyan-3s-violet-fallback`
completed with exit0. The helper reported one34-byte host write for cyan,
then after3s one34-byte host write for violet. Both `input_report_hex` fields
were empty;the result reported `fallback_sent=true`, `error=""`,
`color_verified=false` and `original_state_restored=false`. No reset,
initialization,persistent save,keyboard,power or Stadium write was requested.
The host acknowledgements establish that the kernel accepted the two writes;
they do not establish which physical LEDs changed or that violet persisted.
Operator reported no visible color change. This rules out a successful visible
lid effect for the interrupt-OUT trial;it does not distinguish transport,
controller state or zone-ID failure. Raw transcript:
`research/results/led-lid-trial-2026-10-28-run1.jsonl`.

## Control-endpoint follow-up — installed and run once

The current USB interface has a33-byte interrupt OUT endpoint,so Linux
`write()` used that path. The pinned AlienFX SDK sends APIv4 output reports
with Windows `HidD_SetOutputReport`,which uses the control endpoint. Linux
`HIDIOCSOUTPUT(34)` provides that transport. The SDK also calls Reset before
SetAction when its state is unset,so an uninitialized controller is another
possible explanation. Neither point proves the cause on this machine.

Source and installed helper now offer one additional exact command,
`test-lid-control-output-cyan-3s-violet-fallback`. It reuses the same
machine/device/competing-controller checks,one fixed candidate ID and colors,
3s dwell and fallback,then calls `HIDIOCSOUTPUT(34)` rather than `write()`.
It does not add Reset,play/save,keyboard or arbitrary packets. The helper was
backed up at `/var/backups/awcc-led-helper.jsZy1d` and installed;installed
module SHA256 `cb657ab5668c4d8220cb489937027696d199859ab2c94e07e43e0d2f294edfa6`
matches source. Three focused regressions were added;the full no-write suite
passed540/540 in32.104s,and all13 tests passed against installed module.

The single command completed exit0. The kernel ioctl returned34 for cyan and
34 for violet;both input reports were empty. Final result:
`transport=control-output`, `fallback_sent=true`, `error=""`,
`color_verified=false`, `original_state_restored=false`. The operator observed
no visible change in any LED region. Raw transcript:
`research/results/led-lid-trial-control-output-2026-10-28-run2.jsonl`.
Both direct-color trials therefore failed their visual objective,despite the
successful host calls. The cause remains unresolved:the controller could
require an active animation session,or the candidate lid ID could be wrong;
other controller state is also possible.

The AlienFX SDK calls Reset before its APIv4 SetAction when no set is active;
Reset performs control `remove` then `new`,and UpdateColors performs
`finish/play`. OpenRGB likewise wraps its mode path in `new` and `finish/play`.
Those are broader state changes than a direct-color packet:they can replace the
active lighting program and affect other zones. They are not a safe automatic
fallback with the current unknown RGB/effect baseline. Do not send these
commands or try another zone ID until the existing physical LED state is
recorded and a bounded recovery plan is agreed. No new control command has
been added or executed in this follow-up.

References: [Linux hidraw output report API](https://docs.kernel.org/hid/hidraw.html),
[AlienFX SDK transport and SetAction](https://github.com/T-Troll/alienfx-tools/blob/8171ac38b97400fd433c09090638af6d87c6fdcb/AlienFX-SDK/AlienFX_SDK/AlienFX_SDK.cpp#L90).

## Validation

10 focused helper tests passed;full537-test no-write suite passed in32.434s,
0 failures/errors/skips. Shell syntax and policy XML validate. Tests cover fixed
packet/colors,wrong command/nonroot,wrong opened-device identity,competing
handle,lock busy,expired preflight,short write,fallback after failure/interruption,
broken logs,fallback failure and no-write check. They do not establish hardware
support. Existing GTK deprecated-API warnings remain.

Source module SHA256:cbb14ff8b591af884fbfb779dd2ab3827afc2b4fe9a59bab00ac8e14d68ff58e.
Preinstall root manifest:`research/results/led-helper-original-root-manifest.sha256`.
Test log:`research/results/led-helper-tests.log`.
