# Enable31 logging trial — returned EAXffff, 2026-10-28

## Measured result

Operator separately authorized temporary logging-module load and one31a3
enable-only call,then stock restoration. No30a3 disable,PWM speed/profile
setter,production unlock or retry was authorized/performed in this trial.

One actual kernel diagnostic:

```text
transport=wmi input_eax=0x000031a3 input_ebx=0x00000000
output_eax=0x0000ffff output_ebx=0x00000000 status=0 unchanged=0 low16_ffff=1 duration_us=1673
```

The WMI backend returned0 (transport/parsing succeeded),with EAXffff.
The reviewed `dell_smm_call` then executes the low16ffff→EINVAL branch.
This is NOT an unchanged-EAX case,CLI timeout,UI disabled-button problem or
sysfs permission denial. The measured firmware-call duration was1.673ms.
It does not diagnose profile-transition stalls,which were not exercised here.

The precise failing boundary is now known:the SMM-over-WMI response carried
the sentinel that the driver treats as failure. Firmware's internal reason
remains unknown;do not claim this proves an unsupported opcode versus a
firmware policy/precondition,or that another interface must behave identically.
Do not bypass EINVAL or send30a3 when the reverse31a3 command is not working.

## Scope,identity and restoration

Harness now pins only `dell_smm_hwmon_x17r1_enable31_log`,srcversion
4C7B7DAA92160EA4B3AA887,SHA256
b167165e76d9b26b46d6f9c33926a3dade0960cbf381a91915d279359a3d88c0.
New exact confirmation:`--confirm-temporary-driver-enable31-logging-only`.
Old confirmation and arbitrary module-path arguments are rejected. Old
candidate presence prevents startup. No arbitrary-module option or loosened
hash check. Original candidate and prior evidence remain unchanged.

Shared singleton,transaction flock,inherited child locks,fixed45s deadline,
guardian,fence,AC/PPD/platform/source/RPM/temperature guards and the sole
literal enable2 write remain unchanged. Recovery allowed after deadline;
no kill-on-timeout for module operations or privileged owner. Closed ordinary
desktop only after checking no active helper. Competing services inactive.

Root backup:`/var/backups/awcc-enable31-log.hkor9vsg/`,contains stock/candidate,
script/reader sources,audit and command log. Script SHA256 at execution:
859e3ccb07ad2cbb6544b9f34714d678008eb9414050e7d9d59e9325d5983629.
Stock backup SHA256:
a2f3575472dd4cf946eac19e392786e7345ace2d3fff2cecd0fa87f8051f6d9d.

All four module operations exited0. Single enable2 attempt returnedOSError22,
zero write-finished events,trial exit1. Owner verified four stock-restored
samples;guardian did not fire. Four additional independent post-exit samples
confirmed stock driver,no candidate,AC1,Performance on PPD/platform,boost0,
all enables2 and AWCC5000/5000/3000/3000RPM (SMM5000/3000/5000/3000).
CPU/GPU maxima during owner trial/recovery51/48°C. No matching new kernel
warning found in the saved post-trial kernel log. No reboot,persistent driver
installation,rule/guard/production certificate change. Production stays closed.

## Evidence and software validation

Local evidence under `research/results/`:

- `smm-enable31-logging-2026-10-28-run1-console.log`
- `smm-enable31-logging-2026-10-28-run1-root-audit.jsonl` (byte-identical to console)
- `smm-enable31-logging-2026-10-28-run1-kernel.log`
- `smm-enable31-logging-2026-10-28-run1-post-exit.jsonl`
- `smm-enable31-logging-run1-pre-tests-2026-10-28.log`
- `smm-enable31-logging-run1-post-tests-2026-10-28.log`

Start epoch1793195480.0724306;one write-start1793195482.455103;
complete1793195487.4933205 with restored=true and test_error=OSError22.
Exactly one diagnostic found. Restoration success is not command success.

Added one identity/confirmation regression;22 focused tests passed. Full
pre-trial suite483 passed,0 failures/errors/skips,20.823s. Post-trial full
suite483 passed,0 failures/errors/skips,20.231s. No hardware setters in tests.
Normal desktop reopened PID28389;no module loader/research/helper owner left
running. On-disk stock module hash still matches backup. Kernel warning query
repeated after test completion found no matching warning since trial start.

## Remaining work

This trial answers whereEINVAL originates,not how to obtain global control.
Preserve the negative result;no repeat without a new testable hypothesis.
Continue with documented firmware/interface investigation or evaluate the
already measured bounded AWCC path under its existing gates. Neither path is
permission for more writes or production activation. SMM/kernel stalls and
uncooperative external controllers remain risks despite user-space locking.
