# Global SMM enable-only trial — 2026-10-28

## Result

Operator explicitly approved a temporary driver swap to test **31a3 ENABLE
only**, while already in BIOS-auto. Candidate loaded successfully and exposed
the expected single write-only `pwm1_enable` (0200), plus four PWM nodes.
One write of `2\n` returned **OSError(22, Invalid argument)**. No successful
write acknowledgement was recorded. The trial stopped immediately, exit1.
**No 30a3 disable, PWM speed or profile setter was issued.**

Candidate was removed and the exact backed-up stock module reloaded. Four
owner recovery samples and four independent post-exit samples confirmed:
AC1; PPD and platform Performance; all AWCC boosts0; all four stock enables2;
AWCC RPM5000/5000/3000/3000 (SMM5000/3000/5000/3000). Candidate absent,
stock srcversion597467C636F648DDB75F4DC. CPU/GPU maximum during the logged
trial/recovery46/43°C. No matching new kernel warning through post-exit query.
No watchdog firing, process termination, reboot or persistent installation.

This establishes a failed **31a3 call path**, not the exact firmware/register
failure mechanism. The reviewed driver can map an unchanged EAX or low16
0xffff response to EINVAL; without register logging the observed errno alone
does not distinguish these cases from a propagated lower-layer error.
It does NOT establish working global recovery. Do not send30a3 to investigate
takeover while its proposed reverse command is unverified/rejected.

## Harness and restoration

`research/smm_global_enable_probe.py` is a separate research tool, not an app
feature or installed helper. Exact root confirmation, running/payload/candidate
pins, AC/PPD/platform/source/RPM/thermal guards and global topology checks.
Only sysfs setter is the literal `2\n` to the validated global enable node.
Signed/stock module files, services, rules, pins, opt-in and production record
are not modified. Kernel module taint cannot be cleared by unloading; current
tainted value12353 was observed afterward. NVIDIA/force-option taints were
already logged this boot; no pre-trial numeric taint baseline was captured.
SecureBoot remained disabled, not changed by this work.

Shared hardware singleton is held across backup, swap, trial, restoration and
guardian exit. Separate transaction flock serializes owner/guardian. A fixed
45s deadline/parent loss fences forward work. Guardian waits for outstanding
module operations before restoring, never races or kills their owner. kmod
children inherit both locks. Recovery remains allowed after deadline, signal,
audit loss or observer loss. Original module is loaded from a private root
backup, not from a changed system configuration. Module probe readiness is
checked because WMI probing is asynchronous.

Userspace cannot guarantee recovery from a hung SMM/kernel call. Direct PPD
clients or external controllers do not honor this project's flock; competing
services were checked inactive and normal desktop was closed for the trial.
These are operational guards, not exclusive ownership over firmware or every
external process. No production or manual-control readiness claim follows.

## Evidence

Root backup: `/var/backups/awcc-enable31.s3fb7_09/`, contains stock/candidate
modules, reviewed script and reader source, audit and kmod command log.

Candidate SHA256:
`ccfe196e0896af09ca247415bfe09a962312fc9749eb3131c35094707698616c`.
Stock backup SHA256:
`a2f3575472dd4cf946eac19e392786e7345ace2d3fff2cecd0fa87f8051f6d9d`.
Probe SHA256 at execution:
`e4525fe5f1f23ce200177fbe4a7cbc0cbc87e3bade0d1127f56a6d25d1dcdbc9`.
Installed monitoring payload pinned unchanged:
`a30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048`.

Local evidence under `research/results/` (ignored, not shipped on Git):

- `smm-global-enable31-2026-10-28-run1-console.log`
- `smm-global-enable31-2026-10-28-run1-root-audit.jsonl`, byte-identical to console
- `smm-global-enable31-2026-10-28-run1-post-exit.jsonl`

Audit: one attempted31 write, zero completed write events; all four module
operations exited0; restored=true, test_error=OSError22, no guardian error.
Start epoch1793179271.3386724; failed write1793179273.7211647;
complete1793179278.7524576. Final recovery and failure are separate outcomes.

## Software tests

13 new no-hardware tests cover exact confirmation, expiry/fence, exact one-
enable sequence, forward failures, partial/idempotent restoration, foreign
modules/failed load, unreadable global mode, literal enable write, last-moment
expiry, separate flock ownership, slow/inherited child locks, guardian expiry/
owner loss, and logging failure. No production/backend code was changed.

Before hardware:476 passed,0 failures/errors/skips,20.701s.
First post-trial suite:476 run,475 passed,1 failed,0 errors/skips,20.080s.
Failure: existing GTK narrow/large-text keyboard-focus test, line956 of
`tests/test_ui_controls.py`; a PolicyKit dialog was open at the time.
That coincidence is not proof of the failure's cause. Isolated focus recheck:
1 passed,0 failures/errors/skips,0.612s. Final full rerun:476 passed,
0 failures/errors/skips,20.844s. No UI code/test changes or muted assertions.
Both full-suite passes and the intervening failure are retained as
`smm-global-enable31-2026-10-28-{pre-tests,post-tests-failed,final-tests}.log`;
isolated result is `smm-global-enable31-2026-10-28-ui-focus-recheck.log`.
The intermittent focus failure's cause remains unproven.

Normal desktop reopened PID782061 after independent baseline verification.
No research/helper/module-loader process remains. On-disk stock SHA256 still
matches the backup; production certificate absent. Raw post-trial kernel log
is `research/results/smm-global-enable31-2026-10-28-kernel.log`.

## Next step

Preserve this negative result alongside rejected34a3/35a3 and stock per-fan
auto observations. Investigate documented firmware/WMI semantics or add
logging to the exact call path offline before proposing more writes. No
disable retries, unknown-opcode scan, continuous hold or production unlock.
