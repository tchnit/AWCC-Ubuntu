# Same numeric inputs and other fan channels — 2026-10-28

Operator requested100→150→100 on BOTH drivers,observing all four fans while
targeting fan1. Ran sequentially,15 samples per phase at1Hz,one target command
per phase,no reassertion. Closed desktop. No install,module/profile-policy
change,guard bypass or production activation. WMI initialization/restoration
still changes global profile/all boosts; those are NOT fan1-only operations.

## Common RPM provider and results

Use AWCC RPM for BOTH drivers. CSV additionally retains all four SMM RPMs and
enable flags,without equating channel numbers. Observed correspondence:
SMM1≈AWCC1,SMM2≈AWCC3,SMM3≈AWCC2,SMM4≈AWCC4. Sequential reads may differ100RPM
during a transient; they are not simultaneous measurements.

| Driver | Input A1/B/A2 | Tail4 median RPM of fan1 | Same assess() evaluator |
| --- | --- | --- | --- |
| dell_smm | 100/150/100 | 5550/5600/5550 | responsive=false;up50/down50,required555RPM |
| alienware_wmi | 100/150/100 | 4100/5100/4100 | responsive=true;up1000/down1000,required410RPM |

All90 measured samples retained. Same existing stability/repetition/delta
criteria,no threshold changes. SMM root exit0 means execution/recovery passed,
not two-level responsiveness. Default SMM multiplier128 maps both100 and150
to state1,consistent with no distinct tail speeds. This does not prove SMM
cannot control other states; numeric equality is not matched duty/RPM/power.

## Other-channel response DURING fan1 changes

Reference:final4 A1 samples after initialization. Maximum deviations cover
every B and A2 sample,not only the tails; channels below use AWCC numbering.

| Driver | Other channel | A1 reference RPM | Maximum B/A2 deviation |
| --- | ---: | ---: | ---: |
| SMM | 2 | 5000 | 0 |
| SMM | 3 | 3000 | 100 (range2900–3100) |
| SMM | 4 | 3000 | 0 |
| WMI | 2 | 4100 | 0 |
| WMI | 3 | 2700 | 0 |
| WMI | 4 | 2000 | 0 |

No large other-channel response during target phases. SMM±100 alone cannot
establish cross-control. SMM writes:pwm1=100/150/100,then pwm1_enable=2; no
PWM2–4 writes. WMI root audit confirms four initialization boosts100,then
only fan1_boost150/100 target writes. Initial client100 is a no-op.

## Whole-session effects and slow-init evidence

- WMI initialization enters LowPower/Custom and sets ALL four boosts100.
  Performance baseline5000/5000/3000/3000 becomes settled4100/4100/2700/2000.
  A1 fan2 ramps2800→4200→4100 while finishing startup. This helper design is
  not proof the driver requires all-channel writes to change fan1.
- After SMM auto restoration,AWCC2/3/4 reach6700/4900/3600 despite no PWM2–4
  write and unchanged visible Performance. Associated with restoration,not
  B-phase effects; exact global-auto/firmware mechanism is not established.
- WMI restoration switches profiles and clears all boosts. Root first restore
  sample has AWCC3=800RPM,then3700/4600/4600. Not zero,not during target phases.
  Do NOT claim the whole session leaves other fans untouched.
- WMI starting→ready37.80s. Root audit records ppd-timeout(power-saver) BEFORE
  Custom;four paired reads then confirm LowPower/power-saver and the unchanged
  helper proceeds. Guardian-arm→timeout-log27.36s is a window,not exact syscall
  duration. Existing CLI budget20s is not a firmware/kernel scheduling guarantee.
  Custom write~70ms,target boosts~1.1–1.3ms. Fan phase success does NOT fix the
  profile stall. No matched new kernel warning; absence is not proof of no stall.

## Recovery, tests and evidence

Both completed exit0/restored=true. Four independent post-SMM baseline samples
before WMI and four later post-WMI samples confirm Performance,boost0,auto2/2/2/2,
RPM~5000/5000/3000/3000. No recovery owner killed,no writer remains. Desktop
reopened afterward. Production record absent/gate closed; experimental unchanged.
Only fan1 targeted,no long-term or matched-operating-point validation.

Three new no-write regressions:explicit confirmation,exact sequence/counts and
strict values,all-channel recording without conflating numberings. Full435
passed,0 failures/errors/skips,exit0,20.278s with fatal GTK criticals BEFORE writes.

Local ignored evidence under research/results/:

- dell-smm-same-values-aba-2026-10-28-run1.log;
  volatile root audit /run/awcc-smm-aba.np6bmx1z/audit.jsonl.
- hardware-fan-helper-2026-10-28-validation-fan1-stop-raw100-150-run3.jsonl.
- same-values-wmi-root-audit-2026-10-28-run3.jsonl (copied from
  /run/awcc-fan-lease.4titpey7/audit.jsonl; slow-init evidence preserved).
- same-values-post-smm-2026-10-28-run1.jsonl and
  same-values-post-wmi-2026-10-28-run3.jsonl.
- same-values-cross-channel-2026-10-28-summary.csv (24rows),
  same-values-cross-channel-2026-10-28-samples.csv (90rows,both numberings),
  same-values-cross-channel-2026-10-28-assessment.json (source hashes/evaluator).
