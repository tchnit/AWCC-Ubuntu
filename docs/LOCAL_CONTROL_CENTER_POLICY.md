# Persistent local Control Center authorization — 2026-10-28

Installed with explicit user authorization for the whole existing Control Center.
Only user `merlin`, strictly local and active according to PolicyKit, qualifies.
No expiration; no generic root, shell, interpreter, installer or future-action grant.
This is user/session authorization, not GUI executable isolation: other programs
under the qualifying account can invoke these helpers, including existing fan
validation/experimental entry points. Hardware guards and production gates remain.

Exact action/program pairs:

| Action suffix (`io.github.awcclinux.ControlCenter.`) | Program |
| --- | --- |
| `set-profile` | `/usr/libexec/awcc-profile-helper` |
| `fan-session` | `/usr/libexec/awcc-fan-helper` |
| `max-speed-once` | `/usr/libexec/awcc-max-speed-helper` |

Installed root:root 0644:
`/etc/polkit-1/rules.d/48-awcc-merlin-control-center.rules`.
SHA256: `062fcca14acf5e78c8ea257ddffb9d6c78cfda6c50dfc0b37a48adfd7846dcab`.
Source: `data/48-awcc-merlin-control-center.rules`.
General application installers do not install this personal opt-in rule.

Root-only backup: `/var/backups/awcc-control-center-policy.kft6ley8`.
The previous profile and expired temporary fan rules were backed up and removed
from the active rules directory; their historical documentation remains unchanged.
Backup contains each previous file or a `.absent` marker, plus `new.rules`.
To undo, an administrator restores the backed-up two `49-awcc-*.rules` files
and restores the previous `48-...rules` if present, otherwise disables that exact
new file by renaming it with a non-`.rules` suffix. PolicyKit reloads automatically.
Do not terminate a running privileged recovery owner when revoking permission.

Validation: 3 focused rule tests pass; full no-write suite 505 tests passed in
22.050s, zero failures/errors/skips. Regression covers all three exact pairings,
cross-paired helpers, arbitrary programs/actions, inherited property names,
wrong users, remote/inactive and non-boolean session flags. PolicyKit journal
confirms successful reload. Each installed helper was invoked only with
`--authorization-check-no-hardware`: argument validation rejects this before
setters, gates or session initialization (profile exit 2; fan/max exit 64).
Generic pkexec authorization still requires authentication, and `sudo -n true`
still fails. No hardware write/session, helper payload modification or production
certificate creation. This does not verify real profile/fan behavior.
