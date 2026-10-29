# Limited experimental fan control — source candidate

The operator selected limited experimental controls, not removal of production
verification. This change adds no dependency and does not certify hardware.

## Evidence and scope

`research/results/fan-range-sweep-2026-10-27-run1.json` finished its step10
plan:108 selected points,106 passes and2 failures (fans3/4 raw0). With earlier
dense points there are144 distinct results:142 passes,2 failures. Only the106
sampled successes are exposed:0,10…250,255 for fans1/2;10…250,255 for fans3/4.
No interpolation; raw64 and untested gaps are unavailable in this mode.
Read-back/ACK and sampling are not production safety verification, calibrated
PWM percentages or a guarantee of linear RPM response.

Historical measured full payload:
`8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.
The actuation/recovery core is unchanged and pinned by `MEASURED_CORE` in
`fan_experimental.py`. New dispatch, authorization and UI still need separate
hardware validation; the historical payload does not certify those changes.

## Authorization and transaction boundaries

- Production `session` still calls `fan_deployment_reason()`; no production
  certificate is created. Research `validation-session` remains separate.
- Experimental `experimental-session` requires a matching protected installed
  candidate and matching measured core. A separate root-owned, non-group/world
  writable `/usr/lib/alienware-control-center/fan-experimental-enabled.json`
  must exactly equal `fan_integrity.experimental_record()`: protocol, model,
  BIOS, kernel, driver, current payload SHA256, measured payload/core SHA256,
  status `operator-opt-in`, mode `experimental-limited`. Missing/stale/malformed
  metadata fails closed. This record is consent, NOT verification evidence.
- UI starts in production mode every launch; experimental opt-in is not saved.
  Selection/preview never writes. Start requires explicit confirmation and
  Balanced/Performance; helper transitions into Custom and owns restoration.
- UI, client and root enforce the same allow-list. Client checks the helper's
  experimental starting mode before its start handshake and validates received
  levels. Switching mode is disabled while confirming/running.
- Shared locks, one altered channel, thermal/RPM guards, heartbeat,60s active
  lease,75s hard deadline, stop/EOF/watchdog recovery are unchanged. Client does
  not kill the privileged recovery owner on malformed responses or timeout.

## Deployment and rollback — not executed

Requires separate approval: back up the installed desktop, helper/library,
PolicyKit action and any existing opt-in; install the matching desktop and fan
helper; check ownership/hashes and create only the explicit experimental
operator opt-in. The installer itself does not create that record. No hardware
write is part of this proposed deployment. A real trial requires its own
approved bounded plan with healthy sensors/AC and recovery observations.

To revoke new sessions, remove the experimental opt-in after the active session
has stopped and restoration is confirmed; do not terminate its recovery owner.
Restore the saved desktop/helper/library/action if deployment checks fail.
Never alter historical checkpoint/transcript evidence to enable a mode.

## Validation and remaining risk

Full no-write suite, GTK criticals fatal:422 passed,0 failed/errors/skipped,
22.126s.12 new helper/client/policy tests cover allow-list, strict types,
hash/metadata gates, malformed/mismatched mode/levels and failure recovery.
Four UI regressions cover default-off confirmation, sampled selectors, rejected
raw0, preview without writes,480px layout/large text and keyboard/recovery.

No installation, new opt-in or hardware writes performed. Intermittent profile
transition stalls/softlockups are unresolved; outside controllers do not share
the app lock. Sampled successes do not guarantee future behavior, and failed
raw0 endpoints remain blocked. Production stays closed.
