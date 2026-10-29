# dell_smm PWM192 recheck — 2026-10-28

Operator explicitly approved one write of192 to dell_smm channel1, observation,
then at most five writes every3s over15s if healthy, followed by BIOS-auto.
No other PWM target, manual takeover, profile/driver/configuration change or
production unlock. Closed desktop to reduce background polling.

Research-only runner: `research/dell_smm_pwm_recheck.py`. Root shared singleton
held across trial/recovery; independent forked guardian,65s deadline, fenced
serialized mutation/restoration. Abort on AC/profile/controller/provider change,
invalid/missing/hot sensors,>=10C sensor rise, stopped/invalid RPM, nonzero AWCC
boost, other SMM channels leaving auto, or new kernel warning. Root and guardian
both retain recovery ability; no privileged recovery owner was killed.

Initial attempt stopped before any write: journalctl grep exits1 for no matching
entries. Corrected empty-result handling, preserving fail-closed handling of
query errors; regression added. It is not a hardware failure or a suppressed
kernel warning.

## Actual run2

Full transcript: `research/results/dell-smm-pwm192-2026-10-28-run2.log`.
Root audit: `/run/awcc-smm-pwm192.x7lqmd1b/audit.jsonl` (volatile across reboot).
The helper started after PolicyKit authorization; earlier chat status was stale
when the operator reported writes already occurring. Exit0; final restored=true,
test_error=null; no watchdog-fired or recorded error.

- Baseline SMM channel1:4900–5000RPM.
- Single192 write:16 observations over~10s,5000–6500RPM; final four samples
  6100/5900/6000/5900RPM.
- Repeated192:five writes,22 observations over~15s,6300–6500RPM; final four
  6400/6400/6500/6500RPM. Repeat starts with elevated RPM, so residual effects
  confound any claim that repeated writes are necessary or superior.
- Six PWM192 writes total, all only pwm1. Three pwm1_enable=2 restoration
  writes (between phases, after repeat, final). Never wrote pwm_enable=1.
- All reported pwm_enable readings remained2/2/2/2; thermal profile stayed
  Performance; all AWCC boost readings stayed0. No matching new kernel warning
  in an independent journal check spanning the trial.
- Final internal four samples confirm auto/profile/boost, but RPM was still
  elevated; do not equate state restoration with immediate RPM baseline.
  Four later independent post-exit observations confirmed Performance,
  BIOS-auto2/2/2/2, boosts0/0/0/0 and AWCC5000/5000/3000/3000RPM.

## Interpretation and limits

Writing dell_smm pwm1 can transiently influence RPM on this machine; it does not
prove exclusive manual ownership, calibrated duty-cycle, indefinite stability
or applicability to the other channels/values. A PWM write ACK is not ownership.
The driver intentionally returns ENODATA for pwm reads when fan state exceeds
its configured manual maximum, consistent with auto mode. The driver maps PWM
through a discrete fan-state multiplier, not guaranteed linear physical RPM.

No new production certificate/gate/helper installation. No further hardware
trial is implied. Stuck SMM calls may block even recovery behind the same
kernel mutex; a userspace guardian cannot guarantee recovery from firmware hang.

No-write validation after the runner fix:427 tests passed,0 failures/errors/
skips,exit0,20.016s, with fatal GTK criticals. Includes5 new runner regressions;
these test policy/scheduling/journal handling, not firmware-hang recovery.
