# SMM PWM0–225 request: stopped at first point — 2026-10-28

Operator explicitly selected every integer0–225 on each of four fans, rather
than representative values. Planned904 distinct points, one target channel at
a time, one-second dwell per point, pre/post telemetry from both fan APIs,
at most8 points per unchanged65s lease, and verified auto restoration between
chunks. This is short-dwell observation, not settled RPM calibration. No
production, helper, driver, service or PolicyKit change was authorized/performed.

## Actual result

**0 passed,1 failed,903 untested.** Only dell_smm `pwm1=0` was written.
Channels2–4 received no PWM writes. The controller stopped at the first failed
guard as promised; it did not skip the failure or claim full-range completion.

- Baseline: x17 R1, BIOS1.27.0,kernel7.0.0-38-generic,AC1,Performance,
  all AWCC boosts0 and SMM-auto2. Both driver srcversions and installed backend
  payload were checked. Desktop was closed; no executing competing controller
  found (the user's legacy script was open in an editor,not running).
- PWM1=0 write started1793174973.8799045 and finished1793174973.8830998.
  The post-write sample about1.15s later reported RPM0 for SMM1 AND AWCC1.
  Other SMM channels stayed3000/5000/3000RPM in that sample. PWM readback was
  ENODATA and enable reported2: neither auto-state acknowledgement nor readable
  PWM alone proves normal physical fan speed. We have telemetry evidence of0,
  not an independent optical measurement or a precise physical stop duration.
- `Invalid/stopped fan` aborted before PWM1=1. The owner immediately wrote
  `pwm1_enable=2`; its next sample still reported0 and recovery verification
  failed. Subsequent independent observation showed normal spinning before the
  guardian's deadline,so do NOT interpret this as65s of confirmed zero RPM.
- Owner stayed alive waiting for its guardian. At the fixed65s deadline the
  guardian fenced writes,reissued only `pwm1_enable=2`,verified four recovery
  samples and emitted `watchdog-restored=true` at1793175044.8811176.
  No recovery owner was killed. The child/controller exited1; no restart.
- Four independent post-exit samples at1793175090–5093 all confirmed AC1,
  Performance,boost0,auto2 and AWCC5000/5000/3000/3000RPM. CPU/GPU maxima in
  recorded child samples47/42°C. No new matching kernel warning was found.
  Auto restoration caused RPM transients on other fans; do not claim isolation
  over the entire recovery. Desktop reopened as normal user PID659771.

## Evidence and reporting correction

Local evidence under `research/results/`:

- `dell-smm-pwm-0-225-2026-10-28-run1/checkpoint.json`
- `dell-smm-pwm-0-225-2026-10-28-run1/fan1-pwm0-7.jsonl`
- `dell-smm-pwm-0-225-2026-10-28-run1/fan1-pwm0-7-root-audit.jsonl`
- `dell-smm-pwm-0-225-2026-10-28-run1-console.log`
- `dell-smm-pwm-0-225-2026-10-28-run1-post-exit.jsonl`
- `dell-smm-pwm-0-225-2026-10-28-run1-tests.log`

Transcript and copied root audit have identical SHA256:
`2c5d4705b00fc886af358a72b9a15cd7d697abbd2482e0daeccdb477d19b8074`.

**Original checkpoint says restored=false:** the first controller version
aggregated only owner `restored` events and ignored guardian `watchdog-restored`.
The original checkpoint/transcript were NOT rewritten. Future controller code
now uses the last recovery outcome,including guardian success; a regression
proves this never turns a failed/watchdog-interrupted trial into a pass. The
root audit and separate post-exit observations,not that stale aggregate field,
establish the recovery outcome for this attempt.

Executed probe SHA256:7e04407b8a605167e9f844ad5e9fa74c649a40b85d1b6b2e7bf8a4b77bd161e5.
Executed controller before aggregation fix:
982995b1a1c2fb134ce447574aac14b0aa90fc01591197e0c778618e0f0743c0.
Controller after reporting-only fix:
a8a895c8a8998e1417d905baca34fabf934a5a9283eb2e33fc4d58d5e2477fbd.

## Code/tests and remaining work

Reused the SMM research probe; parameterized channel,added exact confirmed
bounded intervals and PWM readbacks. Logs failing/disconnecting cannot block
restoration anymore. Coordinator requires exact writes/pass counts and
restoration,stops at the first failure,and never times out/kills a root child.
No application actuation code or production/experimental gates changed.

Pre-write suite452 passed,0 failures/errors/skips,20.338s. After reporting fix:
**453 passed,0 failures/errors/skips,19.521s**,exit0,G_DEBUG=fatal-criticals.
Nine new regressions cover bounds,all904 points,per-channel guards,exact
pre/post checks,early stop,disconnect-safe logging,root confirmation,strict
chunk outcomes and guardian recovery aggregation.

Do not continue this checkpoint or repeat known failing state0 merely to finish
the numeric list. Driver default mapping groups0–63 into the same zero state;
hardware behavior across those values and other fans remains untested. The
recovery verifier checks spinning too soon after auto acknowledgement and can
fall back to waiting for the65s guardian. Design bounded recovery settling/
continuous observations without weakening forward RPM guards before another
off-state attempt. Hard firmware stalls remain outside userspace guarantees.
No production certificate was created and no monitoring automation restarted.
