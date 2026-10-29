# Standardized fan1 A/B/A — 2026-10-28

The previous driver comparison used different sequences and cannot establish a
fair driver ranking. At the operator's request, repeated both using A1→B→A2,
15 samples at1Hz per phase, a single target command per phase, no reassertion
loop or intermediate restoration. Same fan1, sequential drivers, idle desktop
closed, AC online, Performance/zero-boost/BIOS-auto baseline. No changes to
kernel/BIOS/drivers, privileged helpers, production gate or certificates.

SMM targets128/192/128; WMI100/150/100. Linux default SMM mapping suggests
different discrete states for128 and192, but their actual firmware semantics
must be established by observations, not assumed from the filenames. Values
are NOT equivalent physical PWM/RPM/power targets across drivers.

## Results: same sample counts and evaluator

Tail median uses the final4 of15 samples. Both datasets evaluated by the
unchanged `assess()` in `research/fan_helper_e2e.py`: complete15/15/15 samples,
tail span<=max(300RPM,10% of tail median), repeated-low criterion, and both
up/down deltas>=max(300RPM,10% of the larger low-phase tail median).

| Driver | A1 tail median | B tail median | A2 tail median | Tail spans A1/B/A2 | Two-level responsive |
| --- | ---: | ---: | ---: | --- | --- |
| dell_smm128/192/128 | 5600 | 5600 | 5600 | 200/200/300RPM | No:up0/down0,required560RPM |
| alienware_wmi100/150/100 | 4100 | 5100 | 4100 | 0/0/0RPM | Yes:up1000/down1000,required410RPM |

SMM phase ranges5500–6500,5500–6600,5400–6500RPM. All three commands produced
similar surges followed by decay. Thus the requested128/192 levels did NOT
select distinguishable sustained tail speeds in this trial. Evaluator's loose
tail stability tolerance passes, but ongoing decay is visible; it is not proof
of steady control. Root runner exit0 means execution/health/restoration passed,
NOT that the separate two-level responsiveness criterion passed. Enables
stayed2/2/2/2, AWCC boosts0 and profile Performance throughout measured phases.

WMI ranges4100–4200,4200–5100,4100–5100RPM. Each tail contained four identical
quantized readings. CPU45–46C/GPU40C versus SMM CPU44–48C/GPU39–42C.
Measured median sample intervals: SMM1.000056/0.999584/1.000477s;
WMI0.999892/0.998672/1.002513s. All90 measured samples retained.

## Safety and recovery

SMM runner's new explicit ABA confirmation permits only128/192 and auto
restoration, no takeover. Existing shared lock, thermal/fresh provider/AC/RPM
checks, independent guardian, fence and65s deadline unchanged. Exactly three
PWM writes (128,192,128), followed by one pwm1_enable=2. No other PWM or AWCC
boost write. Final restored=true,test_error=null,exit0; four independent later
observations confirm original Performance/boost0/auto and all-fan RPM baseline.

WMI uses installed guarded validation-session, not production session. Helper
owns LowPower→Custom initialization, starts all four boosts100, then changes
only fan1 to150 and back100. Initial request100 is a no-op after initialization;
there is no periodic reassertion. Existing60s active/75s hard deadline and
heartbeat/recovery unchanged. Full45 samples; passed=true/restored=true,
helper_exit0,error=null. Four independent post-exit runner samples confirmed
original control state, and later four observations confirmed original RPM.

No matched new kernel warning during either trial/final query; no recovery
owner terminated. No writer remains. Desktop reopened after the trials.
No production activation. A userspace guardian cannot guarantee recovery if
firmware/SMM hangs inside a kernel call; lack of a stall here does not fix it.

## Files and verification

- `research/results/dell-smm-aba-2026-10-28-run1.log`;
  volatile root audit `/run/awcc-smm-aba.ptaawz4u/audit.jsonl`.
- `research/results/hardware-fan-helper-2026-10-28-validation-fan1-stop-raw100-150-run2.jsonl`;
  volatile root audit `/run/awcc-fan-lease.rl_dhuy8/audit.jsonl`.
- `research/results/standardized-aba-post-smm-2026-10-28-run1.jsonl` and
  `standardized-aba-post-wmi-2026-10-28-run2.jsonl`.
- `research/results/standardized-aba-2026-10-28-summary.csv`,
  `standardized-aba-2026-10-28-samples.csv` (90 measured samples), and
  `standardized-aba-2026-10-28-assessment.json` (same evaluator and transcript
  SHA256). Raw files are local ignored evidence, not rewritten certificates.

Three new no-write regressions:exact three-command/45-sample sequence at1Hz,
early abort before next phase, and mode-specific strict setpoint allow-list.
Full suite BEFORE hardware writes:432 passed,0 failures/errors/skips,exit0,
20.276s with G_DEBUG=fatal-criticals. No installation or dependency changes.

## Interpretation

This corrects the previous sequencing mismatch and supports WMI as the app's
preferred bounded two-level control path for these tested points on fan1.
It does NOT prove SMM never supports other levels/models or that WMI is always
safer/faster. Profiles, initial boost conditions and target RPM are still not
matched: SMM Performance/boost0 versus WMI Custom/other boosts100. No randomized
order, controlled-load/matched-RPM calibration, other-fan tests or long-term
ownership validation. Production remains closed; intermittent stall unresolved.
