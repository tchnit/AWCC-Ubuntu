# Max Speed one-shot — installed, 2026-10-28

Latest UI follow-up:all BOOST colors/effects now use settings accent tokens,
not fixed gold/purple. Both visible notes below the button removed;disabled
reason retained in tooltip/accessibility description. One-shot behavior,
keyboard access and reduced-motion handling unchanged. Full504 tests passed,
21.987s;6 installed UI tests passed,2.665s,no failures/errors/skips. Backup:
/home/merlin/.local/share/awcc-nitro-accent-backup.gKjUknjS. User-only desktop
updated/reopened PID104596,root manifest unchanged,no fan command. Evidence:
research/results/nitro-accent-2026-10-28-*.

## Nitro visual refresh

Later UI-only request:round centered BOOST/MAX SPEED button immediately below
the four fan gauges,before fan history. Native GTK aspect frame preserves a
square/circle at narrow widths. Warm orange/gold halo,purple core,lightning,
hover/press feedback and2.4s CSS pulse;no new Python timer or command loop.
Pulse is removed when app/system animations are disabled,button unavailable
or request busy. Visible one-shot caption and accessible label retain exact
meaning;visual effects never claim achieved/sustained RPM. Keyboard focus
outline retained. Existing helper/client protocol and commands unchanged.

Added3 UI regressions:position/round geometry/focus,motion settings/busy and
CSS parsing. Full source suite502 passed,0 failures/errors/skips,21.693s.
Inspected dark980px and light480px/150% text fixture renders:
research/results/nitro-boost-2026-10-28-{dark,light-narrow}/ui-dashboard-status.png.
Desktop backup:/home/merlin/.local/share/awcc-nitro-backup.6zsF8Uak.
Only ui.py differed from installed package before the user-only update;
old/new root helper/policy SHA256 manifest unchanged. No hardware command.
Final installed suite502 passed,0 failures/errors/skips,22.688s (earlier
installed run also502 passed,22.738s). UI fixtures now mock MaxSpeedClient by
default so visual/test windows cannot invoke the real helper. User-only
desktop updated and reopened PID98108;root helpers/policies unchanged.

## Deployment follow-up

Operator separately approved installation;PolicyKit authenticated. Installed
only the new root core/wrapper/action with the prepared installer,then rebuilt
the user-only desktop offline. No helper invocation or real fan write.
Root backup:/var/backups/awcc-max-speed.2ZZP43 (first installation,no prior
target files). Full previous desktop/entry and old-root SHA256 manifest:
/home/merlin/.local/share/awcc-max-speed-backup.PiqUDrJz.

New core/policy root0644,wrapper root0755;source/installed application modules
match. Old root module/wrapper/policy manifest verifies unchanged;fan payload
stilla30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048.
Production record remains absent. pkaction recognizes the dedicated action and
auth_admin_keep active policy;no password-free rule added.

Installed full no-write suite499 passed,0 failures/errors/skips,22.132s.
Installed UI fixture smoke confirms button enabled without clicking it or
invoking the helper. Normal desktop reopened PID73228,empty error log.
Evidence:research/results/max-speed-once-2026-10-28-{install-root.log,
install-desktop.log,installed-tests.log,installed-ui-smoke.log}.
Hardware effect/sustained RPM remain unverified,as requested. Preparation
and approval-pending wording below records the earlier implementation phase.

## Operator-approved scope

User accepted a fixed `dell_smm` highest-state request once per fan for
immediate cooling,not a persistent manual controller. No Custom entry,
repeated commands,post-write RPM/temperature verification,automatic retry or
restoration loop. Firmware may override the request. A write acknowledgement
is not evidence of achieved/sustained maximum RPM.

The button is centered below the four fan gauges,independent of advanced
Custom controls. Existing normal read-only dashboard polling continues;the button
and its completion callback do not request an extra hardware snapshot.

## Fixed privileged operation

New isolated root module:`src/awcc_linux/max_speed.py`.
Wrapper:`data/awcc-max-speed-helper` → `/usr/libexec/awcc-max-speed-helper`.
CLI accepts ONLY `max-once`,root only;no value,channel,path or shell arguments.
Uses the same singleton lock as profile/fan sessions. Under the lock,checks
x17 R1,BIOS1.27.0,kernel7.0.0-38,stock SMM srcversion597467C636F648DDB75F4DC,
one provider bound to that module,exact four-channel topology and all enables2.
Opens all four PWM nodes without following leaf symlinks before any write.

Writes the literal `255\n` once to each pwm1–4,in order. This is SMM PWM ABI,
NOT AWCC raw/boost255 and NOT255% RPM. Reviewed retained driver source maps
the PWM request to its highest discrete state. This does not establish actual
fan speed or exclusive ownership. No enable/profile/global-SMM setter exists
in the new helper. Preflight auto2 is not a post-write guarantee of auto state.

Errors stop the remaining writes and report the acknowledged prefix of
channels. A failing/short write may have had an effect;there is no rollback,
retry or assertion that untouched/failed channels reached any measured state.
A fixed10s forward deadline prevents later writes after a stall;it cannot
interrupt or recover a stuck in-kernel call. Client waits for completion after
its15s notice,stays busy and never kills the privileged writer. Closing the
app drops UI callbacks,not the already-started helper. No background controller
or heartbeat loop. Shared lock does not govern uncooperative external tools.

New client validates root protection,wrapper bytes and installed/local module
identity before launch;validates the operation,value,channel prefix,boolean,
error and exit code in the final JSON acknowledgement. Success text says only
the request was sent and BIOS may change speed again. UI blocks concurrent
profile/session/one-shot actions;root shared lock is the actual serialization.

## Deployment boundary

Separate PolicyKit action:
`io.github.awcclinux.ControlCenter.max-speed-once`,fixed helper path,
auth_admin_keep for active user,auth_admin otherwise. No new password-free
rule,sudoers entry,service,driver,certificate or opt-in. Existing Custom/session
production gate stays closed. This narrowly authorized fixed-high-state route
does not expose general PWM values or relax existing fan-session guards.

Prepared `tools/install-max-speed-helper.sh` requires separately approved root
execution. Validates protected existing directories/dependencies and exact
shared lock module,backs up any old three target files,installs ONLY new core,
wrapper and policy. Does not run the helper or touch existing helper modules.
Then use existing user-only desktop installer after backing up the current
application. No installation/hardware command has occurred in this phase.

## Verification and limits

Focused fixture tests cover four literal writes/no post-read,identity/topology/
auto rejection,open-last-channel failure,partial failure/no retry,no symlink
write,shared-lock conflict/ownership,expiry,CLI/root confirmation,JSON ack
validation,timeout/GUI exit without kill,root payload protection,and UI
explicit click/no Custom/no extra read/busy/stale states. Packaging checks
wrapper/policy and installer syntax/scope. All use fake sysfs/subprocesses,
never real fan writes. Final full suite499 passed,0 failures/errors/skips,
21.215s with G_DEBUG=fatal-criticals. Earlier full run498 passed,21.226s,
before the installer-scope regression was added. No failures/skips in either.
Logs:research/results/max-speed-once-2026-10-28-tests.log and
research/results/max-speed-once-2026-10-28-final-tests.log.

Rendered Fans page at480×840 with the no-write fixture;button and reason fit.
Screenshot:research/results/max-speed-once-2026-10-28-ui/ui-dashboard-status.png.
The screenshot correctly shows unavailable helper before installation.
Original root fan payload remainsa30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048.

No end-to-end hardware validation of this new endpoint,no guaranteed cooling
latency or sustained maximum RPM. Root installation still needs approval;
real writes occur only when the operator explicitly presses the installed
button. Do not claim a software test or installer enables production/manual
fan control. Firmware/SMM may still reject or stall even a highest-state call.
