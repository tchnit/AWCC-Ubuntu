# Phase 1 inventory — 2026-12-01

This is a read-only inventory of the `merlin` machine at the time of this
check. It is not a validation of hardware writes or a statement about other
machines.

## Current state

- Kernel `7.0.0-44-generic`; model Alienware x17 R1, BIOS 1.27.0.
- `power-profiles-daemon` active; PPD and platform profile both read
  `performance`. No profile change was attempted.
- The installed desktop `led_control.py`, `led_page.py`,
  `max_speed_client.py`, and `i18n.py` differ from the workspace; `ui.py`
  matches. Installed LED, keyboard, effects, Max Speed and fan helper modules
  inspected match their workspace counterparts.
- Installed desktop clients returned no unavailable reason for LED or Max
  Speed. The installed privileged LED and Max Speed helpers nevertheless
  reject kernels other than `7.0.0-38-generic`. The current workspace client
  reports the kernel limitation before attempting those actions; it has not
  been installed.
- The production fan deployment record is absent. Both the installed desktop
  and workspace report production control unverified and experimental control
  blocked by a measured-core mismatch. Installed and source measured-core
  digests are both `f5aec6274cdffc6385456af774a47117bdc8e94b70ec7589d7febcc5e43e9ded`;
  the historical measurement pin is
  `46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615`.
- The chassis and keyboard sysfs report-descriptor hashes match their source
  pins. This read-only observation does not prove LED write compatibility.
- The full no-write suite passed 669 tests in 32.851 seconds, exit 0. Earlier
  GTK keyboard-focus failures remain historical failures with unknown cause.

## Backup and inspection

Backup directory: `/home/merlin/awcc-phase1-20261201-4M8bRO` (mode 0700).
It contains:

- `workspace.tar`: the entire workspace at backup time, including `.git`,
  ignored files, the local virtual environment and research assets. It predates
  this inventory report and the final Phase 1 tracking updates.
- `installed-root.tar`: the installed helper tree, five helper wrappers, five
  PolicyKit action files, the complete PolicyKit rules directory, the user
  desktop installation and its desktop entry. The rules archive may include
  non-project rules; restore only explicitly selected paths. It contains the
  experimental opt-in record; it does not establish a production certificate.
- `installed.INCOMPLETE.tar`: the first user-level backup attempt, which could
  not read a root-only cache file. **Do not use it for recovery.**

Both complete archives were listed successfully and SHA-256 was calculated:

```text
workspace.tar      2016b65b756b912b3ce06fc29acf06a0cfa07298658ec480bf919b208f58f2b7
installed-root.tar ec7993e041aaad8305bb53fbc580b0c445fccf79f66731042befb7ff07e1437e
```

Sample extraction and byte comparisons succeeded for two workspace files and
two installed helper files. This is not a full restore rehearsal or a proof
that hardware behavior is restored.

To inspect and stage the workspace archive **without overwriting the active
workspace**:

```bash
tar -tf /home/merlin/awcc-phase1-20261201-4M8bRO/workspace.tar | less
restore_dir=$(mktemp -d /home/merlin/awcc-restore-review-XXXXXX)
tar -xf /home/merlin/awcc-phase1-20261201-4M8bRO/workspace.tar -C "$restore_dir"
printf 'Inspect staged workspace: %s/awcc-ubuntu\n' "$restore_dir"
```

To inspect installed-file paths and metadata without changing the system:

```bash
tar -tvf /home/merlin/awcc-phase1-20261201-4M8bRO/installed-root.tar | less
```

Do not extract the installation archive onto `/` wholesale: it includes the
whole PolicyKit rules directory and user installation. Any actual restoration
must be separately authorized, identify exact files, preserve owner/mode and
avoid overwriting newer work; create a fresh pre-restore backup first.

No installer, HID open, hardware command or system configuration change was
performed in this phase. The root archive operation only wrote the backup file.
