# Fan driver comparison — 2026-10-28

## Scope and conditions

Operator explicitly approved sequential tests of physical fan1: dell_smm PWM192
single10s then five writes every3s over15s, followed by an installed guarded WMI
session raw100→150→100,15s each. No simultaneous driver writes, takeover,
module/BIOS changes, new installation, certificate or production unlock.
Desktop was closed for testing. Both paths used existing shared singleton lock
and independent recovery guardians; no recovery owner was terminated.

Source/installed fan payload:
`7135fa07d499f6124ba1b347a3403156b4839602d0a0ca7a6a492d04a1601b45`.
Machine: x17 R1, BIOS1.27.0, kernel7.0.0-38-generic, AC online. Initial paired
Performance baseline, AWCC boosts0, SMM enables2/2/2/2, RPM5000/5000/3000/3000.

Ponytail scope: reused research runners. Added SMM baseline-settle prerequisite
and WMI kernel-warning checks with two new no-write regressions. No production
code change. All429 tests passed,0 failures/errors/skips,exit0,20.267s with
G_DEBUG=fatal-criticals; suite finished before hardware trials.

## Measurements

RPM below refers to fan1; tail is the last four samples, not a whole-phase
average. SMM sampling was approximately0.65s; WMI approximately1s.

| Driver/phase | Request | Samples | Whole-phase RPM range | Tail median RPM | Tail max−min |
| --- | --- | ---: | ---: | ---: | ---: |
| SMM single | PWM192 once,10s | 16 | 5000–6600 | 6000 | 100 |
| SMM repeat | PWM192 five times,15s | 23 | 5200–6600 | 6450 | 100 |
| WMI A1 | raw100,15s | 15 | 2800–4100 | 4100 | 0 |
| WMI B | raw150,15s | 15 | 4100–5100 | 5100 | 0 |
| WMI A2 | raw100,15s | 15 | 4100–5100 | 4100 | 0 |

SMM single peak6600 followed by6000/6000/6000/5900RPM. SMM repeat final four
6400/6500/6400/6500. All SMM enable samples remained2; AWCC boosts remained0.
Before repeat, waited13 observations/~13.8s for three consecutive samples
within max(300RPM,10%) of the four-fan initial baseline. Repeat began at5200,
not exactly5000RPM. Thus carryover was reduced, not eliminated. Reassertion
maintained a higher short-term tail in this trial; necessity or indefinite
stability of a loop is NOT established.

SMM first observed increase>=300RPM after~1.43s(single)/1.44s(repeat), relative
to the phase's prewrite reading. Six PWM writes took~5.5–8.6ms each, measured
from syscall start/return. These are not equivalent to physical settling time.

WMI tail medians4100/5100/4100: up1000, down1000RPM; all three tails passed
the existing stability criterion and A2 reproduced A1. First observed change
>=300RPM in B/A2 occurred~5.01s after client request. ACKs took0.82/0.91/0.91s;
these include helper scheduling, read-back and safety checks, unlike the SMM
syscall timing. Do not claim one driver inherently faster from those numbers.
WMI raw100 initialization changes all four fan boosts; subsequent target
changes touched fan1 only, with the others held100. SMM only wrote pwm1 and
retained Performance/boost0. WMI used LowPower→Custom and PPD power-saver as
required by the unchanged helper, so operating conditions were NOT identical.

CPU/GPU ranges during SMM single:45–46C/41–43C; SMM repeat:45–46C/39–40C;
WMI measured stages:45C/40C. No guard abort, watchdog-fired or matched new
kernel warning across the trial interval and final read-only journal check.

## Recovery

SMM run3 exit0, final restored=true/test_error=null; six PWM192 writes and
three pwm1_enable=2 writes. Fixed65s guardian deadline unchanged; total run
~57.95s. Four post-exit independent observations confirmed original profile,
zero boost, BIOS-auto and original RPM before WMI began.

WMI run1 exit0, passed=true/restored=true/error=null; all45 samples collected.
Normal stop→helper restoration ACK~9.13s. Four independent runner observations
confirmed Performance/boost0/BIOS-auto; RPM still decelerated5900–6300 and
was not yet back at initial values. A later independent observer, starting
about5.5minutes after completion, confirmed original5000/5000/3000/3000RPM in
four consecutive samples. This does NOT measure how soon baseline was reached.
No writer remained after exit. Desktop launcher was reopened after reporting.

## Evidence

- `research/results/dell-smm-pwm192-2026-10-28-run3.log`;
  root audit `/run/awcc-smm-pwm192.ytztwdca/audit.jsonl`.
- `research/results/driver-comparison-post-smm-2026-10-28-run1.jsonl`.
- `research/results/hardware-fan-helper-2026-10-28-validation-fan1-stop-raw100-150-run1.jsonl`;
  root audit `/run/awcc-fan-lease.1w4ltyw2/audit.jsonl`.
- `research/results/driver-comparison-post-wmi-2026-10-28-run1.jsonl`.
- `research/results/driver-comparison-2026-10-28-summary.csv` and
  `driver-comparison-2026-10-28-samples.csv` (original timestamps and requested
  values, not measured PWM duty). Local evidence is ignored by Git.

## Conclusion and limits

WMI demonstrated repeatable two-level adjustment in this bounded trial, so it
remains the preferable primary app path. SMM demonstrated short-term RPM
influence without verified exclusive manual ownership; no new SMM production
backend or endless loop is justified. SMM auto flags staying2 do not invalidate
WMI's observed profile/boost control: they describe different firmware APIs.

Higher RPM under SMM192 does not make it a better controller: raw192 and raw150
are different APIs, not matched duty/RPM/power targets. Zero sampled WMI tail
span does not imply zero physical fluctuation; readings are quantized. Only
one fan and one sequence per driver were tested; no matched-load/order-balanced
replicates or long-term validation. Firmware/kernel stall risk remains and
was not reproduced or resolved here. Production stays closed.
