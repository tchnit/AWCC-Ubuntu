# Optional local profile authorization — 2026-10-26

Installed with explicit user approval:
`/etc/polkit-1/rules.d/49-awcc-merlin-profiles.rules`, owner `root:root`, mode
`0644`. Source: `data/49-awcc-merlin-profiles.rules`. Application installers
do not install this personal rule automatically.

The rule returns YES only for
`io.github.awcclinux.ControlCenter.set-profile` when PolicyKit identifies the
subject as user `merlin`, local and active. It does not authorize fan sessions
or generic `pkexec` actions. Existing helper allow-lists, lock, verification,
recovery and deployment gates still apply. A missing/mismatched helper payload
can still disable controls independently of authorization.

This is user/session authorization, not window-specific authorization. Other
programs running as `merlin` and classified by PolicyKit as local/active can
request the same profile action. A process without a directly assigned
`loginctl` session is not necessarily inactive according to PolicyKit.

Backup: `/var/backups/awcc-profile-policy.WSzGs4`. It holds the installed
`new.rules` and either the previous target (`previous.rules`) or a
`no-previous-rule` marker. To undo, an administrator can restore the previous
rule if present, or disable/remove this rule if it was newly created.
PolicyKit reloads rules automatically; no service restart was performed.

Validation:

- Seven Node sandbox cases passed: the intended local/active user is allowed;
  another user, remote/inactive subjects, a string-valued active flag, fan
  action and generic `pkexec` action are not authorized by this rule.
- `test_polkit_rules.py`: 1 test passed, 0 failures, 0 skips on this machine.
  This optional rule test skips when Node is unavailable.
- PolicyKit journal confirmed successful rule reload, without compilation
  errors.
- Noninteractive `pkcheck` against desktop process 3145: profile action exit
  0 (authorized), fan action exit 2 (authentication required). The current
  tool process was also authorized for profiles; do not claim service/process
  isolation beyond PolicyKit's local/active classification.
- No helper setter or fan command was executed. No hardware state was changed.
