# Two SMM manual-control mechanisms: current results — 2026-10-28

Follow-up after this preparation report: separately approved enable31-only
temporary module trial returnedEINVAL22; stock module restored and verified.
No30a3 disable or speed write. See SMM_GLOBAL_ENABLE31_2026-10-28.md for the
new evidence. The offline/pending wording below records the earlier phase.

Operator requested testing per-fan and global BIOS-auto control. Per-fan was
tested on stock hardware. Global30a3/31a3 is built OFFLINE ONLY,pending a
separately approved module-load/recovery test. Old global34a3/35a3 was not
repeated:no BIOS/kernel change or new evidence invalidates its rejection.

## 1. Per-fan enable1: new timing hypothesis tested

Earlier one-second observations could miss a brief manual state. New probe
selects one SMM channel,writes only pwmN_enable=1,observes mode/PWM through a
fixed disposable reader at requested offsets0/.1/.25/.5/1/2/4seconds,then
restores pwmN_enable=2. The first reading includes real process/query latency;
it is NOT an instantaneous zero-latency sample. No low PWM or AWCC/profile
command,module change or service change was issued.

| SMM channel | First actual observation | Last observation | Observed modes | Recovery |
| --- | ---: | ---: | --- | --- |
| 1 | 48.16ms | 4.048s | All7 samples auto2/PWM ENODATA | Verified |
| 2 | 48.23ms | 4.048s | All7 samples auto2/PWM ENODATA | Verified |
| 3 | 48.33ms | 4.048s | All7 samples auto2/PWM ENODATA | Verified |
| 4 | 48.82ms | 4.049s | All7 samples auto2/PWM ENODATA | Verified |

All8 requested writes (enable1 then enable2 per fan) completed.28 mode samples
contained NO manual1 reading. Four guarded/recovered cases exited0,while
manual_all_samples=false for every fan. Command acceptance/recovery are not
takeover success. A state lasting less than the first~48ms remains unobserved;
do not claim firmware never briefly transitioned or identify a precise revocation
mechanism. No steady-RPM/manual range was tested in these mode-only trials.

Shared lock,fixed65s guardian,fence,AC,hardware/driver/backend identity,
non-target auto,thermal/RPM guards and four recovery samples retained. Full
telemetry checks run during the fast observations. No owner killed. CPU/GPU
max in full trial samples45/40°C. No new matching kernel warning found through
post-exit checks. Four independent post-exit samples confirmed AC1,Performance
in PPD/platform,all boosts0,auto2 and AWCC5000/5000/3000/3000RPM. Desktop reopened
PID760659;no research/helper writer remains. Installed payload unchangeda30353c4.

Evidence:research/results/smm-per-fan-manual-2026-10-28-run1/summary.json,
fan1.jsonl–fan4.jsonl,and byte-identical fanN-root-audit.jsonl copies. Adjacent
console.log and post-exit.jsonl files retain controller output/independent checks.

## 2. Global control: not executed in this follow-up

The stock driver lacks an x17 R1 global-control whitelist entry. Per-fan
pwm1_enable=1 must NOT be described as a global command on this driver.
Historical34a3/35a3 test on the SAME BIOS1.27.0/kernel7.0.0-38 rejected both
disable and recovery withEINVAL. See PHASE3_HARDWARE_TEST_34A3.md.

Prepared a separate exact-model30a3/31a3 candidate from retained Linux7.0
source,one DMI entry only. Prior rationale:other Dell machines use this pair;
no direct x17 R1 success or working recovery proof exists. Old34 artifact stays
unchanged. New patch/Makefile/build wrapper run only as the ordinary user and
do not install/load/unload drivers or write hardware.

Build:research/module-30a3/dell-smm-hwmon-x17r1-30a3.ko
SHA256:ccfe196e0896af09ca247415bfe09a962312fc9749eb3131c35094707698616c.
Module name:dell_smm_hwmon_x17r1_30a3;vermagic7.0.0-38-generic SMP preempt
mod_unload modversions;unsigned. SecureBoot currently disabled,not modified.
Log:research/results/smm-global-30a3-build-2026-10-28.log.
Stock dell_smm_hwmon remains loaded,srcversion597467C636F648DDB75F4DC.

Required BEFORE any global hardware write:

1. Obtain explicit approval for temporarily replacing the running module and
   possible freeze/reboot contingency;operator must be at the machine with
   work saved. Do not infer this from build success or the per-fan consent.
2. Prepare/review a fresh locked,watchdog-protected root harness and exact stock
   module backup/rollback. Do not run the old34a3 hardware_test_runner unchanged.
3. First separately approved hardware phase:load candidate and test31a3 ENABLE
   ONLY while BIOS-auto is still active,then restore stock module and verify
   the complete baseline. Do NOT send30a3 disable in that phase. An accepted
   enable call alone is not proof of recovery from a later disabled state.
4. Only after that evidence/review,consider a separately approved disable-at-
   maximum experiment. Keep all fans high,retain independent recovery,stop on
   any error. No low/off PWM,unknown-opcode scan or production activation.

SMM can stall inside firmware/kernel and prevent userspace recovery;even a
watchdog cannot guarantee a hung call will return. Candidate hardware support,
global recovery and takeover remain unverified. No insmod/rmmod/modprobe or
global control command was executed during this follow-up.

## Tests

Per-fan implementation before writes:461 passed,0 failures/errors/skips,20.301s.
After adding offline candidate tests:463 passed,0 failures/errors/skips,19.793s,
exit0,G_DEBUG=fatal-criticals. Nine new tests cover explicit/narrow manual args,
actual reader timing,auto versus manual classification,thermal/non-target
abort,exact write/recovery protocol,root confirmation,and offline patch/build
constraints. GTK deprecation warnings remain non-failing. Retained log:
research/results/smm-manual-methods-2026-10-28-tests.log.

No production certificate,opt-in,gates,driver installation or automation changed.
