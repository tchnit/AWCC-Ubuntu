# Temporary local fan authorization — 2026-10-27

Explicitly authorized by the operator for their fan software, not arbitrary
commands. Installed at `/etc/polkit-1/rules.d/49-awcc-merlin-fan-temporary.rules`
as root:root 0644; source `data/49-awcc-merlin-fan-temporary.rules`.
Application/helper installers do not install this personal rule.

Allows only action `io.github.awcclinux.ControlCenter.fan-session`, program
`/usr/libexec/awcc-fan-helper`, user `merlin`, strict boolean local/active
classification, before **2026-10-28 11:30:00 Asia/Ho_Chi_Minh**. The 24-hour
window uses the system wall clock, not a monotonic lease; clock changes affect
expiry. The expired file stays on disk but no longer grants authorization.
Existing profile authorization is separate and unchanged. No generic pkexec,
sudo, helper payload, hardware guard, watchdog, recovery or production gate
change. This does not authorize unattended operation in unsafe conditions.

This is user/session authorization, not application-process isolation: any
process as merlin with the required PolicyKit classification may invoke the
same helper, including its existing validation route. It cannot execute an
arbitrary program through this rule. Locked/inactive session behavior is not
promised; local/active is PolicyKit's classification.

Backup: `/var/backups/awcc-fan-policy.hwt65o54`, root-only directory. Contains
`new.rules` and either `previous.rules` or `no-previous-rule`. To undo early,
an administrator restores `previous.rules` when present; otherwise renames the
exact installed target to `49-awcc-merlin-fan-temporary.rules.disabled` in the
same directory (after checking that destination is absent). PolicyKit reloads
automatically. Do not terminate a running recovery owner to revoke new-session
authorization; expiry/revocation does not terminate existing helpers.

Validation: Node regression covers action/program/user/session mismatches and
the exact expiry boundary. Both optional rule tests passed, no skips. PolicyKit
journal confirmed reload without compilation errors. A real noninteractive
`pkexec --disable-internal-agent /usr/libexec/awcc-fan-helper
--authorization-check-no-hardware` reached the helper and returned the expected
invalid-command exit 64: argument validation occurs before gates, locks or
hardware session initialization. Generic pkcheck required authentication (2),
and `sudo -n true` failed (1). Unprivileged pkcheck with action details was
rejected by PolicyKit (127); it is not evidence against the rule. Installed
helper still matches source and the production verification record is absent.
No new hardware session/setter was invoked by this authorization check; the
separately approved pre-existing sweep was left running and unchanged.
Full no-write suite: 394 tests, 0 failures/errors/skips, exit 0, 29.703 seconds.
