# Must-fix remediation — 2026-10-26

Scope: the five Must fix audit findings. Changes are in the workspace only.
No installer, hardware setter, validation session, driver or service change
was run. Production fan control stays closed; no verification record exists.
Earlier hardware evidence does not validate this revision.

Later deployment: desktop and helper were subsequently installed with explicit
approval. Balanced/Quiet/Performance were tested on hardware; see
`DEPLOYMENT_2026-10-26.md`. The source-only statements in this remediation
report describe the stage before that separate deployment.

| Finding / root cause | Source change | No-write regression evidence |
| --- | --- | --- |
| 1. Desktop PPD bypassed the hardware lock and live controller checks. | `PowerProfilesClient` delegates allow-listed `set-power-profile` to the profile helper. `ProfileController` holds the same fan/profile lock across baseline, mutation, repeated verification and rollback. Forward commands and samples check competing controllers. Thermal bridges reuse `_set_profile_locked` without reacquiring the lock or invoking another helper. | Held-lock rejection before any command; lock held during forward commands and rollback; controller present before mutation or appearing during verification; migrated PPD alias, timeout and baseline-recovery tests using fake sysfs. |
| 2. A hung read while holding `recovery.lock` blocked the guardian too. | Native snapshots and profile reads run in isolated disposable reader processes with a 3-second limit. CLI observation is also bounded, with asynchronous reaping after timeout. Reader children close inherited descriptors. Only disposable readers/CLI children can be killed, preserving the recovery owner and guardian. | A two-process test stalls a fake reader, observes lock release after timeout, then completes recovery from the other process. A denied child kill does not cause a synchronous wait. |
| 3. Profile-client timeout could kill the recovery owner or block after a denied kill. | `Popen.communicate(timeout=75)` reports unresolved recovery, retains busy, and continues observing in a background thread. No kill/terminate is sent to the helper. Final success must match the requested/final profiles. | Timeout preserves the helper, blocks new requests, and clears busy only on final acknowledgement. Kill/terminate/wait are asserted absent. Mismatched final acknowledgements fail. |
| 4. GTK exit abandoned the thread owning PPD verification/rollback. | The helper owns the complete PPD transaction. Desktop threads only observe it. The helper starts in a separate process session and ignores SIGHUP. | A fake GUI exits after a fake-sysfs mutation; the helper independently detects failed verification and restores Balanced afterward. |
| 5. Deadline check preceded a potentially slow profile read. | Recheck deadline and fence inside `mutation.lock`, after the read and audit, immediately before writing. Recovery keeps its expired-session exemption. | Expiry/fencing during the read or expiry during audit prevents the write. Recovery remains available after expiry. |

Validation command:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
```

Final result: **314 tests, 0 failures, 0 errors, 0 skipped, exit 0** (9.520 s).
`git diff --check` also passed. The first full run had 311 tests and one
failure: the UI hid the specific helper-unavailable reason. This was fixed
in `control_status.py`; the next full run passed all 313 tests with no errors,
failures or skips. The final run includes the additional acknowledgement regression.

Deployment and remaining limits:

- Read-only `tools/check-helper.py` now rejects installed/source mismatch.
  PPD controls require a matching profile helper and show its unavailable
  reason. Installed application/helper files were not changed.
- Standard profiles now require the updated PolicyKit helper. PPD still
  applies CPU/platform power policy; the helper owns the transaction.
- Legacy desktop-reader fault injection is rejected before spawn. The
  historical research runner using it needs redesign before reuse; no fault
  injection is exposed by the privileged production interface.
- GNOME and unrelated controllers do not honor this advisory lock. Checks
  can detect known controllers/state changes but cannot make arbitrary
  external writes atomic with this project's work.
- Bounded readers fix the demonstrated read-induced recovery stall. A write
  already blocked inside a kernel driver still has no safe userspace
  cancellation guarantee; this revision preserves its recovery owner.
- Reader overhead, real PolicyKit behavior after UI exit, PPD recovery and
  fan behavior need new hardware validation of a coherent installation.
  Fan3 raw-0 failure remains unresolved.
- Audit Should fix items (snapshot age, fault-reason classification and
  hardware-dependent GTK fixtures) remain outside this request.
