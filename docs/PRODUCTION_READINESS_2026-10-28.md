# Production readiness — 2026-10-28, still BLOCKED

During the original readiness pass (before the deployment below), no certificate
was created and no gate, guard, deadline, helper or system configuration changed.
Do not turn a request for validation into authorization to fabricate evidence.

## Latest: fix deployed, bounded candidate trials completed

Source/desktop/root now match the newa30353c4 payload. No-start4/4 and real
fan1 raw100/150/100 with Stop,EOF,heartbeat and fixed60s lease passed on the
existing validation route, with root audits and four independent post-exit
control observations each.444 no-write tests passed,0 failures/errors/skips,
21.117s after trials. Production and historical experimental route remain
closed; measured pin and opt-in were not rewritten. No PPD timeout reproduced,
so real timeout/late-commit and firmware-stall safety remains unverified.
See PPD_FIX_DEPLOYMENT_2026-10-28.md for backups,exact evidence and scope.
The workspace-only follow-up and original matrix below record earlier states;
the latest validation coverage is not production/UI/all-range certification.

## Follow-up: fail closed during fan startup (workspace only)

Root cause: NativeFanPort swallowed PPD TimeoutExpired and ignored nonzero
return codes, allowing initialization to continue after matching readbacks.
It now raises FanControlError on either forward failure. Existing FanSession
exception handling calls recovery, with no Custom/boost initialization. Lock
scope is unchanged and exception unwinding releases mutation.lock. Recovery
still reconciles actual state after either CLI failure; it does not infer
success from CLI outcome, and failed state verification never marks restored.
No privileged recovery owner is killed by this change. No new lock ordering,
deadline extensions or bypasses were introduced.

Five new test methods in tests/test_fan_helper.py cover both failure types
through startup, no Custom/boost initialization, recovery invocation, lock
release via an independent flock description, all four paired readbacks after
success, recovery reconciliation and failure without false verification.
Two methods run before the fix produced four failing subtests. Focused suite:
69 passed. Full no-write suite:443 passed,0 failures/errors/skips,20.338s,exit0,
G_DEBUG=fatal-criticals;log:/tmp/awcc-ppd-startup-fix-tests.log. GTK deprecation
warnings remain non-failing. Existing stuck-reader/deadline/guardian regressions
also ran in the full suite.

The experimental core regression now explicitly proves modified source is
rejected against the unchanged historical evidence pin. Source core:
f5aec6274cdffc6385456af774a47117bdc8e94b70ec7589d7febcc5e43e9ded.
Installed/measured core remains:
46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615.
No install, hardware writes, opt-in edits or new production record. Installed
helper still has the old behavior. The observations and matrix below predate
this source-only fix; source/installed identity is NOW intentionally false.

Remaining risks: killing a disposable CLI does not cancel an accepted D-Bus
request. Later daemon commits/external writers can race recovery; four matching
samples are observations, not a cancellation guarantee. A blocked kernel write
can delay recovery. No real timeout/recovery test of this modified core has
been performed. Production stays closed; old active-session evidence cannot
authorize the new core. Review late-commit semantics and a bounded deployment/
validation plan before any further hardware start.

## Additional installed-helper checks performed

`research/fan_no_start_probe.py --confirm-no-start-only` ran as root after
PolicyKit authentication and invoked only the fixed installed helper routes.
It NEVER sent start. One deliberately premature protocol set was rejected
before hardware arming; it was not a sysfs setter. Four cases passed:

| Case | Expected helper exit | Actual result |
| --- | ---: | --- |
| Production session with no certificate | 77 | error only,no session construction |
| Experimental EOF before start | 0 | mutated=false,empty root audit |
| Experimental set before start | 1 | rejected,mutated=false,empty root audit |
| Experimental malformed JSON before start | 1 | rejected,mutated=false,empty root audit |

All cases kept Performance,boost0/0/0/0,BIOS-auto2/2/2/2. No ready/applied/status
event,guardian arming,PPD request or sysfs write occurred. `restored=false` in
the unstarted cases is EXPECTED: no mutation needed restoration. No recovery
owner was terminated; no helper remains running. This is NOT active-session
recovery validation or a GUI/PolicyKit fan-action authentication test: the
probe's Python launcher authenticated once,then invoked the fixed helper as root.

Evidence:research/results/fan-no-start-2026-10-28-run1.jsonl,4passed/0failed,
start_commands_sent0,hardware_setters_issued0,exit0. Candidate digest:
7135fa07d499f6124ba1b347a3403156b4839602d0a0ca7a6a492d04a1601b45.
Three new no-write regressions protect no-start requests,exact unmutated
outcomes/audit and production rejection. Full438 tests passed,0 failures/errors/
skips,exit0,20.430s with G_DEBUG=fatal-criticals. Tests do not certify hardware.

## Acceptance matrix and blockers

| Requirement | Current evidence | Status |
| --- | --- | --- |
| Source/installed payload identity and protected helper | Current checks pass | Verified |
| Production denies without certificate | Actual installed route rejected | Verified closed |
| Cancel/malformed/pre-start request cannot arm writes | Four cases above | Verified for these cases |
| Fan1 raw100/150/100 and normal stop | Current validation payload,three runs | Verified only at tested points |
| Fan2–4 targeted operation on current payload/new UI route | Older core/sampling evidence exists | Incomplete current E2E |
| EOF/heartbeat/lease after real start on current routes | Passed on older full8ae1db3a payload;core unchanged | Not current-route certification |
| Entire raw range accepted by production | Gate currently permits0–255;failed3:0 and4:0 remain | BLOCKED |
| No unhandled/ambiguous PPD transition timeout | Latest root audit logs timeout before Custom | BLOCKED/unresolved |
| Recovery envelope for all fans | Restored baseline confirmed;AWCC3 briefly800RPM in root audit | Needs characterization,not proof of a failed fan |
| Competing external controller/late commit races | Advisory lock cannot serialize unrelated writers | Unresolved risk |
| Production UI/start/set/stop fault paths | Production remains disabled | Incomplete |

Historical checkpoint remains sampled-complete,step10,108/108 planned points,
106passes/2failures in plan;144 distinct results including older dense fan1
values:142passes/2failures,no in-flight. Failed raw0 on fans3/4 is guard rejection
with recovery,NOT a pass. Unobserved gaps are not certified. Do not repeat known
failed endpoints or full sweeps without a new hypothesis and bounded approval.

## Next useful work at time of original checks (see follow-up above)

1. Resolve conservative behavior after PPD timeout before another real start.
   Current NativeFanPort logs/swallows timeout,then may proceed after four
   matching read-backs. Those observations do not alone establish a general
   completion guarantee for a delayed D-Bus request. A fix must preserve root
   recovery ownership and verified restoration,not merely raise the timeout.
   Determine actual daemon completion semantics before claiming a late-commit
   race is fixed. A long in-kernel write can still block userspace recovery;
   older EOF evidence also has a27.2s Custom write,so not every stall is PPD.
2. Validate recovery transients and same-payload after-start fault scenarios,
   with explicit stop criteria and independent all-fan observations.
3. Define production scope explicitly. Full0–255 cannot be certified while
   accepted values have known failures. A bounded production policy would need
   enforced per-channel limits and separate authorization/validation; it is not
   the existing root experimental opt-in relabeled as production.
4. Complete remaining channel/current UI E2E under that scope,then review the
   complete evidence before any separately approved production activation.

No additional hardware setter was issued during this readiness pass. A model
of safe hardware cannot be inferred from green tests or an empty warning log.
