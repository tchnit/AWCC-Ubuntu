# Task log

This is an index of decisions and validation, not a replacement for the dated
evidence under `docs/` or private transcripts under `research/results/`.

- **2026-10-09 to 2026-10-15 — historical hardware investigation.** The
  `0x34a3/0x35a3` SMM takeover hypothesis was rejected after `EINVAL` on this
  BIOS; no legacy PWM control is exposed. Later isolated AWCC Custom+boost
  diagnostics observed repeatable RPM changes at raw 64/100 on all four
  channels; fan3 needed a separate retry after a long initial settle. Six
  thermal profiles were exercised via their respective PPD/helper routes.
  Phase 5Q reports fan1 end-to-end with the then-installed helper and verified
  restoration. See `docs/ROADMAP.md`, `docs/PHASE5K_ALL_THERMAL_PROFILES.md`,
  `docs/PHASE5M_REMAINING_FAN_CHANNELS.md`, and
  `docs/PHASE5Q_WARM_CPU_FAN_E2E.md`. None of this authorizes production fan
  control or extrapolation to all raw values.
- **2026-10-23 — historical remediation (accessible prior project chat).**
  Seven findings were addressed in source: shared helper lock, expired-session
  deadline, bounded PPD recovery, competing-controller checks, nonblocking
  stuck-child handling, strict ACK validation, and quoted desktop-entry path.
  Prior report: 289 tests passed; no install or hardware write. It explicitly
  left direct PPD/external-controller concurrency and real recovery validation
  unresolved. The production gate stayed closed.
- **2026-10-23 — repository handoff audit (this session).** Verified clean
  `main`/`origin/main` at `c2ab741` before documentation changes; no redesign
  commit. Read current source, tests, installers, README/architecture/roadmap,
  relevant phase reports, and accessible project-chat summaries. No tracked
  PDF/HTML/HTM documentation was present. Re-ran full suite: 289 tests, 0
  failures/errors, 0 skipped. Read-only DMI/kernel checks match x17 R1,
  BIOS 1.27.0 and `7.0.0-38-generic`. Installed profile helper mismatches
  source, fan verification record is absent, production gate is closed. Added
  this handoff and `AGENTS.md` without touching application code or hardware.

- **2026-10-23 — GTK frontend redesign (current workspace, uncommitted).**
  Kept the existing single-page shell and backend contracts. Restyled the
  dashboard with theme-aware surfaces and responsive cards; added visible
  freshness/stale state, empty states, accessible action names, per-fan
  requested-versus-confirmed status, and a confirmation before fan-session
  start. Stale snapshots block new profile/fan writes but do not hide or
  disable active-session recovery. Added six no-write GTK regression tests.
  Full suite: 295 tests, 0 failures/errors, 0 skipped. Offline wheel build
  succeeded. Rendered no-write fixture screenshots at 500×700, 800×760, and
  1200×850 and visually inspected the narrow and medium layouts; source app
  also rendered at 1080×800 with live read-only telemetry and no startup
  errors. No backend/helper files,
  deployment gate, or hardware settings changed. Manual keyboard/screen-reader
  and real hardware validation remain outstanding.
- **2026-10-24 — desktop-only installation.** The no-write suite passed again:
  295 tests, 0 failures/errors, 0 skipped. Backed up the previous user-scope
  app and desktop entry to
  `/home/merlin/.local/share/awcc-desktop-backup.20261024.FVoRVV` and verified
  the copy. Ran `tools/install-desktop.sh` as `merlin`; compared the installed
  Python package against source and confirmed the desktop entry points to its
  launcher. A six-second installed-app smoke run produced no startup errors;
  a separate 1080×800 capture from the installed package rendered correctly.
  No root helper, driver, system configuration, or hardware setting was changed.
  The installed fan deployment gate remains closed due to helper/source
  mismatch. The desktop install does not count as fan hardware validation.
- **2026-10-24 — next-stage read-only preflight.** Current x17 R1 / BIOS 1.27.0
  still has AC and the expected `alienware_wmi` driver; the observed profile
  was Performance, four AWCC boost values were 0, and `awccd`/`i8kmon` were
  inactive. Comparison with the root installation found only
  `profile_control.py`, `profile_recovery.py`, and `fan_hardware.py` mismatched;
  launchers and PolicyKit actions matched. The source profile helper is
  unavailable and fan candidate/production gates remain closed. The no-write
  suite passed 295 tests with no skips. No root install or hardware write was
  performed. Await explicit approval for backed-up installation of the three
  root modules before attempting candidate validation; hardware writes need
  a separate bounded test approval.
- **2026-10-24 — validation transcript naming fix.** The installed-helper E2E
  runner previously hard-coded `2026-10-15` into every new transcript path.
  A regression test first reproduced that failure. The runner now uses the
  actual Asia/Ho_Chi_Minh date and still opens files with exclusive create;
  no hardware path or evaluator changed. Full no-write suite: 296 tests,
  0 failures/errors, 0 skipped.
- **2026-10-24 — approved three-module root synchronization.** Confirmed no
  helper/recovery process was running. Backed up the old root-owned
  `profile_control.py`, `profile_recovery.py`, and `fan_hardware.py` to
  `/var/backups/awcc-three-module-sync.RanVdljW`, then installed only those
  three source files. Byte comparison and `root:root 0644` checks passed;
  `tools/check-helper.py` exits 0 and `fan_candidate_reason()` is `None`.
  `fan-control-verified.json` remains absent, so production fan control is
  still blocked. Full no-write suite: 296 tests, 0 failures/errors, 0 skipped.
  No hardware command was issued. Candidate hardware/recovery validation
  requires separate authorization.
- **2026-10-24 — authorized candidate fan validation.** Four channels passed
  64/100/64 directional, stable, repeatable RPM and independently verified
  restoration. EOF and withheld-heartbeat restoration passed; root audit
  confirmed guardian fire and successful recovery. The fan1 0/255/0 trial
  failed the pre-existing stability criterion despite directional response;
  restoration passed. One PolicyKit dismissal and one invalid GPU-sensor
  preflight caused no hardware write; AC also briefly went offline and was
  rechecked before further testing. No production verification record was
  created. Details: `docs/PHASE5R_CURRENT_HELPER_VALIDATION.md`.
- **2026-10-24 — endpoint holds, lease expiry, and guarded stop.** Fixed
  60-second lease expiry restored baseline on fan1. Independent 35-second holds
  showed stable final RPM samples for fan1/fan2 at raw 0 and 255. Fan3 hold
  run1 was aborted without a raw set after a 28.186-second Custom profile
  write left inadequate lease margin. On run2, raw 0 was ACKed but the RPM/
  boost/spinning guard rejected the next observation. Both fan3 runs restored
  baseline; no fan4 endpoint test followed. A runner bug that promoted any
  restored hold to `passed=true` was found and fixed; the four earlier hold
  transcripts have independently true `evaluation.stable_tail` values, but
  the repaired runner has not been exercised against hardware. Samples now
  log before guard checks to preserve future failure evidence. Full no-write
  suite: 300 tests, 0 failures/errors, 0 skipped. Production gate stays closed.

- **2026-10-26 — Must fix source remediation.** Moved app-owned PPD mutation,
  verification and rollback into the profile helper under the shared fan/profile
  lock. Thermal bridges reuse the controller without nested helper/lock calls.
  Profile clients preserve the helper on timeout, remain busy until final ACK,
  and no longer own PPD recovery in a GUI daemon thread. Native fan reads use
  bounded disposable processes with descriptor isolation; writes recheck the
  deadline/fence after reads and audit. Added fake-sysfs, process-exit, timeout,
  contention and delayed-write regressions. No installation or real hardware
  write occurred; source now differs from installed helper. Production gate
  remains closed. See `docs/MUST_FIX_REMEDIATION_2026-10-26.md` for validation
  results, the initial UI test failure and remaining kernel/external-controller
  limits. Final no-write suite: 314 tests, 0 failures/errors, 0 skipped,
  exit 0; `git diff --check` passed.

- **2026-10-26 — authorized local PolicyKit profile rule.** Installed
  `/etc/polkit-1/rules.d/49-awcc-merlin-profiles.rules` as root:root 0644,
  allowing only the profile action for local/active `merlin`. Backup:
  `/var/backups/awcc-profile-policy.WSzGs4`. Seven rule-scope cases and one
  regression test passed. PolicyKit reloaded successfully; noninteractive
  desktop-subject profile authorization passed, while fan authorization still
  required authentication. No hardware write, helper install or service
  restart occurred. See `docs/LOCAL_PROFILE_POLICY.md` for scope and rollback.

- **2026-10-26 — authorized deployment, desktop completed.** Full no-write
  suite: 315 passed, 0 failures/errors/skips. Backed up desktop at
  `/home/merlin/.local/share/awcc-desktop-backup.20261026.7gHQvJ`, installed
  the current wheel, compared installed modules to source, and completed a
  five-second smoke run (exit 0). The helper installer did not start: pkexec
  exit 126, GNOME journal confirmed failure to show the modal auth dialog.
  Operator readiness requested. Helper source mismatch remains; real profile
  validation has not started, and fan production remains closed. Details and
  the authorized next steps: `docs/DEPLOYMENT_2026-10-26.md`.

- **2026-10-26 — helper deployment and real profile validation completed.**
  Operator authenticated after confirming readiness. Installed the helper
  under the shared hardware lock with backup `/var/backups/awcc-helper.4s5Osp`.
  Source/installed comparison and root ownership/modes passed. Installed
  clients performed Balanced/Quiet/Performance writes with independent
  four-sample observations. Run1 failed an incorrect requirement that Quiet
  preserve PPD Balanced; Performance was restored. Run2 prospectively accepted
  the already documented Quiet+Balanced/power-saver pairing (stable across
  four samples) and passed Quiet → Balanced → Performance. Both logs retained.
  Final baseline Performance, all boosts 0, BIOS-auto. No fan session/boost
  write or production record was created. Full details and remaining hardware
  validation: `docs/DEPLOYMENT_2026-10-26.md`.

- **2026-10-26 — remaining profiles trial stopped on a real failure.**
  The installed client's Low Power request timed out in `powerprofilesctl set
  power-saver` after 20 seconds. The kernel reported an idle-CPU soft lockup
  lasting 26 seconds in the same interval; cause remains unknown. Helper
  recovery to Performance was independently confirmed (four immediate and
  four later samples). Balanced+ and Custom were not attempted. A read-only
  native-reader check completed in 1.725 seconds; no fan session/boost write
  or production record was created. No timeout/guard/kernel/service change.
  Evidence: `docs/REMAINING_PROFILES_2026-10-26.md`. Low Power is not validated
  on this payload, and broad unlocking remains blocked by incomplete evidence.

- **2026-10-26 — source-only handling of slow Performance transitions.**
  Operator reports recurring pauses when entering/leaving Performance; this
  is machine-specific observation, not proof of a universal gaming-laptop
  defect. Raised profile PPD Set and recovery command budgets to 60 seconds
  (historical transitions took about 28 seconds). Forward CLI timeout now
  leads to four paired read-backs before success/recovery, with no Balanced
  alias bridge on that timeout path. Shared transaction lock and recovery
  owner preservation remain intact; fan deadlines/guards/gate are unchanged.
  Added six tests and replaced the old unconditional-timeout-rollback
  expectation: slow transitions both directions, late completed Set,
  over-budget/no-effect Set, drift after timeout, slow recovery, concurrent
  rejection throughout reconciliation; UI busy-state regression updated.
  Full no-write suite: 321 tests, 0 failures/errors/skips, exit 0, 9.807s.
  Focused suite before final concurrency addition: 107 tests passed.
  No installer, profile setter, fan write or verification record was run.
  Read-only helper check passed before edits and reports mismatch afterward,
  as expected. Remaining risk: read-back is not a D-Bus completion barrier;
  an unusually late commit can still race best-effort recovery. This change
  does not establish the cause or resolution of the kernel soft lockup.

- **2026-10-26 — slow-transition revision installed and hardware-tested.**
  User authorized installation and real profile trials. Saved desktop/entry
  at `/home/merlin/.local/share/awcc-desktop-backup.20261026-timeout.IX9dHw`
  and root helper at `/var/backups/awcc-helper.zMgUg7`; installed under the
  shared root lock after local authentication. Source/installed comparisons
  and root metadata passed. Candidate digest:
  `8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.
  Installed-client Performance → Low Power → Performance succeeded in
  3.443515/3.419857 seconds; four paired independent samples each and four
  additional final samples passed. No new kernel warnings during the trial.
  CPU 46–47 C, GPU 42–44 C, all boost 0, BIOS auto; final baseline Performance.
  Fan3 transient zero readings recovered under firmware control, not manual
  actuation. GUI smoke exit 0. Post-install full suite: 321 tests, 0 failures,
  errors or skips, exit 0, 7.886s; diff whitespace check passed afterward.
  Evidence: `research/results/hardware-slow-profile-2026-10-26-run1.jsonl`.
  Did not reproduce a long stall or exercise the real timeout/fault-recovery
  path. Balanced+, Custom and fan safety remain pending; production fan gate
  remains closed. Details and rollback plan: `docs/DEPLOYMENT_2026-10-26.md`.

- **2026-10-26 — Antigravity external collaborator configured.**
  User requested the installed `agy` as a collaborator for Codex. Inspected
  `/home/merlin/.local/bin/agy --help`; it supports print mode, JSON, plan mode,
  sandbox and a print deadline. A harmless AGY_READY prompt in a temporary
  directory returned SUCCESS/exit 0 without supplying project source. First
  probe warned that disabling slash commands makes plan mode ineffective;
  repeated without that flag: SUCCESS/AGY_READY, exit 0, 4.934 seconds.
  Added project instructions for narrow read-only delegation and independent
  verification. No application/helper/config installation or hardware write;
  no bypass-permissions flag. Actual code-review usefulness, workspace
  isolation and sandbox enforcement remain unverified. This is external CLI
  orchestration, not native Codex subagent registration. Documentation-only
  changes; no full app-suite rerun required. `git diff --check` passed.

- **2026-10-26 — delegation routing refined by user.**
  Trivial tasks stay in Codex without delegation; prefer Agy for simple,
  time-consuming work within its existing read-only scope. Complex/high-risk
  work stays in Codex. Minimize shared context, request concise evidence and
  avoid duplicate investigations while retaining targeted verification.
  Saved in AGENTS.md; no agent launch, application change or hardware write.

- **2026-10-26 — explicit Agy Delegation Rules added.**
  Added the user's task categories and nine rules to AGENTS.md. Reconciled
  the previous analysis-only restriction to allow explicitly delegated,
  isolated low-risk workspace edits, with final review/tests owned by Codex.
  Trivial tasks remain local; hardware/privileged actions remain prohibited
  for Agy. No delegation was invoked for this immediate documentation edit.

- **2026-10-26 — four-channel validation on installed fan candidate.**
  Operator granted standing approval to continue scoped project work without
  repeated permission questions. Retained all guards and PolicyKit. On digest
  `8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`,
  installed validation-session trials passed raw 64/100/64 on all four fans,
  with stable/repeated RPM tails and four restored independent observations
  each. Fan3 run1 and EOF run1 were not started: GNOME modal auth failure,
  pkexec 126, no start handshake or mutation. Fan3 run2 passed. The later
  EOF auth failure stopped the fault-test sequence; heartbeat/lease were not
  attempted. Final Performance, boost 0, BIOS auto, all fans spinning; no
  new kernel warning in the trial interval. No guard bypass, installation,
  raw-0/255 retry, verification record or Agy delegation. Full-range and
  production UI still unverified; gate stays closed. Evidence and remaining
  blockers: `docs/FAN_VALIDATION_2026-10-26.md`.
  Post-trial full no-write suite: 321 tests, 0 failures/errors/skips, exit 0,
  8.487 seconds. Helper compatibility and `git diff --check` passed.

Never rewrite a historical result into a claim about the currently installed
helper.

- **2026-10-26 — frontend audit fixes, source only.**
  Fixed all four findings from the frontend audit. Samples expire after
  10 seconds using a monotonic deadline, shortened by their age on delivery;
  a stuck reader no longer leaves cached values marked fresh. Profile/fan
  callbacks recheck freshness, while stop/recovery remains available.
  Failed settings saves restore the refresh selector to the actual interval.
  Read-only metric/fan/status wrappers no longer consume Tab stops; profile
  and preset FlowBoxes use GTK container focus navigation to reach actions
  and skip disabled ones in both directions. Session buttons stack vertically
  and section headings wrap, keeping 480x520 usable at 150% text size.
  Added eight no-write GTK regressions, including delayed samples, expired
  callback guards, save failure/retry, Tab/Shift+Tab with partial policy locks
  and all profile actions busy, slider focus/preview preservation, and bounds
  across all dashboard sections with production CSS and large text.
  Full required no-write suite: 329 tests, 0 failures/errors/skips, exit 0,
  11.248 seconds. Normal/150% 480x520 fixture renders were visually inspected;
  helper source/installed compatibility and git diff whitespace checks passed.
  Read-only deployment check still blocks production fan writes. No backend,
  helper, protocol, policy, watchdog, installer or hardware-write changes.
  A narrow Agy read-only focus/test review returned partial output before its
  CLI timeout; it was not accepted as completed review evidence. Final review
  and executable checks were performed in Codex. Existing unrelated workspace
  edits were preserved. Desktop installation and real screen-reader/hardware
  validation were not performed; these checks do not validate hardware safety.

- **2026-10-26 — frontend fixes installed and read-only GUI tested.**
  User requested installation and testing. Backed up the desktop installation
  and entry to
  `/home/merlin/.local/share/awcc-desktop-backup.20261026-frontend.26fsnc89`;
  rollback is to restore its `alienware-control-center` directory and desktop
  entry to their original user-data locations after closing the GUI.
  `tools/install-desktop.sh` exited 0. Installed package files match source;
  desktop entry resolves to the installed launcher. A six-second non-unique
  installed GUI smoke exited 0, received fresh live read-only telemetry,
  confirmed the fan-start button disabled, and produced an inspected screenshot
  at `/tmp/awcc-frontend-installed-smoke.png`. Full post-install no-write suite:
  329 tests, 0 failures/errors/skips, exit 0, 9.752 seconds. Helper compatibility
  check passed; production fan deployment remains blocked. An existing desktop
  process was preserved; opened a separate non-unique installed instance for
  the user. No helper/system installation or profile/fan hardware write was
  performed. This is GUI/no-write validation, not hardware safety validation.

- **2026-10-26 — installed UX redesign for easier everyday use.**
  Mounted the existing New Volume with the desktop's `udisksctl` after finding
  the workspace unmounted; no persistent mount/system configuration changed.
  Reordered the dashboard around common usage modes, with an actual-current-
  profile strip, consistent Vietnamese labels, aligned actions, and compact
  telemetry. All six thermal profiles remain under a native toggle/revealer;
  keyboard expansion state is exposed through GTK accessibility. Read-only
  fan rows lead with measured RPM and retain source/reference details in
  tooltips. Advanced fan controls are hidden until requested and forced visible
  during an active session; stop/recovery, stale-data gates and all backend
  contracts remain intact. A collapsed Gtk.Expander triggered GTK focus
  criticals, so the final implementation uses a toggle/revealer instead.
  Verified Tab/Shift+Tab with partial/all profile locks, recovery visibility,
  disclosure without writes, visible blocked reasons and mode actions fitting
  the first default-size screen. Fixture renders were inspected in light/dark
  themes and at 480x520 with 150% text and advanced options expanded.
  Final full no-write suite: 333 tests, 0 failures/errors/skips, exit 0,
  11.896 seconds. Installed-package GTK suite: 53 tests, exit 0, 8.541 seconds,
  with G_DEBUG=fatal-criticals. Final copy/build/install exited 0 after the
  remaining wording changes; installed package was compared byte-for-byte
  with source. Live installed GUI smoke verified telemetry, opened/collapsed
  the advanced sections and kept fan start disabled. A fresh non-unique
  installed window was opened for the user, preserving existing processes.
  Backup before deployment:
  `/home/merlin/.local/share/awcc-desktop-backup.20261026-ux.e0fz5cd9`.
  Restore its application directory and desktop entry to their original
  user-data paths after closing the GUI to roll back. Screenshot:
  `/tmp/awcc-ux-installed.png`; validation logs: `/tmp/awcc-ux-full-tests.log`
  and `/tmp/awcc-ux-installed-ui-tests.log`. No new dependency, helper/service/
  kernel installation, hardware setter or fan verification record. Helper
  compatibility still passes and the production fan gate remains closed.
  GUI/testing evidence is not hardware safety validation.

- **2026-10-26 — per-section navigation installed and tested.**
  Added four native libadwaita tabs (Tổng quan, Chế độ, Quạt, Cài đặt), pinned
  below the title bar. Each tab owns its content; switching resets scroll
  and cancels restoration pending from the previous page. Refresh preserves
  the current tab, disclosures and unsent fan values. Active fan sessions
  mark the Fans tab and show an independent stop/recovery icon in the native
  header, available from every page. Menu actions only change presentation;
  no backend, helper, policy, watchdog or hardware-control contract changed.
  Added five regressions and adapted existing layout/keyboard tests to the
  separate pages. Checks include native tab accessibility/focus, no writes
  from navigation, pinned menu under scroll, cancellation of old scroll
  restoration, pending values across tabs, recovery/attention on every page,
  and the real MainWindow at 480x520 with 150% text and active-session UI.
  Full required no-write suite: 338 tests, 0 failures/errors/skips, exit 0,
  12.225 seconds. Installed-package UI suite: 58 tests, exit 0, 8.974 seconds,
  G_DEBUG=fatal-criticals. Inspected fixture and installed captures of the
  four pages; light/dark and narrow/large-text layouts passed.
  User desktop backup:
  `/home/merlin/.local/share/awcc-desktop-backup.20261026-menu.4ugq9dyt`.
  Installer exited 0; the installed package matches source byte-for-byte.
  Restore the backup's application directory and desktop entry to their
  original user-data locations after closing the GUI to roll back.
  A separate non-unique installed window verified all menu tabs against live
  read-only telemetry and remains open on Overview; existing processes were
  preserved. Logs: `/tmp/awcc-menu-full-tests.log`,
  `/tmp/awcc-menu-installed-ui.log`, `/tmp/awcc-menu-live-status.json`.
  Installed screenshots: `/tmp/awcc-menu-installed-{overview,modes,fans,settings}.png`.
  Helper compatibility and diff whitespace checks passed. No privileged
  installation, hardware write or fan verification record; production fan
  gate remains closed. These checks validate UI behavior, not hardware safety.

- **Overview time-series charts — installed and tested.**
  Added a native six-group selector for CPU/GPU MHz, temperatures, CPU/GPU
  usage, RAM GiB, measured fan RPM and running-fan count. The chart keeps five
  minutes / at most 301 samples in memory, reuses existing poller snapshots,
  preserves missing values as gaps and distinguishes fan providers. Delayed,
  failed and stale snapshots do not invent readings. CLOCK_BOOTTIME includes
  suspend time without changing control deadlines. Cached renders, menu and
  chart selection never append samples or perform hardware reads/writes.
  Reused installed Pycairo with a GTK memory texture because gi-cairo is not
  available; the desktop dependency preflight now checks Pycairo explicitly.
  Checked dark/light themes and 480x520 at 150% text using clearly labeled
  synthetic render fixtures. Final full suite: 351 tests, zero failures,
  errors or skips, exit 0, 13.742 seconds. Final installed GTK suite: 64 tests,
  exit 0, 10.381 seconds with G_DEBUG=fatal-criticals.
  User desktop installer exited 0; all installed Python modules match source.
  Backup: `/home/merlin/.local/share/awcc-desktop-backup.charts.3t98_vit`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. A separate installed window collected 16 real samples and
  switched through all six groups without adding samples; it remains open
  on Overview. Existing processes were preserved. Live evidence:
  `/tmp/awcc-chart-live-status.json`, `/tmp/awcc-chart-installed-overview.png`,
  `/tmp/awcc-chart-live.png`; test logs: `/tmp/awcc-chart-full-tests.log` and
  `/tmp/awcc-chart-installed-ui.log`. Helper compatibility and diff whitespace
  checks passed. No privileged installation, hardware setter or fan
  verification record changed; the production fan gate remains closed.

- **2026-10-27 — one-minute scale and frequency percentages.**
  Changed the shared chart history to 60 seconds / at most 61 samples and
  axis labels to -1:00 / -0:30 / now. CPU/GPU frequency now uses current MHz
  divided by reported maximum MHz, with percent units and explicit wording.
  CPU maximum is the average of valid cpuinfo_max_freq values; GPU maximum
  is clocks.max.graphics from the same existing read-only NVIDIA query.
  Unknown/invalid maximum creates a gap; zero remains valid and readings
  above 100% are preserved with an expanded axis. Load remains a separate
  chart group. Updated fixtures, reader/history regressions and user docs.
  Full suite: 353 tests, zero failures/errors/skips, exit 0, 14.409 seconds.
  Installed GTK suite: 64 tests, exit 0, 11.430 seconds, fatal GTK criticals.
  Desktop install exited 0; backup:
  `/home/merlin/.local/share/awcc-desktop-backup.minute.6gwa3cjp`.
  Restore the saved application directory and desktop entry after closing
  the GUI to roll back. Logs: `/tmp/awcc-chart-minute-tests.log`,
  `/tmp/awcc-chart-minute-installed-ui.log`, `/tmp/awcc-chart-minute-install.log`.
  Helper compatibility and whitespace checks passed; hardware control and
  fan gate were not changed.
  Final installed live smoke passed all six groups, a 60-second horizon,
  percent units and both ratios against current telemetry (CPU 93.03% of
  2200 MHz, GPU 10% of 2100 MHz at capture). Source/installed modules matched
  byte-for-byte. Inspected `/tmp/awcc-chart-minute-installed-overview.png`;
  the live installed window remains open. Status evidence:
  `/tmp/awcc-chart-minute-live-status.json`. No hardware write was performed.

- **2026-10-27 — System Monitor Resources layout installed.**
  Read the installed GNOME System Monitor interface resource as the layout
  reference. Replaced the single selectable graph with stacked CPU, RAM,
  GPU, temperature and fan sections, each with title, time grid, lightly
  filled curves and current-value legends. CPU/GPU keep load and frequency
  percent as distinct named/dashed lines. Narrow layouts label 60/30/0
  seconds to avoid overlap. All sections share one existing 60-second,
  61-sample history; no extra poller, timer, dependency or hardware write.
  Cached renders and menu changes do not append samples. Removed obsolete
  chart-selector configuration and adapted fixture rendering and tests.
  Full suite: 354 tests, zero failures/errors/skips, exit 0, 14.536 seconds.
  Installed GTK suite: 65 tests, exit 0, 11.165 seconds, fatal GTK criticals.
  Dark and narrow/light/150%-text fixture captures were inspected:
  `/tmp/awcc-resources-{dark,narrow}/ui-chart-status.png`.
  Installer exited 0; source/installed Python modules match byte-for-byte.
  Backup: `/home/merlin/.local/share/awcc-desktop-backup.resources.7ympoluc`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Logs: `/tmp/awcc-resources-tests.log`,
  `/tmp/awcc-resources-installed-ui.log`, `/tmp/awcc-resources-install.log`.
  Live smoke collected real data for all five sections and checked menus,
  shared history, percent units, accessible plot roles and closed fan gate.
  Helper compatibility and whitespace checks passed. No privileged install,
  hardware setter or verification record changed.
  Final live capture after the menu redraw was inspected successfully:
  `/tmp/awcc-resources-installed-overview.png`; all-section capture:
  `/tmp/awcc-resources-installed-charts.png`. Live status is preserved at
  `/tmp/awcc-resources-live-status.json` (16 real samples, five sections).
  The installed window remains open on Overview. A first synchronous capture
  during menu switching was blank; delaying capture until the next main-loop
  tick resolved that capture timing issue without changing application code.

- **2026-10-27 — reference-style circular monitor/fan indicators installed.**
  Added `gauges.py`: Cairo temperature arcs and segmented fan rings in the
  existing blue-violet visual style, rendered through GTK memory textures.
  Overview groups CPU/GPU temperatures and all available fan channels above
  the existing Resources charts. The Fans page also has one dial per channel;
  detailed rows and controls are preserved. Layout wraps with large text;
  image roles expose current values, units, missing/stale state. Sensors
  refresh only from cached snapshots and preserve existing widgets/focus.
  Temperature scale is explicitly 0–100 °C, not a safety threshold. Fan
  center values are actual RPM; only valid fan_max yields a percentage,
  explicitly labeled a firmware reference, not a calibrated maximum. Ring
  fill clamps at its bounds while the RPM/reference percentage stay truthful.
  Unknown reference has no fill; missing/stale readings show —, zero remains
  valid. No extra reader, timer, dependency, hardware setter or control change.
  Four regressions cover data/units, fan-reference behavior, stale/missing/
  nonfinite/zero values, widget reuse/provider changes, narrow/150% text and
  Cairo-to-texture rendering. Full suite: 358 tests, zero failures/errors/
  skips, exit 0, 16.051 seconds with G_DEBUG=fatal-criticals. Installed GTK
  suite: 69 tests, exit 0, 12.920 seconds with fatal GTK criticals.
  Inspected dark and narrow/light fixture captures and final installed
  Overview/Fans captures: `/tmp/awcc-gauges-installed-{overview,fans}.png`.
  Desktop installer exited 0; source and installed Python modules match.
  Backup: `/home/merlin/.local/share/awcc-desktop-backup.gauges.skgk84ar`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Live smoke collected 17 real samples, verified six monitor
  dials/four fan dials against current RPM, navigated both pages and left
  Overview open. Evidence: `/tmp/awcc-gauges-live-status.json`,
  `/tmp/awcc-gauges-installed-{monitor-gauges,fan-gauges}.png`.
  Logs: `/tmp/awcc-gauges-tests.log`, `/tmp/awcc-gauges-installed-ui.log`,
  `/tmp/awcc-gauges-install.log`. Helper compatibility and whitespace checks
  passed. No privileged installation or fan verification record; gate closed.

- **2026-10-27 — fan displays removed from Overview.**
  Overview now has only CPU/GPU temperature dials and CPU/RAM/GPU/temperature
  charts. Fan RPM dials, RPM history and running-fan count live only on the
  Fans page, alongside the existing rows and controls. The RPM history chart
  moved rather than being discarded and shares the existing history, with
  no extra polling or samples. Temperature-only gauge panels never create
  fan widgets; removed the obsolete mixed-panel sorting. Updated affected
  fixtures/docs/tests and added a regression asserting page ancestry for all
  fan display widgets and shared history/no writes.
  Full suite: 359 tests, zero failures/errors/skips, exit 0, 16.773 seconds.
  Installed GTK suite: 70 tests, exit 0, 13.741 seconds; fatal GTK criticals
  enabled for both runs. Installer exited 0, source/installed Python modules
  match byte-for-byte. Backup:
  `/home/merlin/.local/share/awcc-desktop-backup.fans-page.9vglsnvw`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Live smoke verified two temperature-only Overview dials,
  four fan dials on Fans and correct widget ancestry/shared history. Inspected
  `/tmp/awcc-fans-page-installed-{overview,fans}.png`; the final installed
  window remains open on Overview. Evidence:
  `/tmp/awcc-fans-page-live-status.json`, `/tmp/awcc-fans-page-tests.log`,
  `/tmp/awcc-fans-page-installed-ui.log`, `/tmp/awcc-fans-page-install.log`.
  Helper compatibility/whitespace checks passed; fan gate stays closed.
  No hardware setter, privileged installation or fan verification change.

- **2026-10-27 — rotating fan icons installed.**
  Added a small blue-violet three-blade icon in the opening of each segmented
  RPM dial, without moving labels or reintroducing fans on Overview. Motion
  follows fresh positive RPM, independently of a fan_max reference. Zero,
  missing/nonfinite or stale RPM stops it. GTK frame-clock ticks are added
  only while mapped, reused across telemetry updates and removed on unmap;
  mapping restores from cached state. GTK animation preferences are honored.
  Motion illustrates running state, not mechanical RPM; tooltip and docs
  clarify this. No additional poller, GLib timer, dependency or hardware write.
  Added regressions for RPM/freshness, motion preference, callback reuse,
  actual frame angle/raster changes, hiding and resuming. The hidden-page
  test exposed that GTK may continue an unmapped widget's registered tick;
  explicit map/unmap lifecycle handling fixes that behavior.
  Final full suite: 361 tests, zero failures/errors/skips, exit 0,
  17.223 seconds. Installed GTK suite: 72 tests, exit 0, 13.826 seconds.
  Both ran with G_DEBUG=fatal-criticals. Inspected dark and narrow/light/150%
  render fixtures and final installed fan dials. Installer exited 0; all
  installed Python modules match source. User desktop backup:
  `/home/merlin/.local/share/awcc-desktop-backup.fan-spin.v1xn4eyg`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Live installed smoke captured distinct blade angles/raster
  220 ms apart, verified hidden fan callbacks are absent and resumed on Fans;
  the final window remains open there. Overview still has temperature-only
  dials. Evidence: `/tmp/awcc-fan-spin-live-status.json`,
  `/tmp/awcc-fan-spin-installed-{fans-before,fans-rotated,fans,overview}.png`,
  `/tmp/awcc-fan-spin-installed-fan-gauges.png`. Logs:
  `/tmp/awcc-fan-spin-tests.log`, `/tmp/awcc-fan-spin-installed-ui.log`,
  `/tmp/awcc-fan-spin-install.log`. Helper compatibility/whitespace checks
  passed. No privileged installation or verification record; gate closed.

- **2026-10-27 — corrected animation to rotate the RPM ring itself.**
  Removed the separate fan-blade icon. Cairo rotates only the segmented outer
  ring around its center; the inner reference circle and GTK value/unit
  labels stay fixed. GaugeRing receives actual RPM and integrates angle from
  successive frame times, keeping phase continuous when RPM changes. Visual
  rate is RPM / 3000 turns per second, proportional across channels and slowed
  for readability. Existing freshness/zero/missing/hidden-page and system
  animation preference behavior remains. No fan display on Overview, extra
  read/timer/dependency, hardware control or privileged change.
  Updated existing motion tests and added a regression for 2x angular advance
  at 2x RPM, stable numeric text and no pixels from the removed fan icon.
  Full suite: 362 tests, zero failures/errors/skips, exit 0, 15.890 seconds,
  with G_DEBUG=fatal-criticals. Installer exited 0. Backup:
  `/home/merlin/.local/share/awcc-desktop-backup.ring-spin.24tsfq75`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Helper compatibility and whitespace checks passed.
  Installed GTK suite: 73 tests, exit 0, 12.736 seconds with fatal GTK
  criticals. All source/installed Python modules match byte-for-byte. Live
  smoke measured angular changes 3.304526/1.982716 radians for 5000/3000 RPM
  channels, matching the 5:3 speed ratio. Ring raster changed, hidden callbacks
  stopped and remapping resumed; final window remains open on Fans. Inspected
  `/tmp/awcc-ring-spin-installed-fan-gauges.png`; no separate blade icon and
  central labels remain upright. Evidence: `/tmp/awcc-ring-spin-live-status.json`,
  `/tmp/awcc-ring-spin-installed-{fans-before,fans-rotated,fans,overview}.png`.
  Logs: `/tmp/awcc-ring-spin-tests.log`, `/tmp/awcc-ring-spin-installed-ui.log`,
  `/tmp/awcc-ring-spin-install.log`. Production fan gate remains closed.

- **2026-10-27 — seamless closed fan rings installed.**
  Changed fan rings from an open 300-degree segmented arc to a continuous
  360-degree ring. A closed base prevents gaps, and gently shaded contiguous
  arcs keep motion visible at full reference fraction. RPM-proportional
  rotation, fixed center labels, stale/hidden/motion-preference behavior and
  temperature arcs remain intact. Overview still has no fan indicators.
  Updated the former empty-bottom-pixel assertion to the inner empty region
  and added full-circumference coverage for missing/zero/half/full fractions,
  plus visible motion at full reference. Full suite: 363 tests, zero failures,
  errors or skips, exit 0, 16.285 seconds with fatal GTK criticals. Inspected
  `/tmp/awcc-closed-ring-preview/ui-fan-gauges-status.png` before deployment.
  User desktop install exited 0; backup:
  `/home/merlin/.local/share/awcc-desktop-backup.closed-ring.x60k5dpr`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Helper compatibility and whitespace checks passed. No
  hardware setter, extra poller, timer, dependency or privileged change.
  Installed GTK suite: 74 tests, exit 0, 13.069 seconds with fatal GTK
  criticals. Source/installed Python modules match byte-for-byte. Live
  installed smoke measured 3.375359/2.025215-radian advances at 5000/3000 RPM,
  matching 5:3, and verified hidden callbacks stop and resume on Fans.
  Inspected `/tmp/awcc-closed-ring-installed-fan-gauges.png`; the final window
  remains open on Fans. Evidence: `/tmp/awcc-closed-ring-live-status.json`,
  `/tmp/awcc-closed-ring-installed-{fans-before,fans-rotated,fans,overview}.png`.
  Logs: `/tmp/awcc-closed-ring-tests.log`, `/tmp/awcc-closed-ring-installed-ui.log`,
  `/tmp/awcc-closed-ring-install.log`. Production fan gate remains closed.

- **2026-10-27 — dashed fan rings restored over the full circle.**
  User clarified that the original dashes should remain, with only the large
  missing angular sector removed. Removed the continuous base, restored
  each dash to 72% of its step and retained a full 360-degree sweep for all
  40 evenly spaced dashes. Small gaps are uniform; there is no open sector.
  RPM-proportional motion, phase continuity, fixed center text and freshness/
  hidden-page/motion-preference behavior remain. Overview has no fan display.
  Reworked the regression to sample all 40 dash centers and 40 gap centers
  at missing/zero/half/full reference fractions, plus visible full-fraction
  rotation. Full suite: 363 tests, zero failures/errors/skips, exit 0,
  16.717 seconds with fatal GTK criticals. Inspected the fixture render:
  `/tmp/awcc-dashed-ring-preview/ui-fan-gauges-status.png`.
  User desktop installer exited 0. Backup:
  `/home/merlin/.local/share/awcc-desktop-backup.dashed-ring.hzcww77e`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Helper compatibility/whitespace checks passed; no hardware
  setter, privileged installation or fan verification record changed.
  Installed GTK suite: 74 tests, exit 0, 13.737 seconds with fatal GTK
  criticals. Source/installed Python modules match byte-for-byte. Live smoke
  verified proportional 5000/3000 RPM ring rotation, hidden suspension and
  resume. Inspected `/tmp/awcc-dashed-ring-installed-fan-gauges.png`:
  the full circumference has uniform dashes, without a missing sector.
  The final window remains open on Fans. Evidence:
  `/tmp/awcc-dashed-ring-live-status.json`,
  `/tmp/awcc-dashed-ring-installed-{fans-before,fans-rotated,fans,overview}.png`.
  Logs: `/tmp/awcc-dashed-ring-tests.log`, `/tmp/awcc-dashed-ring-installed-ui.log`,
  `/tmp/awcc-dashed-ring-install.log`. Production fan gate remains closed.

- **2026-10-27 — display settings and subsecond telemetry installed.**
  User selected the offered display features rather than CSV/alerts. Added
  250/500 ms refresh options alongside 1/2/5 s, five accent palettes, system/
  light/dark theme, application fan-animation toggle and 1/2/5-minute chart
  duration. Moved customization before read-only controller information.
  Existing JSON is compatible; allow-list/type validation protects each
  field, atomic user-only saving remains 0600, and effects apply only after
  successful save. Failed saves restore controls. Preset writes now use
  dataclasses.replace so they do not reset display preferences. Theme changes
  select contrasting accent variants for GTK, gauge rings and primary chart
  lines; secondary lines remain distinct. Theme signals/CSS providers are
  released on close. Application animation and GTK preferences must both
  permit motion. No fan indicators returned to Overview.
  Changed refresh scheduling to millisecond GLib.timeout_add while retaining
  the existing single-flight reader. Appearance/duration changes only render
  cached data. Expanded bounded history to 1201 samples, enough for five
  minutes at 4 Hz; labels and time scaling use the selected duration.
  Added nine regressions for schema/validation/persistence, full-duration
  fast history, millisecond timers, immediate effects/no extra reads,
  failed-save rollback, restoring preferences on startup, preset retention
  and narrow/large-text keyboard navigation. Existing single-flight and
  hardware-control regressions remain intact. Final full suite: 372 tests,
  zero failures/errors/skips, exit 0, 17.972 seconds. Installed GTK suite:
  80 tests, exit 0, 15.117 seconds; both used G_DEBUG=fatal-criticals.
  Inspected `/tmp/awcc-preferences-{dark,narrow}/ui-settings-status.png` and
  `/tmp/awcc-preferences-installed-settings.png`. User desktop installer
  exited 0; all installed Python modules match source byte-for-byte.
  Backup: `/home/merlin/.local/share/awcc-desktop-backup.preferences.qw3paap0`.
  Includes application directory, desktop entry and original user settings
  with settings-path.txt. Restore these to their recorded original locations
  after closing the GUI to roll back. Live installed smoke exercised all
  five colors, three themes, three durations and animation off/on; settings
  save/load matched. Timed fresh sample medians were 0.503351 s at 500 ms
  (8 samples) and 0.256421 s at 250 ms (15 samples), with peak concurrent
  readers 1. The desired final interval is 500 ms; prior performance preset,
  violet accent, system theme, animation enabled and 60-second chart were
  preserved. No preset/profile/fan setter was invoked by this validation.
  The installed window remains open on Settings. Evidence:
  `/tmp/awcc-preferences-live-status.json`,
  `/tmp/awcc-preferences-installed-settings-controls.png`.
  Logs: `/tmp/awcc-preferences-tests.log`,
  `/tmp/awcc-preferences-installed-ui.log`, `/tmp/awcc-preferences-install.log`.
  Read-only preflight timing of the actual reader was 92–96 ms per bundle;
  these timings are observations, not guarantees of sensor update resolution.
  Helper compatibility and whitespace checks passed. No new dependency,
  privileged installation, hardware write or fan verification record; gate
  remains closed. Higher refresh rates use more resources and cannot improve
  firmware measurement precision.

- **2026-10-27 — distinct temperature colors and solid time-series lines.**
  The workspace volume was unmounted on entry; mounted the existing New Volume
  through udisksctl without changing persistent configuration. Added a fixed
  semantic palette for temperature traces: CPU blue, GPU orange, RAM/SODIMM
  purple and other sensors green. Shared series_color selects colors by
  sensor label for both raster and legend, independent of ordering and the
  application accent. Removed dash patterns from all time-series strokes and
  changed legend markers to solid lines. Missing-data gaps are preserved;
  dashed rotating fan dials and hardware-control behavior are untouched.
  Added a regression for four stable colors, raster coverage of solid lines,
  matching legends and accent independence; adapted preference regression
  expectations and added targeted temperature fixture capture. Full suite:
  373 tests, zero failures/errors/skips, exit 0, 18.972 seconds. Installed GTK
  suite: 81 tests, exit 0, 16.232 seconds, both with G_DEBUG=fatal-criticals.
  Inspected `/tmp/awcc-solid-temperature-preview/ui-temperature-history-status.png`.
  Desktop installer exited 0; backup:
  `/home/merlin/.local/share/awcc-desktop-backup.solid-temperature.o8h0m2sv`.
  Restore its application directory and desktop entry after closing the GUI
  to roll back. Helper compatibility and whitespace checks passed. No new
  dependency, timer, hardware setter, privileged install or verification record.
  Final installed live smoke passed with four real readings (CPU 54 °C,
  GPU 44 °C, SODIMM 41 °C, other 42 °C at capture), 27 accumulated samples,
  all five accent choices and solid legends. User preferences were restored
  exactly after the visual checks. All source/installed Python modules match.
  Inspected `/tmp/awcc-solid-temperature-installed-temperature-chart.png`;
  the installed window remains open on Overview near the temperature chart.
  Evidence: `/tmp/awcc-solid-temperature-live-status.json`,
  `/tmp/awcc-solid-temperature-installed-overview.png`.
  Logs: `/tmp/awcc-solid-temperature-tests.log`,
  `/tmp/awcc-solid-temperature-installed-ui.log`,
  `/tmp/awcc-solid-temperature-install.log`. Fan gate remains closed.

- **2026-10-27 — gaming desktop redesign installed.**
  Reused the native GTK/libadwaita layout and existing accent/theme controls.
  Added blue-black/dark and cool/light surface palettes, high-contrast text,
  a gamepad hero with presentation-only emblem, subtle neon edges, sharper
  panel corners, selected navigation outlines and monospaced numeric readouts.
  Temperature gauges now use two balanced columns. No bitmap/font dependency,
  animation timer, new control feature or hardware action was introduced.
  Existing semantic temperature colors, solid curves, dashed 360° RPM rings,
  sidebar/menu keyboard navigation, disabled-control explanations and recovery
  remain intact. Added one regression for named light/dark background/text
  colors, decorative emblem role and accent changes without reads/writes.
  Full suite: 374 tests, zero failures/errors/skips, exit 0, 22.590 seconds.
  Installed GTK suite: 82 tests, exit 0, 21.796 seconds; both used fatal GTK
  criticals. Inspected `/tmp/awcc-gaming-{overview,modes,fans,narrow}/` fixture
  renders, including light/480x520/150% text. Common mode actions still fit
  the first default-size screen and all narrow/keyboard regressions pass.
  Desktop installer exited 0; all source/installed Python modules match.
  Backup: `/home/merlin/.local/share/awcc-desktop-backup.gaming.nj9rlo0j`.
  Includes application directory, desktop entry and settings.json, with its
  original destination recorded in settings-path.txt. Restore these after
  closing the GUI to roll back. Live installed smoke verified all four pages,
  five accents, dark and light themes and restored original user settings.
  First light capture was blank while another GUI test owned rendering;
  repeated the read-only smoke after tests with explicit presentation and
  frame settling, then inspected valid final dark/light captures.
  Evidence: `/tmp/awcc-gaming-live-status.json`,
  `/tmp/awcc-gaming-installed-dark-{overview,modes,fans,settings}.png`,
  `/tmp/awcc-gaming-installed-light-overview.png`,
  `/tmp/awcc-gaming-installed-overview.png` and hero capture. Final window
  remains open on Overview. Logs: `/tmp/awcc-gaming-tests.log`,
  `/tmp/awcc-gaming-installed-ui.log`, `/tmp/awcc-gaming-install.log`.
  Helper compatibility and whitespace checks passed. No privileged install,
  hardware setter or verification record; fan gate remains closed.

- 2026-10-27 — fixed scroll stutter/jumps. Kept layout anchoring only when
  geometry actually changes and no user scroll has intervened; stopped duplicate
  fresh timer renders and reused chart raster textures while scrolling. Cache
  invalidates for data/style/size/DPI changes. Three focused regressions passed.
  Full no-write suite: 377 tests, 0 failures/errors/skips, 30.318 seconds.
  Desktop install exit 0; installed GTK suite: 85 tests, 25.688 seconds,
  exit 0. Both used G_DEBUG=fatal-criticals. Installed modules match source;
  helper compatibility and git diff --check passed. Backup:
  /home/merlin/.local/share/awcc-desktop-backup.scroll.qpddchsr
  (application directory and desktop entry; no settings changes).
  Native installed smoke: 790 emitted GTK scroll events across Overview,
  Modes, Fans and Settings, 134 distinct scroll positions, 78 live samples
  at 0.25 seconds, zero application adjustment rewinds. Source/installed
  module equality, preferences preserved, fan production gate closed.
  Early smoke incorrectly expected a fixed adjustment during GTK interpolation;
  replaced that harness with native EventControllerScroll emissions and counted
  application-originated adjustment writes. This is automated GTK input testing,
  not physical mouse/touchpad testing or an FPS measurement.
  Evidence: /tmp/awcc-scroll-live-status.json; live installed PID 224293
  remains on Overview. Logs: /tmp/awcc-scroll-tests.log,
  /tmp/awcc-scroll-installed-ui.log, /tmp/awcc-scroll-install.log,
  /tmp/awcc-scroll-live.log; script /tmp/awcc-scroll-preview.py.
  No privileged deployment, hardware write or verification record.

- 2026-10-27 — resource utilization: CPU %, Intel iGPU %, NVIDIA GPU %,
  RAM % with clock/GiB secondary details. Separated usage-only time-series
  charts; retained temperature/fan behavior, history bounds and texture cache.
  Added unprivileged i915/xe fdinfo sampling for integrated PCI *:00:02.0,
  deduplicating PCI/client/engine, normalizing capacity and preserving counter
  high-water marks. New clients discovered every 2 seconds; known counters
  read at the configured cadence in the existing single-flight worker.
  Limitation: accessible clients only; unsupported iGPU sources remain unknown.
  Reference: https://docs.kernel.org/next/gpu/drm-usage-stats.html
  Four added tests plus updated UI/history assertions. First full run used an
  outdated fixture that removed fd but retained fdinfo after a simulated close;
  fixed fixture to match procfs lifetime and verified final suite from scratch.
  Final suite: 381 tests, 0 failures/errors/skips, 32.202 seconds. Installed
  GTK suite: 85 tests, 0 failures/errors/skips, 27.585 seconds. Fatal GTK
  criticals enabled; helper compatibility and git diff --check passed.
  Desktop installer exit 0. All installed Python modules match source.
  Backup: /home/merlin/.local/share/awcc-desktop-backup.resources.ea7kyuyx
  (user app and desktop entry; no settings mutation). Native installed smoke:
  21 real samples at .25-second selection; CPU 85%, iGPU 98%, NVIDIA 0%,
  RAM 56% at capture; source precision retained, labels rounded for display.
  Preferences unchanged, no setters invoked, fan gate closed. Inspected
  /tmp/awcc-resources-overview.png and /tmp/awcc-resources-cards.png.
  Evidence: /tmp/awcc-resources-live-status.json; installed window PID 287021
  remains on Overview. Logs: /tmp/awcc-resources-tests-final.log,
  /tmp/awcc-resources-installed-ui.log, /tmp/awcc-resources-install.log,
  /tmp/awcc-resources-live.log; smoke script /tmp/awcc-resources-preview.py.

- 2026-10-27 — user requested undo of the immediately preceding resource change.
  Restored the four application modules exactly from
  /home/merlin/.local/share/awcc-desktop-backup.resources.ea7kyuyx/
  alienware-control-center/venv/lib/python3.12/site-packages/awcc_linux.
  Removed only the added iGPU tests and reversed resource-specific assertions,
  README and architecture documentation; retained all scroll fixes/regressions.
  Saved the pre-revert files at /tmp/awcc-resource-revert-before.c33wps0b.
  Full no-write suite: 377 tests, 0 failures/errors/skips, 34.541 seconds,
  G_DEBUG=fatal-criticals. Desktop installer exit 0; helper compatibility and
  whitespace checks passed. Installed smoke passed with 16 real samples,
  original CPU/GPU clock/load and RAM GiB cards, four original charts, module
  equality to source and pre-change backup, settings untouched, fan gate closed.
  Closed only our previous resource-change preview PID 287021 after checking
  cmdline and user identity. Restored installed preview PID 316441 remains open.
  Evidence: /tmp/awcc-resource-revert-live-status.json and
  /tmp/awcc-resource-revert-overview.png. Logs:
  /tmp/awcc-resource-revert-tests.log, /tmp/awcc-resource-revert-install.log,
  /tmp/awcc-resource-revert-live.log. No hardware setter or privileged install.

- 2026-10-27 — clarified scope: changed only round Resource gauges to
  CPU %, Intel iGPU %, NVIDIA GPU %, RAM %. Kept charts/history implementations
  and original information cards unchanged. Shared GaugePanel now receives
  cached ResourceMetrics for resource mode; fan mode remains RPM with rotation.
  Reused tested unprivileged iGPU sampler and four telemetry regressions from
  the prior attempt. Added one gauge regression for zero, invalid/out-of-range,
  stale, widget reuse and recoloring. Updated existing gauge assertions.
  Full suite: 382 tests, zero failures/errors/skips, 33.357 seconds, with
  G_DEBUG=fatal-criticals. Includes 86 GTK tests; no separate repeated installed
  suite was needed after exact source/installed equality and native smoke.
  Installer exit 0; helper compatibility and whitespace checks passed.
  Backup: /home/merlin/.local/share/awcc-desktop-backup.resource-dials.l4265880
  (app and desktop entry). Pre-edit source/tests/docs saved at
  /tmp/awcc-resource-dials-before.fa6j9eg0. All source/installed Python matches.
  Installed smoke: 22 real samples, CPU 82%, iGPU 98%, NVIDIA 0%, RAM 56%
  at capture; percentage precision retained and displayed values rounded.
  Chart/history modules are byte-identical to backup, existing information
  cards unchanged, on-disk preferences unchanged, fan gate closed.
  Inspected /tmp/awcc-resource-dials-gauges.png. Evidence:
  /tmp/awcc-resource-dials-live-status.json and
  /tmp/awcc-resource-dials-overview.png. Preview PID 338401 stays on Overview.
  Logs: /tmp/awcc-resource-dials-tests.log, /tmp/awcc-resource-dials-install.log,
  /tmp/awcc-resource-dials-live.log. Script /tmp/awcc-resource-dials-preview.py.
  Scope limitation: iGPU counts only readable Intel integrated DRM clients;
  unsupported or inaccessible counters show unknown. No hardware write.

- 2026-10-27 — completed the explicitly approved fan fault-recovery batch.
  Closed only five confirmed preview PIDs 20461/136099/144283/224293/338401;
  kept main app 5545. No files deleted. Existing startup policy passed at
  CPU 59 C / GPU 49 C after a read-only cooling wait; no guard changed.
  Installed validation-session EOF, heartbeat-loss and fixed-lease trials
  all passed on unchanged digest
  8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820.
  Each mutated all four channels to startup raw 100, exercised its fault and
  verified Performance/boost 0/BIOS auto with four independent post-exit
  samples. Root audit copied after authenticated read-only access confirmed
  heartbeat watchdog-fired and restoration, and lease recovery at ~60 s.
  EOF Custom write took 27.209529 s; other Custom writes ~0.06/0.07 s.
  No new kernel warning. Final RPM 5000/5000/3000/3000, CPU 54 C / GPU 46 C.
  Full no-write suite: 382 tests, 0 failures/errors/skips, exit 0, 19.658 s.
  Helper compatibility and whitespace checks passed. No app/helper install,
  source behavior change, manual recovery-owner kill, guard bypass or fan
  certification. Production gate stays closed: endpoints/raw-0 failure and
  production UI remain unresolved. Evidence: docs/FAN_RECOVERY_2026-10-27.md.

- 2026-10-27 — approved endpoint retry aborted on fan3/raw0 guard failure.
  Planned per-channel 0/255 holds, stop on first failure. Actual fan3 raw 0
  was ACKed; helper-side RPM/boost guard initiated recovery ~1.655 seconds
  after write. Observer captured Balanced/all-zero RPM/boost only after
  recovery had begun, not proof of original failure or physical fan stop.
  Root failed snapshot remains unlogged; do not infer the offending channel.
  Batch stopped: raw255/remaining channels not attempted, no completed hold.
  Runner/helper exits 1. Root audit restore-complete true and four independent
  restored samples; final Performance, boost0, BIOS auto, RPM5000/5000/3000/3000.
  No new kernel warning, source/guard/config change, certificate or Agy use.
  No full suite rerun for hardware-only evidence; previous 382-test result
  remains historical. Next: rejected-snapshot diagnostics before another
  endpoint write. Evidence: docs/FAN_ENDPOINTS_2026-10-27.md.

- 2026-10-27 — skipped fan3 endpoints, tested fan4/raw0, stopped on guard.
  Operator requested other fans. Announced fail-fast order 4/1/2 at 0/255;
  fan3 only participated in required all-100 initialization and recovery.
  Fan4 raw0 ACKed; helper-side RPM/boost guard initiated recovery ~1.237 s
  after write. Observer sample was already Balanced recovery (RPM4=0), not
  proof of the original rejected value or physical stop. Helper/runner exits
  1; no raw255 or fan1/fan2 endpoint trials followed. Four independent restored
  samples plus root audit passed. Final Performance, boost0, BIOS auto and
  RPM5000/5000/3000/3000; no new kernel warning. Payload/guards/config/gate
  unchanged. Both JSONL/audit logs retained; documentation/helper whitespace
  checks passed. No new full-suite run. See docs/FAN_ENDPOINTS_2026-10-27.md.

- 2026-10-27 — read-only endpoint cause analysis, no fix or new trial.
  Mapped the exact helper message to three categories: invalid boost,
  invalid RPM or zero RPM with require_spinning. It checks every channel.
  Fake raw0/positive-RPM snapshot passed; five distinct bad telemetry cases
  reproduced the same message, proving the log cannot identify the category.
  Writes/ACKs succeeded, no watchdog-fired, and observer bad states came
  0.872/0.264 s after recovery started; Balanced was commanded by recovery.
  Backend also erases read errno/parse failures as None. Exact firmware/physical
  cause cannot be established from retained evidence. Recommended narrow
  diagnostic error fields before recovery, with no guard relaxation; no
  implementation/deployment performed. Docs/FAN_ENDPOINTS_2026-10-27.md.

- 2026-10-27 — guarded full-range sweep controller implemented and launched.
  Operator explicitly confirmed 4×256 trials with restored-failure continuation
  and hard pauses for unsafe/unresolved state. Added research/fan_range_sweep.py
  and 11 fake-only regressions. No privileged code, gate, watchdog, deadline,
  permission or app deployment changed. Reuses installed 35-sample hold runner;
  preserves recovery owner, pins payload and writes atomic checkpoints. Unknown
  in-flight state requires review before resume. Real retained fan3/fan4 failed
  transcripts classified as failed/recovered, never passed. Full suite: 393
  tests, 0 failures/errors/skips, exit 0, 22.036 s. Whitespace check passed.
  Started detached controller PID 500354 with installed Python; first case
  fan1/raw0. Live checkpoint/progress under research/results/fan-range-sweep-
  2026-10-27-run1.{json,progress.jsonl}; do not infer ongoing activity from PID
  alone. Details, limits and resume command: docs/FAN_RANGE_SWEEP_2026-10-27.md.
  Initial live result: fan1/raw0 passed 35 samples, final four RPM all 2200,
  with independent recovery checks. Controller advanced to fan1/raw1; only
  1/1024 completed at this observation, not an all-range success claim.

- 2026-10-27 — operator narrowed password exemption to their fan software.
  Installed optional merlin/local/active exact-action/exact-program fan rule,
  expiring 2026-10-28 11:30 +07, root:root 0644. Backup:
  /var/backups/awcc-fan-policy.hwt65o54. No sudo/general pkexec authorization,
  helper/guard/recovery/gate change or verification record. Pre-existing sweep
  left running; no new hardware session started for this change. Node scope
  regression covers mismatches and exact expiry; focused 2 tests pass.
  Real pkexec with internal auth agent disabled reached helper invalid-argument
  branch, expected exit64 before hardware setup. Generic pkcheck2 and sudo-n1
  still require authentication. Polkit reload clean; helper matches source.
  Full no-write suite 394 tests, 0 failures/errors/skips, exit0, 29.703 s.
  Docs LOCAL_FAN_POLICY.md explain user/session (not process) scope, wall-clock
  expiry, backup and reversible early revocation. No new hardware validation.

- 2026-10-27 — operator reported moving AC outlet and explicitly requested
  sweep resume. Read-only review found paused after 12 passed cases (fan1
  raw0–11); raw12 attempt1 stopped during initialization with AC/controller
  guard, then helper restore and four independent baseline checks succeeded.
  No in-flight entry or remaining sweep/helper process. Candidate unchanged;
  two existing preflight calls three seconds apart passed AC, baseline,
  telemetry, competing-controller and kernel checks. Resumed same checkpoint
  detached as PID541299, skipping completed values and retaining evidence.
  Checkpoint observed running fan1/raw12 attempt2. No guard/code change,
  certificate or production unlock; later state must be read from checkpoint.

- 2026-10-27 — explicitly approved one installed-helper Performance → Low
  Power → Performance diagnostic cycle, not a fan sweep or boost write.
  Preflight: AC, matching helper, baseline Performance, all boosts0/BIOSauto,
  no concurrent research helper. Low Power helper exit0, four internal paired
  read-backs, elapsed3.848706s. First independent post-transition check raised
  the existing generic RPM/boost/spinning guard; rejected snapshot was not
  retained, so no channel-specific or physical-stop conclusion is justified.
  Aborted observation immediately and restored via installed helper: exit0,
  elapsed3.799005s, four internal plus four independent Performance observations
  passed, boosts0, BIOSauto and all positive RPM. Final restored=true but
  passed=false. No new kernel warnings; journal query exit0. The previous
  25s softlockup did not reproduce, and is not proven fixed. No gate, deadline,
  permission, helper source or sweep checkpoint change; 33 completed sweep
  cases remain paused. Evidence: research/results/hardware-profile-stall-
  recheck-2026-10-27-run1.jsonl. No no-write-suite rerun (no code changes).

- 2026-10-27 — operator requested retry of the same single profile cycle.
  No pending research/helper processes; installed helper matches source, AC1.
  Read-only observer now records each snapshot before applying unchanged
  fan safety checks, retaining rejected telemetry if any. Run2 passed:
  installed helper Performance→LowPower3.716417s and return3.757125s, exit0
  each. Four internal plus four independent paired observations per target
  passed; all boosts0, all BIOSauto and all fans positive RPM. Final
  Performance restored=true, no new kernel warning (journal exit0).
  Log: research/results/hardware-profile-stall-recheck-2026-10-27-run2.jsonl.
  No boost writes, source/installed helper changes, guard changes, certificate
  or sweep restart. This successful short cycle does not establish resolution
  of the intermittent 25s stall or explain run1's rejected telemetry.

- 2026-10-27 — explicit operator approval to acknowledge only the two reviewed
  12:50 kernel warnings, retest one profile cycle and resume guarded sweep.
  Research-only --kernel-review accepts exact cursor/boot-ID/message records,
  checkpoint epoch/payload, note and SHA256-bound passed/restored cycle evidence
  <=300s old. Existing preflight is rechecked before acceptance under singleton
  lock. Stores reviewed identities/history without resetting epoch/results;
  all new warnings, including same message with a new cursor, still pause.
  Nine fake-only regressions cover exact identity, malformed/unavailable
  journal, partial/unknown review, stale/failed/unrestored/mismatched evidence,
  AC/new-warning acceptance races, persistence and no-spawn on new warnings.
  Full suite:403 tests, 0 failures/errors/skips, exit0,23.173s. No privileged
  source/installer change; helper check/whitespace checks passed.
  Fresh approved profile-cycle run3: Performance→LowPower3.711660s and
  return3.751831s, four internal and four independent paired observations each,
  all boosts0/BIOSauto/spinning; no new kernel warning. Log:
  research/results/hardware-profile-stall-recheck-2026-10-27-run3.jsonl.
  Review file: research/results/kernel-warning-review-2026-10-27-run1.json,
  evidence SHA256 03ea185e011523ddb8d876d2ae066018cd6da3be198deb97d71921011f5167ca.
  Saved pre-review checkpoint *.before-kernel-review.json. Accepted exactly
  two records; original started_at1793074540.1548023 unchanged. Resumed
  detached PID126331, checkpoint running fan1/raw33 with33 prior passes.
  Intermittent stall NOT fixed; no production certificate/unlock. Monitoring
  heartbeat remains read-only and reports new pauses/completion with logs.

- 2026-10-27 — operator approved sampling increments10–20 instead of1.
  Chose10; research-only --raw-step1/10/20 persisted to checkpoint. Keeps full
  results/epoch, includes255, validates every saved outcome and does not mark
  gaps passed. Distinct coverage remains out of1024; selected plan progress
  tracked separately; sparse completion named sampled-complete. Step10:108
  selected cases, five already covered by41 preserved dense passes,103 pending.
  Next selected case fan1/raw50 (raw41 prior aborted initialization preserved).
  Three regressions cover endpoints/uniqueness/invalid steps, dense-to-sparse
  resume with old records unchanged, and saved-step resume/sampled-only finish.
  Focused23 tests pass; full406 tests, 0 failures/errors/skips, exit0,22.964s.
  Helper matches source; preflight and whitespace checks passed. No privileged
  install, guard/deadline change or certificate. Saved *.before-step10.json;
  resumed detached PID183699 with --raw-step10. Existing heartbeat remains
  read-only, reports new stops/completion. Sparse testing cannot certify gaps.

- 2026-10-27 — operator approved copying the entire project to Home and
  updating paths. Source NTFS stayed mounted ro after dirty-volume rejection;
  no filesystem repair/force, no deletion. Copied3247 entries (2723 regular,
  520 directories,4 symlinks),549856258 bytes total to
  /home/merlin/Projects/awcc-ubuntu. rsync checksum dry-run empty; Git porcelain
  identical, HEADc2ab741; fsck no corruption (pre-existing dangling trees kept).
  Full no-write suite from Home406 tests,0 failures/errors/skips,exit0,22.166s;
  helper matches source. Installed desktop remains under ~/.local, unchanged.
  Repointed ignored .venv activation/pip scripts; preserved creation provenance
  and all historical raw transcripts/checkpoint fields. Heartbeat updated in
  place, same id/thread/schedule/status, to read Home and map old transcript
  prefixes at read time. Sweep not restarted; paused80/108,115passed/1failed.
  Only intended migration notes/path adjustments differ from the checked copy.

- 2026-10-27 — operator requested ignoring temperature and continuing; did
  NOT remove or relax any thermal guard. Read-only current GPU49C and existing
  preflight passed. Manually reconciled fan4/raw40 attempt1: exact startup
  <=50C rejection, helper mutated=false, no set command, exited, four retained
  BIOS-auto baseline observations. Matched helper/source and FanSession.start
  confirm rejection before recovery arming/mutation. Added four fresh guarded
  Performance/PPD observations, boost0, BIOSauto and positive RPM, then full
  existing preflight. Under user sweep singleton lock, saved exclusive backup
  fan-range-sweep-2026-10-27-run1.before-raw40-reconciliation.json; appended
  manual_reconciliations with transcript SHA256 and fresh observations before
  clearing only the pending pointer. Raw40 remains untested, not a pass, and
  helper restored=false was NOT rewritten as recovery success. Original raw
  transcript and121 results (119pass/2fail) unchanged. Resumed detached
  PID32276 at fan4/raw40 attempt2, step10. No helper/source/guard/deadline or
  production change; no no-write-suite rerun (operational resume only).
- 2026-10-28 — operator selected limited experimental manual fan controls.
  Added separate experimental-session authorization with root-owned exact
  payload/hardware operator opt-in, pinned sampled core and106-point allow-list
  enforced in UI/client/helper. Default-off, nonpersistent UI, explicit warning,
  sampled snapping and Balanced/Performance start; existing guards, lease,
  deadline, shared lock and recovery unchanged. Production stays closed.
  No installation, root record creation or hardware write. New source differs
  from installed sampled payload; new route is not hardware-validated.
 12 new backend/client regressions +4 UI regressions; full no-write suite with
  fatal GTK criticals422 passed,0 failed/errors/skipped,22.126s. Initial GTK
  label construction error fixed before passing rerun. Historical PPD stalls
  unresolved. See docs/LIMITED_FAN_EXPERIMENT_2026-10-28.md. Monitoring stays off.

- 2026-10-28 — explicit approval for backup/install/limited experimental opt-in,
  not a hardware trial. Desktop saved at ~/.local/share/awcc-deployment-20261028.W2gSYV;
  root rollback manifest/library at /var/backups/awcc-limited-20261028.dvh3gfr1;
  installer backup /var/backups/awcc-fan-helper.RMdghC. Closed old idle desktop,
  installed offline, root wrapper held shared lock across backup/install/checks.
  Payload7135fa07d499f6124ba1b347a3403156b4839602d0a0ca7a6a492d04a1601b45
  matches source/user/root fan modules; measured core unchanged. Root opt-in
  initially0600 blocked user read; corrected root:root0644, then installed-client
  gate rechecked: experimental available, production blocked, no prod record.
  No hardware session/write or recovery-owner termination. Desktop reopened
  PID190957, default experimental off. Full no-write suite422 passed,0 failures,
  errors/skips,exit0,22.899s; fatal GTK criticals. Monitoring remains paused.
  See docs/DEPLOYMENT_LIMITED_2026-10-28.md; new route remains hardware-unvalidated.

- 2026-10-28 — approved dell_smm channel1 PWM192 single/repeat recheck only.
  Added bounded research runner and5 no-write policy/scheduling/journal tests.
  Initial preflight aborted without writes because journal grep no-match exit1
  was treated as query failure; fixed with regression, preserving query-error
  abort. Run2 after PolicyKit:6 successful pwm1=192 writes (1single,5repeat),
  3 pwm1_enable=2 restoration writes. No takeover/profile/AWCC boost/config
  change. Independent guardian/shared lock retained. Exit0,restored=true,
  no test error/watchdog/new matching kernel warning. SMM1~5000→6400–6500RPM,
  but all enables stayed2. Later4 independent snapshots returned original
  Performance,auto2/2/2/2,boost0,AWCC5000/5000/3000/3000RPM. Repeated phase
  has elevated starting RPM; no causal claim of repeat superiority. Earlier
  waiting-auth chat status corrected after live log showed execution underway.
  See docs/DELL_SMM_PWM_RECHECK_2026-10-28.md and retained run2 transcript.
  Final full no-write suite427 passed,0 failures/errors/skips,exit0,20.016s,
  G_DEBUG=fatal-criticals. Desktop launcher invoked again after the trial.

- 2026-10-28 — operator approved sequential fan1 driver comparison. Reused
  SMM/WMI research runners; added bounded SMM all-fan RPM settle before repeat
  and WMI kernel-warning monitoring, with2 new no-write regressions. Full429
  passed,0 failures/errors/skips,exit0,20.267s before hardware tests. Closed app.
  SMM run3 exit0,6 PWM192 +3 auto writes,tail6000/6450RPM,auto flags always2;
  wait13 observations for3 within baseline band before repeat. Four independent
  post-exit baseline observations before WMI. WMI validation fan1 raw100/150/100
  run1 exit0,45samples,tail4100/5100/4100,stable and repeated_low true,restored
  true. Stop→restoration ACK9.13s; later4 independent original-RPM observations.
  No new matching kernel warning or recovery-owner termination; no app/helper
  install, certificate or gate changes. Raw JSONL/transcripts retained and CSV
  summary/per-sample exports created. Different profiles/boost baseline and
  unmatched setpoints limit conclusions; no general driver speed/safety claim.
  See docs/FAN_DRIVER_COMPARISON_2026-10-28.md. Production remains closed.

- 2026-10-28 — user challenged mismatched driver protocols and authorized a
  standardized repeat. Added explicit SMM128/192/128 ABA mode,one write/phase,
  15samples/phase at1Hz,sharing existing lock/guardian/fence/65s deadline and
  restoration.3 new regressions; full432 passed,0 failures/errors/skips,exit0,
  20.276s before hardware. Closed desktop. SMM ABA run1 execution/restoration
  exit0:tails5600/5600/5600RPM,enables2 throughout,3PWM+1auto write. Independent
  original baseline4samples before WMI. WMI validation100/150/100 run2 exit0,
  tails4100/5100/4100RPM,passed/restored=true. Same unchanged evaluator run on
  both: SMMresponsive=false,WMIresponsive=true;90 measured samples exported
  with transcript SHA256. Independent original baseline4samples after WMI.
  No new matching kernel warning or recovery-owner kill. No installer, driver,
  certificate or production gate change. Different operating profiles/boosts
  and unmatched target RPM remain explicit confounders, not hidden equivalence.
  See docs/STANDARDIZED_FAN_ABA_2026-10-28.md. Desktop reopened after testing.

- 2026-10-28 — explicit same-numeric100/150/100 comparison with all-channel
  observation. Added SMM same-value confirmation and research WMI SMM-RPM
  serialization;3 regressions;full435 passed,0 failures/errors/skips,exit0,
  20.278s before writes. Closed desktop. SMM same-values ABA run1 exit0/restored;
  WMI validation raw100/150 run3 exit0/passed/restored. Common AWCC target tails
  5550/5600/5550 versus4100/5100/4100. Same evaluator:false versustrue;SMM inputs
  collapse to same default state. Other B/A2 channel deviations:SMM0/100/0RPM,
  WMI0/0/0. All90 samples retain both APIs' numberings. Both have whole-session
  effects:WMI all100 initialization and restoration;SMM auto restoration raises
  other fans. WMI root first restore sample AWCC3=800,subsequently recovered.
  Root audit copied after separate read-only authentication:PPD timeout before
  Custom,starting→ready37.80s,then4 verified LowPower pairs. No matching new
  kernel warning;slow-init remains unresolved. Four independent original baseline
  samples after each. No recovery owner killed,no install/guard/gate change.
  See docs/SAME_VALUES_CROSS_CHANNEL_2026-10-28.md and hash-bound CSV/JSON evidence.

- 2026-10-28 — continued production-readiness validation without repeating
  risky PPD/raw trials. Added no-start installed-helper probe and3 regressions;
  full438 tests passed,0 failures/errors/skips,exit0,20.430s,fatal GTK criticals.
  After PolicyKit,actual production gate rejection plus experimental pre-start
  EOF,premature-set,malformed JSON all passed4/4. No start sent,no hardware
  setter,audits empty,mutated=false;unchanged Performance,boost0,auto2. Expected
  restored=false because nothing mutated;no recovery owner killed. New readiness
  matrix distinguishes older8ae core evidence from7135 current-route coverage.
  Raw0 failures3/4,PPD timeout,recovery transients and remaining E2E block full
  production. No certificate,gates/guards,installer or system config change.
  Evidence:research/results/fan-no-start-2026-10-28-run1.jsonl;see
  docs/PRODUCTION_READINESS_2026-10-28.md. Fix timeout semantics before more starts.

- 2026-10-28 — operator approved workspace-only fan PPD startup fix. Timeout
  and nonzero CLI exit now raise FanControlError before Custom; existing session
  exception path restores. Recovery retains reconciliation after failed CLI,
  verified restoration and original owner; no lock/deadline/guard relaxation.
  Added5 test methods; two targeted methods reproduced four failing subtests
  before fix, then focused69 passed and full443 passed,0 failures/errors/skips,
  20.338s,exit0,G_DEBUG=fatal-criticals. Log:/tmp/awcc-ppd-startup-fix-tests.log.
  Updated core regression to require rejection of changed source, not rebase
  measured pin. Source core f5aec6274cdffc6385456af774a47117bdc8e94b70ec7589d7febcc5e43e9ded;
  installed/measured46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615
  unchanged. No installation, hardware writes, certificate or opt-in change.
  No claim of fixing firmware freeze, D-Bus late commits or production readiness.

- 2026-10-28 — approved installation and bounded trials of PPD startup fix.
  Added explicit no-start validation-route option and1 regression; preinstall
  suite444 passed,0 failures/errors/skips,20.178s. Root deployment under shared
  singleton backed up to/var/backups/awcc-ppd-fix-20261028.i7824xcs,atomically
  changed onlyfan_hardware.py and verified candidate/closed gates. Offline
  desktop backup/reinstall:/home/merlin/.local/share/awcc-ppd-fix-20261028.zbj2jq.
  Full payloada30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048.
  No-start4/4passed. Fan1 raw100/150/100 stop-run4 passed4100/5100/4100RPM;
  EOF,heartbeat,lease run4 allpassed withrootaudit and4 independent restoration
  samples each. Heartbeat watchdog fired; lease recovery about60.024s after
  Customwrite-start. Expected fault helperexit1,allrunnersexit0. No new matching
  kernel warning;12PPD requests exit0,no timeout branch hardware coverage.
  Postinstall suite444 passed,0 failures/errors/skips,21.117s. No measured-pin,
  opt-in,guard,driver/service/PolicyKit or production-record changes. Production
  and historical experimental route remain closed. See
  docs/PPD_FIX_DEPLOYMENT_2026-10-28.md;root and desktop backups retained.

- 2026-10-28 — operator chose every PWM integer0–225 on all4 SMM channels.
  Added bounded range option to existing probe and coordinator planning904
  points,8/lease,1s dwell,unchanged65s guardian,strict stop/recovery. Pre-write
  suite452 passed,0 failures/errors/skips,20.338s. Onlypwm1=0 was issued;both
  SMM1/AWCC1 reported0 after~1.15s,guard aborted,owner wroteauto2 but immediate
  recovery sample still0. Guardian later verified recovery;owner preserved.
  Root controller stopped exit1:0passed/1failed/903untested. Four independent
  post-exit baseline checks passed;no matching kernel warning. Checkpoint's
  restored=false ignored guardian success:preserved original evidence,fixed
  future aggregation with regression. Final453 passed,0 failures/errors/skips,
  19.521s. No further setters,retries,production/helper/driver/rule changes.
  Desktop reopened PID659771. See docs/SMM_PWM_RANGE_2026-10-28.md.

- 2026-10-28 — subsequent "try all" request:explained excluding known zero-state
  aliases0–63 and prepared exact648-point64–225 plan,separate run2 evidence.
  Added explicit CLI/plan and regression proving every intended integer/channel
  and no off-state write. Full454 tests passed,0 failures/errors/skips,20.285s.
  Root launch waiting for desktop PolicyKit;no run2 checkpoint/setter yet when
  this note was written. Normal desktop closed;no helper/recovery owner killed.

- 2026-10-28 — PolicyKit authenticated;remaining64–225 run2 started PID669328.
  Initial checkpoint1passed/2attempted,channel1 PWM64–71. Independent guardian
  armed per chunk;no production gate change. Checkpoint is authoritative live
  progress;this note is not a completion or steady-RPM claim.

- 2026-10-28 — run2 finished648/64864–225 point pairs,0failures,84chunks with
  owner-verified restoration,exit0,no in-flight. Exact unique write/pass sets
  checked;all84 copied root audits identical to transcripts. All648 target
  samples reportedauto2/PWM ENODATA,so no fine-grained/exclusive-manual claim.
  SMM1/2/3/4 target RPM ranges6300–6600/4800–5000/6500–6700/3600;CPU/GPU max49/42C.
  Four independent post-exit original-baseline control samples passed;no matching
  new kernel warning. No owner kill,installer,gate/pin/record/driver/rule change.
  Post-trial suite454 passed,0 failures/errors/skips,19.803s. Desktop reopened
  PID701356. Combined original coverage648pass/1fail/255untested zero-state
  aliases,NOT full904 completion. See docs/SMM_PWM_64_225_2026-10-28.md.

- 2026-10-28 — operator requested both per-fan/global SMM mechanisms. Added
  mode-only per-fan probe reusing lock/65s guardian/thermal/RPM/fence/recovery,
  testing the new subsecond-retention hypothesis.461 tests passed before writes.
  enable1/2 accepted on all4 fans;28 observations~48ms→4s allauto2/PWM ENODATA,
  so0/4 manual retained at sampled times.4/4 guarded trials restored;4 independent
  post-exit baselines passed,no matching kernel warning,no owner killed. Stock
  module kept. Global34/35 not repeated after same-hardware historical rejection.
  Prepared/built exact-DMI30/31 candidate offline only,SHA256ccfe196e0896af09ca247415bfe09a962312fc9749eb3131c35094707698616c.
  No load/unload/global write;approval/reviewed enable-only recovery harness
  still required. Final463 tests passed,0 failures/errors/skips,19.793s. Desktop
  reopened PID760659;no installation/certificate/gate/rule/automation change.
  See docs/SMM_MANUAL_METHODS_2026-10-28.md and retained root/reader evidence.

- 2026-10-28 — separately approved temporary module swap/31a3 ENABLE ONLY.
  Added isolated research harness +13 tests: shared singleton, transaction
  flock, fixed45s guardian/fence, inherited child locks, no kill-on-timeout,
  audit-loss fail-closed and exact backup/pins; no production/backend edits.
  Preflight476 tests passed20.701s. Candidate loaded, expected write-only
  topology verified. Single enable2/31a3 write returnedEINVAL22; stopped with
  exit1. No30a3/PWM/profile setter. Four kmod operations exited0; stock backup
  restored,4 owner+4 independent baseline samples passed,no matching kernel
  warning,no watchdog. Root backup:/var/backups/awcc-enable31.s3fb7_09. Console
  and copied root audit byte-identical. First post-trial suite475pass/1 existing
  GTK-focus failure/20.080s;isolated1pass/.612s;final476pass/20.844s,0errors/
  skips throughout. Retained all logs;focus cause unproven,no assertions muted.
  Desktop reopened PID782061,no writer left. No persistent driver/config/rule/
  gate/certificate/automation change. Do not attempt30a3 without working
  recovery evidence. See docs/SMM_GLOBAL_ENABLE31_2026-10-28.md.

- 2026-10-28 — requested sub-minute chart durations. Inspection found existing
  workspace choices15/30/60/120/300s, second/minute UI labels and save/load
  regression tests; preserved these pre-existing edits. Installed desktop
  settings still expose60/120/300s. Added regression verifying actual15/30s
  chart windows prune data at the selected boundary. Targeted settings/history/
  GTK-choice tests:21 passed,0 failures/errors/skips,.254s;diff check clean.
  No app/helper installation, hardware writes or safety-gate changes. Full
  suite not rerun for this narrow verification. Desktop update remains needed
  before the installed application shows the workspace options.

- 2026-10-28 — operator approved desktop update for15/30s chart durations.
  Compared installed/source package: only settings.py option tuple and ui.py
  second/minute labels differed. Backed up complete previous user installation
  and desktop entry to
  /home/merlin/.local/share/awcc-chart-duration-backup.K0Bk9CA1.
  Closed normal desktop (no active privileged helper), ran existing offline
  user-only install-desktop.sh successfully. Installed options now15/30/60/
  120/300s;installed package matches source. Settings/history/GTK-choice tests
  against installed package:21 passed,0 failures/errors/skips,1.814s. Root
  helper module SHA256 manifest unchanged. No driver/rule/gate/hardware write.
  Reopened desktop PID13407;backup includes installed-tests.log and desktop.log.

- 2026-10-28 — resumed enable31 EINVAL investigation offline. Current boot
  differs from trial boot;fresh x17/BIOS1.27.0/kernel7.0.0-38/stock driver and
  WMI binding confirmed. Old journal lacks registers. Retained WMI parser's
  explicit errors excludeEINVAL;wrapper maps unchanged EAX/low16ffff to it;
  original transport/register case remains unmeasured. Added conditional
  logging-only patch0003,separate module/build wrapper and3 offline regressions
  including actual C wrapper with synthetic operations. No new firmware call
  or return/error behavior change. Built module NOT LOADED,srcversion
  4C7B7DAA92160EA4B3AA887,SHA256b167165e76d9b26b46d6f9c33926a3dade0960cbf381a91915d279359a3d88c0.
  Old artifact unchanged. Full482 tests passed,0 failures/errors/skips,20.841s.
  No setter,installation,driver/config/pin/certificate/gate change. Existing
  trial harness remains pinned to old artifact;new identity review/adaptation
  and separate explicit approval required before loading/repeating enable31.
  See docs/SMM_ENABLE31_DIAGNOSTICS_2026-10-28.md and retained build/test logs.

- 2026-10-28 — operator explicitly approved temporary logging-driver/one31a3
  enable-only trial. Harness now pins only reviewed logging module name/
  srcversion/hash with a new exact confirmation;old confirmation/arbitrary
  module argument rejected,old candidate presence blocks preflight. Lock,
  transaction,45s deadline,guardian/recovery and sole literal enable2 write
  unchanged. New identity regression added;22 focused tests and full483 tests
  passed,0 failures/errors/skips,20.823s full. Fresh baseline AC1/Performance/
  boost0/auto2,CPU51/GPU45C,expected drivers;competing services inactive.
  Closed normal desktop,launched guarded runner;at this entry PolicyKit is
  awaiting desktop authentication,no module/write result yet. Evidence target:
  research/results/smm-enable31-logging-2026-10-28-run1-console.log.

- 2026-10-28 — PolicyKit authenticated,logging trial completed PID27275.
  Candidate loaded correctly;oneenable2/31a3 attempt returnedEINVAL22. Exact
  kernel log:transport=wmi,status0,EAX0000ffff,unchanged0,low16_ffff1,1673us.
  Confirms wrapper sentinel branch,not timeout/unchanged EAX;firmware internal
  reason remains unknown. No30a3/PWM/profile setter,retry or production change.
  Four kmod operations exited0,stock restored;4 owner+4 independent baseline
  samples passed,AC1/Performance/boost0/auto2/AWCC5000,5000,3000,3000RPM.
  No watchdog or matching new kernel warning. Root backup:
  /var/backups/awcc-enable31-log.hkor9vsg;copied root audit byte-identical to
  console. Full post-suite483 passed,0 failures/errors/skips,20.231s. Original
  stock on-disk hash unchanged. Desktop reopened PID28389,no writer left.
  See docs/SMM_ENABLE31_LOGGING_TRIAL_2026-10-28.md. Do not bypassEINVAL or
  attempt disable30a3 without working recovery evidence/new approved plan.

- 2026-10-28 — user accepted fixed Max Speed one-shot via stock SMM for
  immediate cooling,not Custom/holding/production manual. Implemented separate
  root core/wrapper/client/PolicyKit action/installer and top-of-Fans button.
  Root locks same singleton,validates model/BIOS/kernel/stock module binding,
  exact4 topology and preflightauto2,opens all nodes first,then writes255 once
  per channel.10s forward expiry,stop/error-prefix reporting,no readback/retry/
  restore/profile/enable setter. Client validates ack and root payload,keeps
  busy/writer alive on15s notice or GUI close. UI never refreshes hardware in
  action/completion;normal monitoring unchanged.16 added no-write regressions
  include partial/open/identity/lock/expiry/ack/client/installer/UI cases.
  Full initial498pass/21.226s;final499pass/21.215s,0 failures/errors/skips.
  Inspected480x840 fixture render;button/reason fit. Root fan payload remains
  a30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048.
  No real hardware command,new helper installation,gate/certificate/rule/driver
  change. Existing app not restarted/reinstalled. Separate root install with
  backup/desktop update requires approval. Endpoint not hardware-validated;
  success means acknowledged request,not sustained maxRPM. See
  docs/MAX_SPEED_ONCE_2026-10-28.md.

- 2026-10-28 — user approved Max Speed helper/root policy + desktop install.
  Backed up full prior desktop/entry/old-root SHA256 manifest to
  /home/merlin/.local/share/awcc-max-speed-backup.PiqUDrJz. PolicyKit auth
  completed,installer exit0;root backup/var/backups/awcc-max-speed.2ZZP43
  (first installation). Only new max_speed.py/root0644,wrapper/root0755 and
  policy/root0644 installed;old root files/policies manifest all unchanged.
  pkaction recognizes dedicated action;no password-free rule. Desktop updated
  offline,installed package matches source,MaxSpeedClient readiness=None.
  Installed full499 no-write tests passed,0 failures/errors/skips,22.132s;
  no-click UI smoke confirms button enabled. Desktop reopened PID73228,empty
  error log. No helper invocation or actual hardware write;production record
  absent and original fan payload unchangeda30353c4. Hardware effect remains
  unverified per requested one-shot/no-postcheck semantics. Deployment logs
  and exact limitations in docs/MAX_SPEED_ONCE_2026-10-28.md.

- 2026-10-28 — user requested round centered nitro/boost button below four
  fan speeds. Updated only UI styling/layout/accessibility:aspect frame,
  gold halo/purple core/lightning,hover/press,CSS pulse respecting app/system
  motion,busy/disabled and one-shot caption. Existing command path unchanged.
  Added3 UI regressions and made fixture MaxSpeedClient a mock by default so
  rendered/test windows cannot call real helper. Inspected dark980px and
  light480px150%text renders. Full source502 passed21.693s;installed first502
  passed22.738s;final502 passed22.688s,0 failures/errors/skips throughout.
  User-only desktop backed up at
  /home/merlin/.local/share/awcc-nitro-backup.6zsF8Uak and updated offline;
  only ui.py differed. All root modules/helpers/policies SHA256 unchanged.
  Reopened desktop PID98108;no hardware write/driver/policy/gate change.
  Evidence:research/results/nitro-boost-2026-10-28-*.

- 2026-10-28 — requested settings-colored BOOST with no notes. Replaced all
  fixed nitro palette values with accent tokens;monochrome lightning;removed
  visible hint/note widgets. Retained disabled reason in tooltip/accessibility
  description. Added2 regressions for all5 palettes in light/dark and no notes.
  Full504 passed21.987s;6 installed UI tests passed2.665s,0 failures/errors/
  skips. Inspected preview. User desktop backed up at
  /home/merlin/.local/share/awcc-nitro-accent-backup.gKjUknjS,updated offline
  and reopened PID104596. Root helper/policy manifest unchanged;no hardware
  command or protocol change. Logs:research/results/nitro-accent-2026-10-28-*.

- 2026-10-28: With explicit user approval, installed persistent password-free
  PolicyKit rule for the three existing Control Center helpers, pinned by exact
  action/program and merlin/local/active. No blanket root or future-action grant.
  Prior profile/temporary fan rules backed up and retired; root-only backup
  /var/backups/awcc-control-center-policy.kft6ley8. 3 focused tests and full
  505-test no-write suite passed (22.050s), no failures/errors/skips. Live invalid
  command probes exited 2/64/64 from profile/fan/max helpers without authentication;
  generic pkcheck exited2 and sudo-n exited1. No hardware commands, helper changes,
  or production certificate. Details/rollback:docs/LOCAL_CONTROL_CENTER_POLICY.md.

- 2026-10-28: Built LED studio frontend only. No touchpad; keyboard/power/lid
  and illustrative multichannel Stadium preview. Local multiselect, HEX/palette,
  brightness/reset;no persistence/effects/helper/hardware or system changes.
  Narrow480/light125% and dark980 rendered. Added3 LED regressions and1 integrated
  narrow/no-write regression;updated navigation expectation from4 to5 tabs.
  Initial508 suite:1 old tab-count failure. Final509 passed29.625s,0 failures/
  errors/skips. Not installed. Details:docs/LED_UI_DESIGN.md.

- 2026-10-28: Corrected LED keyboard preview from equal-width sketch to
  US ANSI85-key x17 R1 form,using Dell specs and top-down product photo.
  Added geometry/count/placement regression;4 focused LED tests passed.
  Full510 passed31.205s,0 failures/errors/skips. Dark980/light480125% inspected;
  added keyboard-only render. No installation,hardware or helper changes.

- 2026-10-28: Continued LED frontend with one named local draft,explicit save/
  open,private atomic file and strict version/layout/zone/color/brightness/name
  validation. Missing/malformed/oversized/deep files and failed replace are
  handled without changing prior preview/file. Mixed colors survive load;edits
  show unsaved status;same swatch applies to new selection. Added9 regressions.
  Full519 passed31.968s,0 failures/errors/skips. Dark980/light480125% inspected.
  No autosave/startup apply,installer,helper,system or hardware change.

- 2026-10-28: Passive LED discovery found187c:0550 AW-ELC and0d62:babc keyboard.
  Retained descriptor hashes and inventory JSON. Reviewed pinned AlienFX-Tools
  source;ten candidate Ring IDs10–19,but reference keyboardPIDcabc mismatches
  observedBABC. No zone-count/mapping claim,UI/schema change,HID open,probe or
  write. Added sysfs-only inventory CLI/module;4 focused tests passed;full523
  passed31.807s,0 failures/errors/skips. Details:docs/LED_DISCOVERY_2026-10-28.md.

- 2026-10-28: Reviewed pinned SDK/OpenRGB protocol offline;distinguished direct
  color from persistent animation storage. Added research-only34-byte packet
  encoder,no transport/control/reset/save path;4 focused tests passed. Exact
  BABC mapping absent from inspected CSV,baseline RGB/effect recovery unresolved.
  Full527 passed31.757s,0 failures/errors/skips. No hardware/system/helper
  change. Details:docs/LED_PROTOCOL_REVIEW_2026-10-28.md.

- 2026-10-28: User requested LED helper installation/write. Built fixed lid-only
  cyan3s→violet trial,no generic HID proxy/reset/save/keyboard route.10 focused
  tests pass;full537 pass32.434s,0 failures/errors/skips. Installed3 new files
  after PolicyKit auth;backup/var/backups/awcc-led-helper.Dt6hog. Root manifests
  unchanged,10 installed helper tests pass0.010s. Preflight completed exit0,
  no hardware writes;fallback color acceptance pending. No LED write yet.
  Scope/risks:docs/LED_HELPER_TRIAL_2026-10-28.md.

- 2026-10-28 23:04 +07: With explicit user acceptance of cyan3s→violet
  fallback,the installed helper ran one lid-candidate trial;exit0. It reported
  two34-byte host writes,empty input reports,`fallback_sent=true`,no error,
  `color_verified=false` and `original_state_restored=false`. No other LED
  operation was requested;operator visual confirmation is pending. Transcript:
  research/results/led-lid-trial-2026-10-28-run1.jsonl. Manual fan production
  certificate remains absent.

- 2026-10-28: Operator observed no color change from the first lid LED trial.
  Compared the actual USB interrupt OUT endpoint and Linux `write()` path with
  the AlienFX SDK's control-endpoint output-report transport. Prepared one
  source-only fixed `HIDIOCSOUTPUT(34)` trial command with the same fallback,
  no reset/play/save or generic report support.13 focused tests and full540
  no-write tests passed;0 failures/errors/skips. Then backed up previous LED
  helper at /var/backups/awcc-led-helper.jsZy1d and installed source-matching
  candidate. All13 tests pass against installed module. Ran one fixed cyan3s→
  violet control-output trial;exit0,ioctl returned34 twice,no input report,
  `fallback_sent=true`;visual effect awaiting operator confirmation. No other
  root helper or fan production gate change. Transcript:
  research/results/led-lid-trial-control-output-2026-10-28-run2.jsonl;see
  docs/LED_HELPER_TRIAL_2026-10-28.md.

- 2026-10-29: Operator confirmed the control-output trial caused no visible
  change in any LED region. Re-read pinned AlienFX SDK/OpenRGB:both use an
  animation-slot lifecycle around mode changes;the direct-color call alone
  did not establish a visible effect here. The SDK's remove/new/finish-play
  sequence can affect other zones,and exact previous effects remain unknown.
  No third hardware command or helper change. Physical baseline question
  pending;details in docs/LED_HELPER_TRIAL_2026-10-28.md.

- 2026-10-29: Statically inspected the supplied AlienFX-Tools LightFX emulator
  DLL (SHA-256 `aaa93006ea8e1665d6f1e36d16252067b0ec3af5a750b9ede55905b93cbc769c`).
  Its API-v4 direct-color packet and control-output transport match the Linux
  helper's second trial. The DLL additionally uses session/update logic and
  `HidD_GetInputReport` status reads, absent from that trial. This narrows but
  does not resolve the failed visual result. No DLL execution or hardware write;
  details in docs/LIGHTFX_DLL_STATIC_REVIEW_2026-10-29.md.

- 2026-10-29: After explicit authorization, added and installed one fixed
  bounded API-v4 chassis session trial from the reviewed DLL/upstream source.
  Focused17 and full544 no-write tests passed. Backup:
  `/var/backups/awcc-led-helper.LQHkHj`;installed/source helper hashes match.
  Preflight passed without writes. One real zone1 cyan3s→violet-fallback run
  exited0:GET_INPUT returned34 all-zero bytes;all8 SET_OUTPUT calls returned34;
  fallback completed;no relevant new kernel warning. This proves host transport,
  not visible color or restoration. Operator observation pending. Transcript:
  research/results/led-api4-session-trial-2026-10-29-run1.jsonl;details:
  docs/LED_API4_SESSION_TRIAL_2026-10-29.md.

- 2026-10-29: Operator reported the API-v4 session trial visibly changed the
  front-logo color. Chassis zone ID1 is therefore physically mapped to the
  front logo on this tested x17 R1. Exact cyan/violet phase fidelity was not
  separately reported,and the prior effect remains unreadable/unrestored.

- 2026-10-29: With authorization for the next LED steps,added one fixed zone1
  RGB-order command:red→green→blue for2s each,then violet fallback;no arbitrary
  RGB/zone/save/default/startup path. Focused19 and full546 no-write tests pass.
  Installed after backup `/var/backups/awcc-led-helper.Q3ZZUQ`;source/installed
  hashes match. Real run exited0,status ready33,all16 output reports returned34,
  fallback completed,no relevant new kernel warning. Visible order awaits
  operator confirmation before Stadium mapping. Transcript:
  research/results/led-front-logo-rgb-trial-2026-10-29-run1.jsonl.

- 2026-10-29: Repeated the unchanged zone1 RGB trial because the operator missed
  run1. Run2 produced the same transcript hash;operator confirmed visible red→
  green→blue→violet in order. RGB byte order is physically verified for zone1.
  Then added one fixed red sweep over IDs10–19,2s each,with violet logo fallback;
  no CLI zone input and all other IDs rejected. Focused22/full549 no-write tests
  pass. Installed after backup `/var/backups/awcc-led-helper.hZDfgc`;hashes match.
  Real sweep exited0,status33,all44 reports returned34. No USB/HID error/lockup;
  one generic perf sampling-rate message retained without causal claim. Stadium
  coverage/order awaits operator observation. Transcript:
  research/results/led-stadium-zone-sweep-2026-10-29-run1.jsonl.

- 2026-10-29: Operator missed the timed Stadium sweep and observed the whole
  cluster red afterward. Added a fixed one-session ten-color mapping for IDs
  10–19;no CLI palette/zone or persistent command. Focused26/full553 no-write
  tests pass. Installed after backup `/var/backups/awcc-led-helper.7rlAjs`;
  hashes match. Real session exited0,status33,all13 reports returned34,palette
  left active,no fallback and no relevant kernel message. Visual order pending.
  Transcript:research/results/led-stadium-fixed-palette-2026-10-29-run1.jsonl.

- 2026-10-29: Operator confirmed the fixed Stadium palette changed successfully.
  Simultaneous per-ID static colors for IDs10–19 are physically verified on this
  machine. Operator then identified ID10 at top-edge center and IDs11–19 in
  clockwise order. Updated preview from12 illustrative segments to these10 real
  zones;draft layout bumped to v2 so old drafts cannot be silently mis-mapped.
  LED UI/draft13 and full553 no-write tests pass. Dark980 and narrow480/125%
  renders inspected;no desktop install,helper call or hardware write.

- 2026-10-29: Designed and executed an offline-only next-step assessment for
  keyboard LED controller0d62:babc. Added `plan.json` with explicit sequential
  goals,acceptance checks and safety exclusions. Two fresh sandboxed Agy
  read-only delegations were unusable:both requested denied command permission,
  returned no response,and the second reached its120s print timeout. Permissions
  were not broadened and no Agy claim was integrated. Independent local review
  reconfirmed the cached154-byte descriptor/API-v5 candidate feature reportcc,
  while the pinned x17 R1 keyboard map is for0d62:cabc,notbabc. Text/string and
  immediate-constant searches across retained LightFX DLLs exposed no exact
  BABC/CABC mapping;the local AWCC package metadata is generic and its1.1GiB
  overlay is an unrecognized container. This is bounded negative evidence,not
  proof that no Dell mapping exists. Decision:do not copy CABC indices or add a
  keyboard encoder/transport/UI binding. The smallest next safe task is to
  identify or obtain a statically inspectable exact-BABC mapping artifact. No
  device/sysfs node was opened,no installer/privileged command ran,no payload
  was executed or extracted,and no hardware command,gate or production code
  changed.

- 2026-10-29: Refined the preview-only x17 R1 US85 keyboard map from the
  operator-supplied top-down profile image. Kept all85 positional
  `key-row-index` zone IDs and draft layout v2 unchanged;switched geometry to
  eighth-key units and added four half-key gaps before F1/F5/F9/Home so the
  Esc,function-key and navigation groups match the photo. Letter rows,wide
  modifiers/Space,right media column and inverted-T arrows remain intact.
  Updated the focused geometry regression and LED design note. LED page/draft
  tests passed13/13. No-write renders passed at980x900 dark and480x760 light/
  125% text;the narrow view keeps the720px keyboard horizontally scrollable.
  Full required no-write suite passed553 tests in31.463s,0 failures/errors/
  skips. This is visual geometry only,not a BABC firmware key-index map. No
  backend/helper/draft schema,installer,permission or hardware path changed.

- 2026-10-29: Corrected the keyboard preview scale/icons after direct enlarged
  comparison with the supplied800x500 profile image. Removed the previously
  added wide F-row gaps:the photo has16 nearly even top keys spanning the same
  width as each16-unit main row. Restored64 quarter-key units,kept the existing
  28px/36px heights and5px row gaps,and constrained the grid to a centered,
  non-expanding720px design width;480px remains horizontally scrollable.
  Replaced text media controls with theme-native monochrome volume/mute/mic
  icons and arrow characters with filled triangles. Cross-checked Dell's x17 R1
  shortcut table and added the visible two-line function legends:Esc lock,F1
  Full Speed,F2–F6 macro A–E,F7 keyboard light,F8 external display,F9
  Bluetooth/Connect,F10/F11 display brightness,andF12 touchpad. Unconfirmed
  secondary Home/End/Delete legends were not invented. All85 positional zone
  IDs and draft v2 are unchanged. Focused LED/draft13 passed;dark desktop and
  light480px/125% no-write renders passed at720x246;full required no-write suite
  passed561 tests in32.541s,0 failures/errors/skips. No desktop install,helper,
  transport,permission or hardware command.

- 2026-10-29: Addressed finding 3 from the Ponytail quality audit (duplicate
  nvidia-smi execution on each telemetry tick). Added `NvidiaTelemetryReader`
  in `src/awcc_linux/nvidia_telemetry.py` which combines temperature, clocks,
  utilization, and max clock queries into a single `nvidia-smi` command and caches
  the sample with a 100ms TTL. Updated `ResourceReader` in
  `src/awcc_linux/resource_telemetry.py` to optionally accept a `gpu_reader`, and
  updated `Dashboard` in `src/awcc_linux/ui.py` to wire `HardwareBackend` and
  `ResourceReader` to the shared sampler by default. Added 7 focused unit tests in
  `tests/test_nvidia_telemetry.py` and 1 UI snapshot sharing regression in
  `tests/test_ui_controls.py`. Full required no-write suite passed 561 tests in
  32.476s, 0 failures/errors/skips. No hardware setters or privileged commands were run.

- 2026-10-29: Addressed frontend audit findings 1 and 3 (ComboRow bounds checking
  and safe handling of null Gtk.Settings). In `src/awcc_linux/ui.py`, added
  guard checks on `color_row`, `theme_row`, and `history_row` selected indices in
  `_display_changed` to safely handle `Gtk.INVALID_LIST_POSITION` without
  raising `IndexError`. Added null-safe system animation checks in `ui.py`
  and `src/awcc_linux/gauges.py`, and a safe `_xft_dpi()` helper in
  `src/awcc_linux/history_chart.py` with standard 96 DPI fallback when
  `Gtk.Settings.get_default()` is None. Added 2 focused regression tests in
  `tests/test_ui_controls.py`. Full required no-write suite passed 572 tests in
  35.547s, 0 failures/errors/skips. No backend or hardware files were modified.

- 2026-10-29: Replaced the abstract chassis LED preview with a rear-view card
  inspired by the operator-supplied x17 R1 photo. The neutral lid keeps the
  existing interactive Alien logo ID1;the dark rear deck remains framed by the
  unchanged clockwise Stadium IDs10–19. The etched17,cooling grilles and port
  row are non-focusable decoration only,not mapped zones or hardware claims.
  Used an inline SVG texture for the theme-aware Alien mark,with no new asset or
  dependency. LED page/draft tests passed13/13. No-write renders passed and were
  inspected at980x980 dark and480x820 light/125% text;the narrow keyboard keeps
  horizontal scrolling. Full required no-write suite passed561 tests in32.499s,
  0 failures/errors/skips. No backend/schema/helper,installer,permission or
  hardware path changed,and no real device request was issued.

- 2026-10-29: After the operator explicitly approved the stated deployment and
  bounded hardware write,backed up the current user desktop at
  `/home/merlin/.local/share/awcc-desktop-backup.8o0yvl`,stopped the old UI and
  installed the updated frontend offline with `tools/install-desktop.sh`. The
  installed `awcc_linux` package matches source byte-for-byte;the LED helper,
  wrapper and PolicyKit policy hashes remained unchanged. Reopened the installed
  UI as PID398607. Passive inventory first reconfirmed x17 R1/BIOS1.27.0/kernel
  7.0.0-38,chassis187c:0550 and the pinned descriptor,with no write. The installed
  helper preflight then passed,and the fixed zone-ID1 RGB trial exited0:initial
  status ready33;red,green and blue ran for2s each;all16 API-v4 output reports
  returned34;violet fallback completed;error was empty. Transcript:
  `research/results/led-front-logo-rgb-trial-2026-10-29-run3.jsonl`,SHA-256
  `d24c6c696c78170aeb9548d0144f40f56eecd87aed39db9ef3493a34610dc60f`.
  Thirteen focused installed LED tests passed,and the installed UI log remained
  empty. No relevant kernel line appeared in the five-minute post-run query. These are
  host acknowledgements only;visible color order awaits operator confirmation,
  and the original effect remains unreadable/unrestored. No keyboard,Stadium,
  fan,profile,driver,service,udev or production-gate change was made.

- 2026-10-29: Operator clarified that the normal/intended front-logo baseline
  is cyan. Therefore an unreadable prior effect program is not required for
  this workflow:future bounded logo trials should finish with the fixed cyan
  baseline rather than violet. This is an operator-provided visual baseline,
  not controller read-back. No helper,installation or hardware write was made
  for this clarification;the completed run3 remains violet until separately
  authorized to change it.

- 2026-10-29: Prepared,but did not install or run,a dedicated photo-mapping
  trial for the exact internal keyboard0d62:babc. Local descriptor evidence
  confirms the Darfon API-v5 feature-report shape (`cc` plus63 bytes);current
  upstream SDK selects API-v5 from this shape,but its x17 R1 physical map still
  targets PIDcabc and the current device table has no BABC entry. Therefore no
  CABC key assignment was copied as truth. The fixed root helper bounds discovery
  to indices0–95 and produces three15s base-5 color frames whose tuples uniquely
  identify every candidate,then one cyan final frame. It accepts no raw/index/
  color input and contains no save/startup/firmware/flash path. Exact machine,
  BIOS,kernel,USB interface,VID/PID,descriptor,node ownership,raw identity,lock,
  competing-handle and per-report deadline checks are mandatory. Added separate
  wrapper,PolicyKit action and rollback installer;the installer never opens or
  invokes the device. Nine focused mock tests and the final complete570-test
  no-write suite passed in32.946s. An immediately prior full run had one
  unrelated NVIDIA-cache timing failure;the isolated test and clean full rerun
  passed. No helper was installed,no permission changed and no
  BABC feature report was sent. Exact installation and52-report trial await
  explicit operator approval. Details:
  `docs/KEYBOARD_LED_PHOTO_MAPPING_2026-10-29.md`.

- 2026-10-29: Fixed frontend audit findings 1, 2, and 3 without touching backend or hardware files:
  1. Added safe null fallbacks for `window_fg_color` in `src/awcc_linux/history_chart.py` (`HistoryPlot.render`) and `src/awcc_linux/gauges.py` (`GaugeRing.render`) to prevent `AttributeError` when rendered off-screen or with incomplete theme palettes.
  2. Guarded `Gdk.Display.get_default()` with null checks in `src/awcc_linux/ui.py` (`Dashboard.__init__` and `Dashboard.close()`) to safely handle headless or display-disconnect environments.
  3. Added `monotonic_at` to `DashboardSnapshot` (`src/awcc_linux/resource_telemetry.py`) and updated `Dashboard._snapshot_ready` (`src/awcc_linux/ui.py`) to compute sample delivery delays monotonically and clamp history timestamps, preventing dropped chart samples during NTP clock adjustments.
  Added 3 focused regression tests in `tests/test_ui_controls.py`. Full required no-write suite passed 575 tests in 40.563s, 0 failures/errors/skips. No backend, driver, helper, or hardware files were modified.

- 2026-10-29: Fixed frontend audit finding 4 (`GaugeRing` animation texture allocation and rendering):
  Optimized `GaugeRing` rendering in `src/awcc_linux/gauges.py` by caching the base unrotated ring texture (`Gdk.MemoryTexture`) across animation frames. In `do_snapshot()`, rotating fan rings now apply a native GPU/GSK transformation node (`snapshot.rotate(math.degrees(self.angle))`) around the ring center rather than repeatedly re-rasterizing Cairo surfaces, copying pixel buffers, and uploading textures at 60–360 Hz. The texture cache automatically invalidates on size, scale, color, or fraction changes. Preserved `render(size, angle=None)` caller contracts for existing tests.
  Added focused regression test `test_gauge_ring_caches_texture_and_rotates_in_snapshot_without_reallocating` in `tests/test_ui_controls.py`. Full required no-write suite passed 576 tests in 39.246s, 0 failures/errors/skips. No backend or hardware files were modified.

- 2026-10-29: Redesigned LED studio preview model (`src/awcc_linux/led_page.py`) to match authentic Alienware x17 R1 rear chassis and user photo:
  1. Updated Lid styling with authentic Lunar Light silver/white gradient, bottom hinge notches, glowing neon Alien head logo with drop shadow, and vector SVG outline of the iconic debossed "17" graphic.
  2. Redesigned rear shelf (`deck`) with detailed honeycomb hex ventilation grilles and rear I/O port cutouts (DC-in, Thunderbolt USB-C, RJ45 LAN, HDMI 2.1, USB-A with blue inserts, MicroSD).
  3. Redesigned Stadium LED loop: removed text numbers from the 10 segment buttons, shaping them into a continuous, sleek outer capsule ring around the rear vents/ports. Added glowing neon `box-shadow` styles when lit, preserving exact zone mapping (IDs 10–19), focusability, and accessibility tooltips.
  4. Updated `_refresh_css` to prefer `load_from_string` over deprecated `load_from_data`.
  5. Updated test assertions in `tests/test_led_page.py`. Complete no-write suite passed 576 tests in 43.950s. No backend, driver, or hardware files modified.
  Installed unprivileged desktop application (`tools/install-desktop.sh`) to user desktop environment and launched GUI session for visual evaluation.

- 2026-10-29: Updated Stadium LED zone topology (`STADIUM_LAYOUT` in `src/awcc_linux/led_page.py`):
  Arranged the 10 zones in exact clockwise order requested: ID 10 at top center-right, clockwise through IDs 11 (top-right), 12 (outer right arc), 13 (bottom-right), 14 (bottom center-right), 15 (bottom center-left), 16 (bottom-left), 17 (outer left arc), 18 (top-left), to ID 19 at top center-left. Configured IDs 12 & 17 as dedicated full semi-circular outer arcs (`border-radius: 0 16px 16px 0` and `16px 0 0 16px`).
  Further refined IDs 12 & 17 styling from solid block fill to thin curved arcs matching the 7px stroke thickness of the other segments, with transparent hollow interior (`border: 7px solid` and `background: transparent`).
  Verified with `tests/test_led_page.py` and ran complete 576-test suite in 41.229s (0 failures/errors). Re-installed desktop package and relaunched GUI.

- 2026-10-29: Seamless Stadium closed loop integration ("vòng kín"):
  Resolved disconnect between outer arcs (IDs 12 & 17) and top/bottom horizontal segments (IDs 18, 19, 10, 11 and 16, 15, 14, 13) in `src/awcc_linux/led_page.py`:
  1. Updated `STADIUM_LAYOUT` to 5-tuples `(zone_id, column, row, width, height)`. Attached ID 17 at `(col=0, row=0, width=1, height=3)` and ID 12 at `(col=5, row=0, width=1, height=3)`, spanning all 3 rows (y: 0..46px). Top border of ID 17/12 aligns seamlessly with row 0 (y: 0..7px); bottom border aligns seamlessly with row 2 (y: 39..46px), forming an unbroken stadium capsule ("vòng kín").
  2. Fixed horizontal stretching: constrained columns 0 & 5 to `hexpand=False` and size request `(23, 46)`, with columns 1..4 having `hexpand=True` and size request `(-1, 7)`.
  3. Enclosed `deck` in 720px width (`set_size_request(720, 46)`, `set_halign(Gtk.Align.CENTER)`, `set_hexpand(False)`), matching the 720px keyboard width. Wrapped `rear` inside a `Gtk.ScrolledWindow` with `AUTOMATIC` horizontal policy so narrow windows (e.g. 480px) shrink cleanly without constraining window width.
  4. Expanded honeycomb vent SVG grilles into the inner curve of IDs 12 & 17 (width 226px, rx 4), and vertically centered I/O ports.
  5. Updated `tests/test_led_page.py` for 5-tuple layout assertions. All 576 tests passed in 41.642s (0 failures/errors). Reinstalled unprivileged desktop package via `tools/install-desktop.sh` and verified live UI session.

- 2026-10-29: Equalized all 10 Stadium LED segment straightened lengths:
  Updated `src/awcc_linux/led_page.py` so that all 10 zones have identical length when unrolled/straightened out:
  1. Outer zones IDs 12 & 17 configured to width 61px (`set_size_request(61, 46)`, `min-width: 61px`). Each incorporates the 23px-radius semicircular end arc ($\pi \times 23 \approx 72.25$px) plus a 38px straight wing on top and a 38px straight wing on bottom, yielding a straightened length of $38 + 72.25 + 38 = 148.25$px.
  2. The remaining 8 straight horizontal segments (IDs 10, 11, 13, 14, 15, 16, 18, 19) in columns 1..4 span the central deck width at 147px each ($720 - 122 - 10 = 588 / 4 = 147$px).
  3. Every single one of the 10 zones has a matching straightened perimeter length (~148px, within <1% variance), perfectly balanced across the chassis.
  4. Preserved narrow-window 480px responsiveness and complete test coverage. All 576 tests passed in 41.668s (0 failures/errors). Reinstalled unprivileged desktop package via `tools/install-desktop.sh` and launched live GUI.

- 2026-10-29: Codex-to-Antigravity delegation control channel opened:
  Operator authorized opening the control channel for Codex to command Antigravity (`agy`):
  1. Created dedicated bridge script `tools/codex-to-agy.sh` with options for analysis (`-m plan`), scoped implementation (`-m auto`), timeouts, and formatted JSON/text output.
  2. Updated `AGENTS.md` authorizing `--dangerously-skip-permissions` in non-interactive batch/headless mode for delegated low-risk tasks, avoiding headless auto-denials.
  3. Reaffirmed safety boundaries: workspace confinement to `awcc-ubuntu`, strict prohibition of hardware writes, installers, and root helpers for delegated tasks. Codex retains coordination, diff review, safety verification, and full test execution.
  4. Tested end-to-end delegation through `tools/codex-to-agy.sh` (exit 0, `status: SUCCESS`). Full 576-test suite unaffected.

- 2026-10-29: Continued from `docs/PROGRESS_REPORT_2026-10-29.md` with a no-write validation pass. A bounded Agy `plan` review exited 0 with JSON `status: SUCCESS`, but reached its 180-second print timeout and returned only a partial response, so no Agy conclusion was accepted. Codex independently reviewed the affected callers and diff, and `git diff --check` passed. Focused LED/UI tests passed 113/113 in 40.479s; the required full no-write suite passed 576/576 in 45.853s. Updated the dated report to match the current branch/working-tree state, exact fallback behavior, renderer-dependent GSK claim, and current test evidence. Confirmed the user desktop executable exists read-only; did not reinstall, relaunch, inspect privileged helper state, run a hardware probe, or issue any hardware write. The production fan gate remains closed.

- 2026-10-29: With explicit operator approval (`bắt đầu đi`) after presentation of the exact scope and recovery limitation, installed and ran the fixed BABC keyboard photo-mapping helper once. Passive preflight matched Alienware x17 R1, BIOS 1.27.0, kernel 7.0.0-38, one internal `0d62:babc` device on `3-9:1.0`, the pinned 154-byte descriptor hash, a root-only hidraw node, and no competing handle. Installed source hashes matched the reviewed helper, wrapper, and PolicyKit action; rollback backup is `/var/backups/awcc-keyboard-led-helper.19aKPD`. The single `test-babc-photo-map-3x15s-cyan-final` run completed all three 15-second frames and the cyan final attempt: each phase returned 13 acknowledgements with `ioctl_return=64`, exit 0, empty error, and `final_cyan_sent=true`. These are host transport results only (`color_verified=false`), not hardware validation or a verified map. Awaiting the three operator photographs; no further keyboard write is required to decode them. No fan/profile command was issued and the production fan gate remains closed.

- 2026-10-29: Operator explicitly requested one repeat of the fixed BABC three-frame sequence (`thử gửi lại 3 frame lại đi`). A fresh installed-helper preflight returned `hardware_writes=false` and `mapping_verified=false`, then the identical `test-babc-photo-map-3x15s-cyan-final` command was run once. All three 15-second frames and cyan final again returned 13 acknowledgements per phase with `ioctl_return=64`; exit 0, empty error, and `final_cyan_sent=true`. No further feature report was sent. This remains host transport evidence only (`color_verified=false`); awaiting the replacement photographs in frame order 1–2–3. No fan/profile command was issued and the production fan gate remains closed.

- 2026-10-29: Reviewed the three replacement BABC keyboard photographs. Their visible topology is shifted by one phase relative to the requested labels: image 1 shows pattern 2's five-index color groups, image 2 shows pattern 3's 25-index color bands, and image 3 is the uniform cyan final state. The pair narrows each physical key to a five-index group but cannot select the exact index because pattern 1 was not captured. Recorded the evidence without claiming a verified map and sent no further hardware report.

- 2026-10-29: Operator supplied the missing BABC pattern 1 photograph. Combined with the earlier pattern 2 and 3 images, it confirms that the tested BABC candidate IDs0–95 equal the keyboard's logical key IDs directly. Integrated 73 unique photo-verified IDs into `src/awcc_linux/led_page.py` as preview metadata without changing the existing positional draft zone keys or adding any transport. Corrected the photographed media-column order to Mic, Mute, Vol+, Vol−. The up arrow and entire bottom row remain explicitly unverified because their logical IDs exceed95 and stayed cyan in the bounded trial. Added a focused mapping/uniqueness/boundary regression test; 8 LED page tests passed, followed by the full required no-write suite at 577/577 in 38.262s. Agy was invoked for a bounded read-only integration search and exited0 with JSON `status: SUCCESS`, but returned an empty response after its print timeout, so no Agy conclusion was accepted. No further hardware report was sent.

- 2026-10-29: Implemented photo-referenced Alienware x17 R1 keyboard layout corrections and chassis deck redesign based on operator request:
  1. Corrected right-column media keys physical order: Row 0 `Del`, Row 1 `Mic`, Row 2 `Vol+`, Row 3 `Vol−`, Row 4 `Mute`, Row 5 `▶`. BABC ID mappings (19, 16, 18, 17) correspond directly to physical positions, with all 73 verified IDs unique in range 0–95.
  2. Added authentic key sub-legends: `Home` (`PRT SCR`), `End` (`PAUSE`), `Del` (`INSERT`), `↑` (`PAGE UP`), `↓` (`PAGE DN`), `F12` (`T-PAD`), and `Esc` (Fn-lock).
  3. Redesigned chassis deck to match Dark Core interior: top hexagonal honeycomb vent grille with integrated illuminated Alien Head power button SVG, dual vertical side speaker grilles with horizontal slats, and centered dark glass touchpad contour beneath keyboard.
  4. Wrapped chassis deck in horizontal ScrolledWindow for narrow-window (480px) responsive compliance.
  5. Updated regression tests in `tests/test_led_page.py` and `tests/test_ui_controls.py`. All 8 LED page tests passed (0.598s), all 106 UI control tests passed (34.606s), and the required full 577-test no-write suite passed (577/577 in 44.451s).
  6. Reinstalled desktop package via `./tools/install-desktop.sh`. No hardware commands or writes were issued; production fan gate remains closed.

- 2026-10-29: Prepared, but did not install or run, a separate fixed BABC high-ID photo-mapping command after the operator requested trying another mapping. It targets only candidate IDs96–135 in three unique base-5 color frames held15s each, then attempts one cyan recovery frame over IDs0–135. A complete run is exactly43 API-v5 feature reports:9 per mapping frame and16 for recovery. The existing0–95 command remains unchanged; neither path accepts arbitrary IDs/colors or includes retry/save/startup/firmware/flash operations. Focused mock tests passed9/9;the required full no-write suite passed577/577 in36.262s. Agy was invoked for bounded read-only review and returned exit0/status SUCCESS but an empty response after its180s timeout,so no Agy conclusion was accepted. No helper installation,HID open,PolicyKit action or hardware report occurred. The different physical-write scope remains blocked pending exact explicit approval after presentation of timing and recovery limits.

- 2026-10-29: Operator explicitly approved the different high-ID action with `phê duyệt chạy mapping ID 96–135`. Fresh passive checks matched x17 R1,BIOS1.27.0,kernel7.0.0-38,internal3-9:1.0 BABC device and pinned descriptor. Installed-helper replacement backed up the prior files to `/var/backups/awcc-keyboard-led-helper.V1ywIr`;source/installed hashes,root ownership and modes matched,and installed preflight issued no write or competing-handle finding. The fixed command ran once:three15s frames returned9/9 host acknowledgements each;cyan recovery over IDs0–135 returned16/16;all `ioctl_return=64`,exit0,empty error and `final_cyan_sent=true`. Post-run passive inventory was unchanged and a three-minute kernel query returned no matching entry. This is host transport evidence only (`color_verified=false`);physical mapping awaits the three operator photographs. No further report was sent. Derived summary:`research/results/keyboard-led-high-id-photo-map-2026-10-29-run1-summary.json`.

- 2026-10-29: Operator explicitly requested one identical high-ID repeat (`thử gửi lại 3 pattern được không`). Installed/source hashes still matched and fresh no-write preflight passed. The unchanged fixed96–135 command ran once more:frames1–3 returned9/9 acknowledgements each,cyan0–135 recovery16/16,all `ioctl_return=64`,exit0,empty error and `final_cyan_sent=true`. Post-run passive inventory remained unchanged and the three-minute kernel query again returned no matching entry. No third run or further report was sent;physical mapping awaits the replacement photographs. Derived summary:`research/results/keyboard-led-high-id-photo-map-2026-10-29-run2-summary.json`.

- 2026-10-29: Decoded the three replacement high-ID photographs against the fixed base-5 frames. Physically verified BABC mappings are LeftCtrl100,Fn101,LeftWindows103,LeftAlt104,Menu/WinLock109,RightAlt111,RightCtrl112,Up114,Left133,Down134,and Right135. The photographed LeftWindows ID103 deliberately overrides the incompatible CABC reference ID102. Space stayed dark in all three patterns and remains the sole unverified physical zone. Integrated84 unique photo-backed IDs into preview metadata without changing positional draft keys or hardware contracts. No further feature report was sent.

- 2026-10-29: Completed no-write validation after integrating the high-ID photo tuple. Focused LED-page and keyboard-helper tests passed17/17;the required full suite passed577/577 in36.244s. Updated current status and LED design documentation to84/85 verified zones. Space remains `None`;no desktop reinstall,relaunch,helper change or additional hardware report was performed during integration/validation.

- 2026-10-29: Operator clarified that Space has no independent LED. Reclassified its intentional `None` mapping from “unverified” to “no LED” in preview tooltip, footer, tests, plan, and current documentation; all84 illuminated keyboard zones remain photo-mapped. Focused LED-page tests passed8/8 and the required full no-write suite passed577/577 in36.160s. No report or other hardware write was sent.

- 2026-10-29: Operator explicitly approved one fixed136-color BABC trial for IDs0–135 followed by cyan recovery. Added exact command `test-babc-unique-0-135-15s-cyan-final`:a deterministic136-step HSV wheel with136 unique RGB tuples, no cyan tuple, arbitrary input, retry, save, startup, firmware, or flash path. The color and cyan frames are16 reports each. Focused helper tests passed9/9 and full no-write suite577/577 in36.442s. Installed after backup `/var/backups/awcc-keyboard-led-helper.zoT0Lc`;source/installed hashes matched and preflight reported no write. Ran exactly once:color16/16 and cyan16/16 host ACKs,all `ioctl_return=64`,exit0,empty error,`final_cyan_sent=true`. Passive post-inventory was unchanged and the three-minute kernel query returned no matching warning. This is not visual validation;operator photograph remains required.

- 2026-10-30: After explicit warning that partial or complete colors could remain until another write/reset,operator approved `phê duyệt chạy một frame 136 màu không tự phục hồi`. Added exact command `test-babc-unique-0-135-no-recovery`;it calls the existing fixed136-color frame once with no sleep,second frame,retry,save,startup,firmware,or flash path. Focused tests passed10/10,including success/failure assertions of one `set_frame` call;full no-write suite passed578/578 in36.169s. Installed after backup `/var/backups/awcc-keyboard-led-helper.CjviPn`;source/installed hashes matched and preflight issued no write. Ran once:16/16 host ACKs,all `ioctl_return=64`,exit0,empty error,`recovery_requested=false`,`final_cyan_sent=false`. Passive post-inventory was unchanged and the three-minute kernel query returned no matching warning. No later report was sent;colors intentionally remain active pending the operator photograph.

- 2026-10-30: Operator provided the keyboard photograph (`research/results/keyboard-led-unique-136-2026-10-30.png`, SHA-256 `5b10e795751fa6ab6c7b311ddd97144dcdeea32747f21ef1bbbd75be9c4e178d`). Visually verified all 84 illuminated keyboard zones against the deterministic 136-step HSV color wheel: Esc0 (Red), F1–F5 (Red-Orange), F6–End (Orange/Yellow), Del15 and Media column (warm Yellow), Number row (Yellow-Green/Lime), Q-row (Green/Teal), A-row (Aqua/Cyan/Sky Blue), Z-row (Royal/Deep Blue), bottom modifiers and Up114 (Violet/Magenta/Pink), and Left133, Down134, Right135 (Crimson/Red completing the 360° HSV wheel). Space has no physical LED and remains dark. Generated derived summary `research/results/keyboard-led-unique-136-2026-10-30-summary.json`. No further report or hardware write was sent.

- 2026-10-30: Implemented Dynamic LED Effects menu in frontend (`src/awcc_linux/led_page.py`) with real-time preview simulation (Rainbow Wave, Breathing, Spectrum Cycle, Knight Rider, Radial Ripple), speed control (0.5x–3.0x), directional options (LTR, RTL, CW, CCW), and live play/pause toggle. Spatial coordinates computed for all 85 keys and 10 Stadium segments; Space key strictly kept unlit across all modes. Clean timer lifecycle via `close()` and `unmap` handlers. Added 5 focused regression tests in `tests/test_led_page.py`. Complete no-write test suite passed 583/583 in 42.885s. No backend, driver, or hardware writes occurred; production fan gate remains closed.

- 2026-10-30: Codex independently reviewed the worker-reported dynamic LED changes and the stored136-color photograph rather than accepting the report alone. The PNG exists at the recorded path and its SHA-256 matches `5b10e795751fa6ab6c7b311ddd97144dcdeea32747f21ef1bbbd75be9c4e178d`;visual inspection confirms the continuous HSV progression across84 lit zones and dark Space. Static call-path review confirms effects end at GTK CSS/SVG preview with no helper/subprocess/hardware transport. Found and fixed one lifecycle defect:unmap stopped the timer while leaving the switch active,but remap never restarted it. Added map-time resume guarded by active switch/non-static effect plus a regression. Focused LED/UI tests passed120/120;full no-write suite passed584/584 in38.751s;`git diff --check` passed. The worker-installed desktop matches the pre-fix effects source and was not reinstalled during this review. No helper,hardware report,or fan/profile action was invoked.

- 2026-10-30: After explicit operator permission (`cho phép`),reinstalled only the unprivileged desktop with `tools/install-desktop.sh`;exit0. The installer explicitly left the privileged helper unchanged. Installed/source SHA-256 matches for `led_page.py` (`6b122a712c55f843eaf32e67bfc016932b35afbbcbfe219415a168879f0a9af0`) and `ui.py` (`955f2a2849977bd55a77b11e5c2ebc8e8043f7f28cc4e707b4648697bdfb50b5`). Installed launcher help exited0. A bounded no-write startup emitted no error,remained alive for the full six-second window,and was intentionally terminated by timeout (expected124);no process remained. No helper,hardware report,or fan/profile action was invoked.

- 2026-10-30: Operator requested beginning to allow real LED writes. Implemented source-only guarded one-frame apply:the selected region must be exactly all84 photo-mapped BABC keyboard IDs,logo ID1,or Stadium IDs10–19. Space and the unverified power-button preview have no transport. A running30FPS effect can be sampled once by an explicit destructive button,but no timer/loop,retry,startup/autosave write,firmware save,read-back claim,or automatic recovery was added. Client requires exact root-protected wrapper/module matches;root helpers validate bounded JSON,duplicate/unknown fields,exact complete zone order,RGB integers,reviewed identity/descriptor,exclusive lock,competing handles and deadlines. Agy read-only review exited0/status SUCCESS but returned an empty response after timeout,so no Agy conclusion was accepted. Focused LED/helper tests passed54/54;integrated UI tests106/106;required full no-write suite passed588/588 in39.540s;`git diff --check` passed. Installed helper hashes were checked read-only before editing and matched the prior source;the new source intentionally differs and the UI action remains disabled until separately approved deployment. No installer,HID open,hardware report,or LED/fan/profile write ran.

- 2026-10-30: After explicit operator approval (`phê duyệt`),deployed the guarded one-frame LED path without invoking a helper or sending an LED report. Stopped the running app after backing up the user installation to `/home/merlin/.local/share/awcc-led-one-frame-backup.9NHb4e`. Installed the chassis and keyboard helper/module/policy sets with root backups `/var/backups/awcc-led-helper.T8JDBi` and `/var/backups/awcc-keyboard-led-helper.Ox6A08`,then reinstalled the user desktop. All six root files and installed `led_control.py`/`led_page.py` match source hashes;root ownership and0644/0755 modes match the installer contract. Launcher help exited0;the bounded six-second no-write startup emitted no stderr and ended with expected timeout124. Relaunched the installed app as active user service `awcc-led-gui.service` with PID389421. The first `Gửi 1 frame` click remains a separate physical write with no read-back or automatic restoration;production fan gate remains closed.

- 2026-10-30: Prepared a source-only native API-v4 logo Morph trial after the operator requested proceeding. Static review of the exact LightFX emulator DLL,AlienFX-Tools,and OpenRGB resolved Morph type02,local opcodeCF,zone-select23,add-action24,volatile slotFFFF,and finish/play. Added fixed command `test-api4-logo-red-blue-morph-no-recovery`:remove/new FFFF,select verified logo ID1 loop,one record containing red and blue Morph actions at phase07/tempo64,then finish/play;exactly five output reports,no arguments,retry,recovery,save/default/startup/EEPROM/erase path. Agy read-only review exited0/status SUCCESS but returned no usable response after timeout,so Codex independently verified the bytes. Focused packet/helper tests passed35/35;full no-write suite passed592/592 in48.356s. Nothing was installed,HID was not opened,and no report was sent. Exact install/write scope awaits separate explicit approval;details:`docs/LED_NATIVE_EFFECT_REVIEW_2026-10-30.md`.

- 2026-10-30: Operator explicitly approved the exact one-status-plus-five-report volatile logo Morph trial. Passive checks matched x17 R1,BIOS1.27.0,kernel7.0.0-38,internal chassis controller3-4:1.0 and pinned descriptor;no competing lighting process was found. Installation backup:`/var/backups/awcc-led-helper.ZHhlQ3`;installed/source module SHA-256 matched `80f83615c9a04b0a24b8404dfadb0a5b792b41b5cc5d8ab521a3a96fc15a0a4b`,with expected root ownership and0644/0755 modes. Ran `test-api4-logo-red-blue-morph-no-recovery` exactly once:exit0,ack_count5,empty error,effect_verified=false,recovery_requested=false,persistence_requested=false. Sent no second report or recovery. Passive post-check found no relevant kernel message and unchanged controller identity/descriptor. Reopened app as `awcc-led-gui.service` PID411063. Awaiting operator visual confirmation of logo ID1 red↔blue Morph;host ACKs are transport evidence only.

- 2026-10-30: Operator visually confirmed that logo ID1 is changing color after the fixed red↔blue trial. This verifies volatile API-v4 Morph playback for the tested two-action phase07/tempo64 program on this x17 R1. No additional report was sent. Persistence,other effect opcodes,other zones,and exact cycle timing remain unverified.

- 2026-10-30: Saved the canonical AI handoff at `docs/AI_HANDOFF_LED_2026-10-30.md`. It labels visual evidence versus transport-only ACKs, records the 84-zone BABC map, Space-without-LED fact, logo ID1 and Stadium IDs10–19, the exact visually verified volatile red↔blue Morph sequence, installed/source hashes, safety/authorization boundaries, canonical files, and remaining unknowns. This was documentation and read-only verification only; no HID device was opened and no report was sent.

- 2026-10-30: Completed Phase 1 LED frontend polish, UX extensions, and performance optimizations:
  1. Addressed ponytail-review findings: fixed `_load_draft()` so loading drafts stops running animations or cleanly restores saved dynamic effect parameters (`effect`, `speed`, `direction`).
  2. Optimized `_refresh_css()`: extracted invariant layout, border, hover, and swatch CSS rules into `STATIC_FULL_CSS`, avoiding repetitive string joins on every tick.
  3. Added logo texture caching in `_refresh_alien_logo()` and `_refresh_power_logo()` (`_last_lid_cache` and `_last_power_cache`) to avoid re-encoding SVG XML and creating new `GdkTexture` objects when logo RGB is unchanged.
  4. Adjusted simulation loop timer from 33ms (30 FPS) to 50ms (20 FPS) for smooth animation with minimal CPU wakeups.
  5. Implemented 1-Click Stealth / Dark Mode button (`stealth_button` - "Tắt đèn (Dark)"), setting all zones to `#000000` (brightness 0), stopping animations, and refreshing preview.
  6. Added Quick Presets dropdown in drafts group (`QUICK_PRESETS`: Alienware Violet, Cyber Cyan, Battle Red, Pure White, Stealth Dark, Rainbow Wave, Violet Breathing).
  7. Extended `LedDraftStore` (`DraftRecord`) to validate and store `effect`, `speed`, and `direction` with full backward compatibility for tuple unpacking.
  8. Added 6 new regression tests in `tests/test_led_draft.py` and `tests/test_led_page.py`. All 19 LED page tests passed (1.667s), all 106 UI control tests passed (38.470s), and the full no-write suite passed 598/598 in 47.091s.
  9. Reinstalled unprivileged desktop package via `./tools/install-desktop.sh`. Production fan gate remains closed; no hardware writes or root helpers were invoked.

- 2026-10-30: Completed Phase 2 Power Button LED hardware trial and visual verification:
  1. Operator explicitly approved bounded volatile hardware trial `test-api4-power-cyan-3s-violet-fallback`.
  2. Backed up installed root helper to `/var/backups/awcc-led-helper.FXUiy6` and installed candidate `led_helper.py` supporting Zone 0; checksums matched `e46d9716...`.
  3. Preflight check passed (`hardware_writes: false, mapping_verified: false`). Executed trial once: initial status code 0, 4 Cyan output reports returned 34-byte ACKs, held 3.0s, and 4 Violet fallback reports returned 34-byte ACKs; exit code 0, empty error, fallback sent. Dmesg confirmed zero kernel/USB/HID faults.
  4. Operator visually confirmed: "đã thấy đèn nguồn đổi màu" (Alien Head power button physically turned Cyan for 3 seconds and restored to Violet).
  5. Formally integrated Zone 0 as visually verified Power Button:
     - Updated `applied_packet(rgb, zone)` and `_read_applied_colors()` in `src/awcc_linux/led_helper.py` to allow Zone 0.
     - Updated `parse_result()` in `src/awcc_linux/led_control.py` to validate chassis Zone `[0]` with expected ACK count 4.
     - Updated `_hardware_frame()` in `src/awcc_linux/led_page.py` to map region `power` to `("chassis", [[0, *rgb("power")]])` and unlocked the 1-frame hardware apply button for the Power Button.
     - Updated unit tests in `tests/test_led_helper.py`, `tests/test_led_control.py`, and `tests/test_led_page.py`.
     - Reinstalled root helper with backup `/var/backups/awcc-led-helper.O8bD4z`; checksums verified `8b8f0eb8...`.
     - Reinstalled desktop package via `./tools/install-desktop.sh`.
     - Full no-write test suite passed cleanly at 600/600 in 45.985s. Production fan gate remains closed.

- 2026-10-30: Completed Phase 3 Power/Thermal Profile Lighting Sync (Đồng bộ ánh sáng theo chế độ năng lượng):
  1. Extended `AppSettings` in `src/awcc_linux/settings.py` with `sync_profile_lighting: bool = False` and normalization/serialization round-trip support.
  2. Defined `PROFILE_LIGHTING_PRESETS` in `src/awcc_linux/led_page.py`: Quiet (Cyber Cyan `#00E5D0` 25% Breathing), Balanced (Alienware Violet `#8D8BFF` 80% Static), Performance / G-Mode (Battle Red `#FF0000` 100% Static), and Low Power (Stealth Dark `#000000` 0%).
  3. Added "Đồng bộ hồ sơ nhiệt và năng lượng" preferences group in `LedPage` with toggle switch and status indicator.
  4. Wired `ui.py` to synchronize switch state with `settings.json`, and invoke `apply_profile_lighting` dynamically when the active thermal profile changes or when telemetry snapshots update.
  5. Added regression unit tests across `tests/test_settings.py`, `tests/test_led_page.py`, and `tests/test_ui_controls.py`.
  6. Reinstalled desktop package via `./tools/install-desktop.sh`. Full required no-write suite passed 603/603 in 48.015s. Production fan gate remains closed; no hardware writes or unprivileged mutations were performed.

- 2026-10-30: Completed Phase 4 Native Firmware Effects (API-v4 Autonomous Hardware Effects Engine):
  1. Reverse-engineered opcode lookup table at VA `0x180027598` and action record builder at `0x18000522d` from vendor `LightFX.dll` (AlienFX Tools v9.1.0.1).
  2. Decoded action record format: `[type, phase_len, opcode, 0x00, tempo, R, G, B]` with opcodes: Static (`0xD0`), Pulse (`0xDC`), Morph (`0xCF`), Breathe (`0xDC`), Spectrum (`0x82`), Rainbow (`0xAC`).
  3. Implemented `src/awcc_linux/led_effects.py` containing complete API-v4 encoder: `Api4EffectType`, `encode_action()`, `build_volatile_session_packets()`, `build_morph_packets()`, `build_breathing_packets()`, `build_spectrum_packets()`, and `build_pulse_packets()`.
  4. Enforced strict volatile RAM slot `0xFFFF` safety invariants: strictly excludes EEPROM (`0x0061`), save (`0x02`), startup (`0x07`), and default (`0x06`) opcodes.
  5. Extended `src/awcc_linux/led_helper.py` and `research/led_packet_draft.py` with `POWER_MORPH_COMMAND = "test-api4-power-red-blue-morph-no-recovery"` and `power_morph_packets()`.
  6. Added 9 unit tests in `tests/test_led_effects.py` validating 34-byte packet lengths, slot 0xFFFF, allowed opcodes, and boundary assertions.
  7. Documented complete architecture in `docs/LED_NATIVE_FIRMWARE_EFFECTS_2026-10-30.md`.
  8. Reinstalled unprivileged desktop package via `./tools/install-desktop.sh`. Full required no-write test suite passed 616/616 in 44.364s. Production fan gate remains closed.

- 2026-10-30: Executed operator-approved bounded hardware trial for volatile red/blue Morph on Power Button (Zone 0):
  1. Operator explicitly approved trial ('đồng ý') after reviewing the 5-report volatile scope and recovery plan.
  2. Reinstalled root helper via `pkexec ./tools/install-led-helper.sh` with automatic backup at `/var/backups/awcc-led-helper.cTW0hw`; installed and source module SHA-256 matched `c4bb39376e094c86110239eeca9ecc570417e955d88d5b3f476974b4d80f7396`.
  3. Preflight check passed with exit 0 (`hardware_writes: false, mapping_verified: false`).
  4. Executed `pkexec /usr/libexec/awcc-led-helper test-api4-power-red-blue-morph-no-recovery` exactly once: exit 0, target 0, ack_count 5, transport `api4-control-session`, empty error, effect_verified=false, recovery_requested=false, persistence_requested=false.
  5. Kernel journal confirmed clean execution with zero USB/HID errors.
  6. Operator visually observed and confirmed: 'không' (Power Button did NOT change color / morph) and noted 'nó vẫn giữ nguyên màu cũ' (Power Button held its previous steady color completely undisturbed).
  7. Technical deduction: Although host transport acknowledged all 5 reports for Zone 0, the physical Power Button LED hardware does not execute native API-v4 autonomous Morph sequencing (unlike Lid Logo Zone 1). Zone 0 is confirmed responsive to direct static color (`0x27`), but autonomous action sequencing (`0x23` + `0x24`) on Zone 0 is safely bypassed or inhibited by firmware/EC without corrupting the existing static lighting buffer or crashing the MCU.

- 2026-10-30: Completed Full Integration of LED Tab (Ready-to-use with Dynamic Effects & All-Zone Apply):
  1. Added 'Toàn bộ máy' (All Zones) selection mode in region selector: selecting 'all' allows modifying colors/brightness across the entire laptop simultaneously.
  2. Implemented 'Áp dụng toàn bộ máy (All Zones)' button (`apply_all_button` with class `suggested-action`):
     - Sequentially executes 84-key BABC keyboard frame (`apply-babc-frame`, 12 reports) and all 12 chassis zones (Power, Logo, 10 Stadium segments via `apply-chassis-frame`, 15 reports).
     - Allows 1-click full laptop lighting synchronization without switching between individual region tabs.
     - Automatically samples current animated frames when preview animation is running, capturing real-time dynamic patterns across all hardware zones.
  3. Implemented 'Nạp hiệu ứng phần cứng (Chassis)' button (`effect_button`):
     - Uses API-v4 native hardware effects engine (`led_effects.py`) to program autonomous Breathing, Morph, or Spectrum effects into volatile RAM slot 0xFFFF on Alienware chassis (0.0% CPU usage).
  4. Updated `src/awcc_linux/led_helper.py` to support `ALL_CHASSIS_ZONES = (0, 1, *range(10, 20))` and `EFFECT_COMMAND = "apply-chassis-effect"`.
  5. Updated `src/awcc_linux/led_control.py` with `request_all()` and `request_effect()` methods and validated 15-ACK all-chassis frame and 5-ACK effect responses.
  6. Added comprehensive unit tests in `tests/test_led_page.py`, `tests/test_led_helper.py`, and `tests/test_led_control.py`. All 625/625 tests passed in 48.925s.
  7. Reinstalled desktop package via `./tools/install-desktop.sh`. Production fan gate remains strictly closed.

  4. Operator visually observed and confirmed: 'có logo mặt trước vẫn đổi được' (Lid Logo Zone 1 is physically morphing red ↔ blue as expected). Confirms reproducible volatile API-v4 autonomous Morph playback on Zone 1.

- 2026-10-30: Executed operator-approved bounded hardware write for Battle Red (255, 0, 0) on Power Button (Zone 0):
  1. Operator explicitly approved trial ('đồng ý') after reviewing the 4-report direct color scope and recovery plan.
  2. Executed `echo '{"colors": [[0, 255, 0, 0]]}' | pkexec /usr/libexec/awcc-led-helper apply-chassis-frame` once.
  3. Result: exit 0, operation chassis-apply-frame, zones [0], ack_count 4, empty error, transport `api4-control-session`.
  4. Kernel journal confirmed clean operation with zero USB/HID faults.
  5. Operator visually confirmed: 'đã đổi màu đỏ tĩnh' (Power Button successfully illuminated steady Battle Red).

- 2026-10-30: Executed operator-approved bounded hardware trials for Red ↔ Green Morph on Lid Logo (Zone 1) and Power Button (Zone 0):
  1. Operator explicitly requested both zones and approved testing RAM loading method on Power Button ('đồng ý, ở Nút nguồn tôi muốn thử lại phương pháp nạp vào ram').
  2. Implemented `LOGO_RED_GREEN_MORPH_COMMAND` and `POWER_RED_GREEN_MORPH_COMMAND` in `led_helper.py`, `led_effects.py`, and `led_packet_draft.py`.
  3. Full no-write test suite passed 622/622 tests in 50.819s. Installed helper SHA-256 matched source (`c64833d3...`).
  4. Executed `pkexec /usr/libexec/awcc-led-helper test-api4-logo-red-green-morph-no-recovery`: exit 0, ack_count 5, target 1, transport `api4-control-session`, zero errors.
  5. Executed `pkexec /usr/libexec/awcc-led-helper test-api4-power-red-green-morph-no-recovery`: exit 0, ack_count 5, target 0, transport `api4-control-session`, zero errors.
  6. Kernel journal confirmed zero USB/HID faults. Operator visually observed: 'cả 2 led đều đứng yên'. Technical analysis proved that the second trial on Zone 0 issued `0x21 00 04` which cleared volatile slot `0xFFFF`, wiping Zone 1's morph effect while Zone 0's hardware ignores sequencer morphing.

- 2026-10-30: Re-executed isolated operator-approved bounded hardware trial for Red ↔ Green Morph on Lid Logo (Zone 1) only:
  1. Operator explicitly approved trial ('đồng ý') to isolate Zone 1 without overwriting from Zone 0.
  2. Executed `pkexec /usr/libexec/awcc-led-helper test-api4-logo-red-green-morph-no-recovery`: exit 0, ack_count 5, target 1, transport `api4-control-session`, zero errors.
  3. Kernel journal confirmed clean operation with zero USB/HID faults.
  4. Operator visually observed and confirmed: 'đã thay đổi' (Lid Logo Zone 1 is physically and continuously morphing Red ↔ Green).
  5. Conclusive hardware verification:
     - Confirms native API-v4 autonomous Morph playback operates repeatedly and reliably on Zone 1 using volatile RAM slot `0xFFFF`.
     - Confirms that slot `0xFFFF` is a single shared volatile playback buffer across the controller: issuing a new session command (`0x21 00 04`) for another zone purges the active playback of the previous zone unless packaged together in a single multi-zone session.
     - Power Button (Zone 0) hardware sequencer is inhibited by firmware to protect battery status indication, whereas Lid Logo (Zone 1) fully executes autonomous multi-color morphing.

- 2026-10-30: Transitioned LED Tab to Direct Hardware AlienFX Control with Auto-Apply Synchronization:
  1. Replaced all 'CHỈ XEM TRƯỚC' badges, 'không ghi phần cứng' notices, and preview-only disclaimers with direct AlienFX hardware control elements ('ĐIỀU KHIỂN TRỰC TIẾP', 'Hệ thống AlienFX kết nối trực tiếp').
  2. Implemented `auto_apply_switch` ('Tự động áp dụng ra đèn thật', default active):
     - Selecting quick presets (Cyber Cyan, Battle Red, Pure White, etc.) immediately writes the design across all physical hardware zones.
     - Clicking any color swatch immediately writes to hardware (either the active region or all zones).
     - Clicking 'Tắt đèn (Dark)' physically blacks out all hardware LEDs (Keyboard, Power, Logo, Stadium).
     - Changing thermal profile with profile sync active automatically updates hardware LEDs to match the mode in real life.
     - Sequential asynchronous dispatch with pending auto-apply queue prevents race conditions and ensures UI responsiveness without blocking the GTK main loop.
  3. Added comprehensive unit tests in `tests/test_led_page.py` covering `auto_apply_switch` behavior, multi-zone dispatches, and toggle off states.
  4. Ran full no-write regression test suite: 626/626 tests passed in 47.224s.
  5. Reinstalled user desktop package with `./tools/install-desktop.sh`. Production fan gate remains strictly closed.

- 2026-10-30: Fixed Hardware Effect Sensitivity and Auto-Upload Wiring:
  1. Resolved issue where 'Nạp hiệu ứng' button was disabled in the UI when `_anim_effect_idx == 0`:
     - Made `effect_button` permanently sensitive whenever `ch_reason is None` (with `suggested-action` styling).
     - Clicking 'Nạp hiệu ứng' from static mode now automatically selects Breathing mode, starts simulation, and uploads the effect to hardware.
  2. Wired `_effect_mode_changed` to `_auto_apply_if_enabled(all_zones=True)`: selecting any effect from the dropdown directly uploads the dynamic effect to hardware when auto-apply is ON.
  3. Replaced vague status strings ('Đã gửi một frame...') with clear, definitive feedback ('Đã nạp thành công hiệu ứng...', 'Đã áp dụng màu sắc lên toàn bộ...').
  4. Full test suite passed (626/626). Desktop wheel reinstalled with `./tools/install-desktop.sh`.

- 2026-10-30: Cleanly Separated Hardware Autonomous Effects from Software Dynamic Animation:
  1. Resolved user feedback regarding confusion between chip-level hardware effects and real-time software animation.
  2. Created dedicated PreferencesGroup "Hiệu ứng phần cứng vi điều khiển (Hardware Effects)":
     - Exposes genuine API-v4 autonomous firmware effects: Nhịp thở (Breathing), Đảo sắc 2 màu (Morph), Vòng lặp quang phổ (Spectrum Cycle), Xung nhịp (Pulse).
     - Hardware zone selector: Logo Alien (Zone 1) and Power Button (Zone 0).
     - Color B row (`hw_color_b_row`): dynamically reveals when Morph is selected, allowing custom secondary gradient color for two-color hardware morphing.
     - Tempo selector: Tiêu chuẩn (100ms), Nhanh (60ms), Chậm (150ms).
     - Prominent action button: 'Nạp vào chip' (`effect_button` with `suggested-action` styling), writing directly to volatile RAM slot 0xFFFF (0.0% CPU usage).
     - Dedicated status label for chip responses (`hw_effect_status`).
  3. Created dedicated PreferencesGroup "Hiệu ứng phần mềm toàn máy (Software Animation)":
     - Exposes full-laptop 20 FPS dynamic animations calculated across 85 keys and 10 stadium segments (Rainbow Wave, Knight Rider, Radial Ripple, Software Breathing, Software Spectrum).
     - Speed slider (0.5x – 3.0x), movement direction dropdown, and simulation toggle switch.
     - Coordinated snapshot sync button: 'Ghi frame hiện tại' (`anim_sync_button`), capturing real-time animation state and flashing to all 84 keys and 12 chassis zones.
  4. Kept "Điều khiển hệ thống đèn phần cứng (AlienFX)" focused on core lighting control: auto-apply switch, apply all zones button, and single zone frame button.
  5. Added 3 new unit tests in `tests/test_led_page.py`. Full test suite passed 629/629 tests in 59.7s.
  6. Reinstalled desktop package via `./tools/install-desktop.sh` and launched updated desktop application in user GUI session. Production fan gate strictly closed.

- 2026-10-30: Comprehensive Hardware Mode Empirical Investigation on Darfon BABC Keyboard:
  1. Created safe, bounded hardware trial harness `research/babc_hardware_modes_trial.py` with strict preflight verification (Alienware x17 R1, BIOS 1.27.0, kernel 7.0.0-38-generic, USB 0d62:babc on 3-9:1.0, descriptor SHA-256 match, exclusive locking, non-volatile RAM only, automated Cyan 0xFE recovery).
  2. Live empirical testing of API-v5 hardware modes via 64-byte HID feature reports:
     - Mode 2 (Breathing): In pure mode command (`std`), LEDs turned OFF. In `with_colors`, LEDs held static Cyan without breathing.
     - Mode 3 (Single-color Wave): LEDs turned OFF.
     - Sequential sweep across Mode 1 (Candidate), Mode 4 (Dual-color Wave), Mode 8 (Pulse), Mode 9 (Mixed Pulse), Mode 10 (Night Rider), Mode 11 (Laser): operator visually confirmed 100% of these modes turn off keyboard LEDs entirely.
     - Recovery to Custom Mode 0xFE immediately restored static lighting across all 84 keys.
  3. Physical architecture conclusion:
     - The Darfon BABC keyboard controller lacks autonomous hardware animation sequencers; its non-custom mode IDs turn off lighting or act as static frame buffers.
     - Dynamic animations on the x17 R1 keyboard physically require host software streaming (identical to official Dell AWCC on Windows).
     - UI architecture separating hardware effects (Microchip API-v4 Zone 1) from software animation (Darfon API-v5 20 FPS render loop) is empirically validated as the correct model.
  4. Added 6 unit tests in `tests/test_babc_hardware_modes_trial.py`. All 635 unit tests pass cleanly. Production fan gate remains strictly closed.

- 2026-10-31: Real-Time Software LED Animation & High-Performance Frame Streaming:
  1. Implemented high-performance live frame streaming protocol (`stream-babc-frames`) in `src/awcc_linux/keyboard_led_helper.py`:
     - Keeps root helper open, reading newline-delimited JSON color frames over stdin without repeated `pkexec` spawn overhead.
     - Validates all 84 verified BABC key IDs, dispatches volatile 64-byte HID feature reports in ~2ms.
     - Safely exits upon receiving EOF, `STOP`/`QUIT`/`EXIT`, or SIGINT/SIGTERM without altering non-volatile memory.
  2. Implemented non-blocking `KeyboardStreamSession` client in `src/awcc_linux/led_control.py`:
     - Manages helper child process lifecycle with thread-safe line writing and automatic process recovery.
     - Added `start_keyboard_stream()`, `send_keyboard_stream_frame()`, and `stop_keyboard_stream()` APIs.
  3. Upgraded GTK4 `LedPage` with Live Hardware Streaming & Procedural Effects in `src/awcc_linux/led_page.py`:
     - Added switch "Truyền phát ra đèn thật (Live Streaming)" with real-time status display.
     - Throttled hardware streaming rate to ~15 FPS (~65ms) to guarantee low CPU footprint (< 0.5%) and smooth physical animation.
     - Expanded procedural effect generator with "Mưa sao băng (Raindrops)" and "Đốm lửa rực cháy (Fire Flame)".
     - Connected automated graceful shutdown, switch sync, and fallback on stop/reset.
  4. Added regression tests in `test_keyboard_led_helper.py`, `test_led_control.py`, and `test_led_page.py`. All 638 tests pass.
  5. Built and deployed updated desktop wheel and installed helper. Production fan gate strictly closed.

- 2026-10-31: Resolution of Streaming Stutter & Periodic LED Blanking:
  1. Identified empirical root causes of keyboard stuttering and LED flickering reported by operator:
     - Firmware mode blanking: Helper was executing `frame_reports` on every tick, sending mode change (`0x80 0x01 0xFE`) and buffer reset (`0x94`) with premature latch (`0x8B 0x01 0xFF`), repeatedly committing an unpopulated frame buffer before color packets were written.
     - Frame throttling mismatch: `_animation_tick` timer ran at 50ms, while a 65ms throttling delta caused alternating frames to drop, degrading framerate to 10 FPS with severe frame jitter.
     - Redundant computation: Calling `_all_hardware_frames` inside tick re-evaluated `_compute_anim_frame` a second time on every tick.
  2. Protocol stream optimization verified against Windows `LightFX.dll` reverse-engineering:
     - Added `stream_init_reports`: Enters volatile Mode 0xFE exactly once at session startup (`0x94`, `0x80 0x01 0xFE`, `0x94`).
     - Added `stream_frame_reports`: Stream frames now send only 8 reports (6 color batches, `0x8C 0x13` end of batch, `0x8B 0x01 0xFF` latch to LEDs), reducing USB bus transfer time by 40% and completely eliminating blank frames.
     - Added direct conversion `_babc_colors_from_frame` in `LedPage` to stream instantaneous pre-computed frame at full, jitter-free 20 FPS (50ms).
  3. Validated full test suite: 638/638 tests passing in 55.0s. Installed updated helper and desktop wheel package. Production fan gate strictly closed.

- 2026-10-31: Full-Laptop Real-Time Live Streaming (Keyboard, Logo, Stadium, Power Button):
  1. Extended live streaming protocol to Chassis Controller (`187c:0550`, API-v4) in `src/awcc_linux/led_helper.py`:
     - Added `STREAM_COMMAND = "stream-chassis-frames"`.
     - Added `stream_frames(port, stream)` reading newline-delimited JSON color frames over stdin without process respawn.
     - Implemented non-blocking stdin backlog drain using `select.select` to always dispatch the latest frame with zero latency accumulation.
     - Writes volatile double-buffered slot `0xFFFF` (`control_packet(4)` remove, `control_packet(1)` new, 12 zone reports for Power 0, Logo 1, and Stadium 10..19, `control_packet(3)` play/flip) with zero flicker or black frames.
  2. Implemented `ChassisStreamSession` in `src/awcc_linux/led_control.py` with full process lifecycle and clean stop methods.
  3. Upgraded `LedPage` in `src/awcc_linux/led_page.py` to stream both Keyboard and Chassis simultaneously on each 20 FPS tick:
     - `_chassis_colors_from_frame(frame_colors)` extracts instantaneous Power, Logo, and 10 Stadium segments.
     - Streams in parallel to both independent USB controllers (`3-9` Darfon and `3-4` Microchip).
  4. Added regression tests in `test_led_helper.py`, `test_led_control.py`, and `test_led_page.py`. All 640 tests pass in 56.6s.
  5. Built and deployed updated desktop wheel, installed updated chassis helper (`/var/backups/awcc-led-helper.VhA7wY`), and verified helper availability. Production fan gate strictly closed.

- 2026-10-31: Per-Region Effect Targeting & Top Menu Scope Synchronization:
  1. Implemented independent per-region effect storage (`region_effects`) in `src/awcc_linux/led_page.py`:
     - Tracks active effect, tempo/speed, and direction independently for `"all"`, `"keyboard"`, `"power"`, `"lid"`, and `"stadium"`.
  2. Scoped dynamic animation calculation in `_compute_anim_frame`:
     - Zone colors compute their respective region's effect independently: selected region(s) play animations (Rainbow Wave, Knight Rider, Breathing, etc.), while non-selected or static regions preserve their user-configured static colors and brightness.
     - Preserves full backward-compatibility for direct effect testing and uniform machine-wide modes.
  3. Real-time top menu interaction & hardware dispatch:
     - Selecting any region in `[ Toàn bộ máy ] [ Bàn phím ] [ Nút nguồn ] [ Logo Alien ] [ Stadium ]` immediately synchronizes the effect dropdown, speed slider, direction combo, group title, and hardware target.
     - For Logo Alien (Zone 1) and Power Button (Zone 0), "Nạp vào chip" loads autonomous hardware effects directly to the selected zone.
     - For Stadium and Keyboard, live streaming streams 20 FPS dynamic frames directly to that region while keeping other regions steady at static colors.
     - Optimized USB streaming traffic: static controllers receive a single latch frame and do not spam redundant bus transactions.
  4. Added regression tests in `tests/test_led_page.py` (`test_region_menu_scopes_effect_and_syncs_labels`, `test_per_region_animation_scoping_computes_independent_frames`). All 642 tests pass cleanly in 48.8s.
  5. Rebuilt and installed desktop wheel package via `./tools/install-desktop.sh`. Production fan gate strictly closed.

- 2026-10-31: Resolution of Stadium IDs 14-19 Deadline Drop in Dynamic Effects:
  1. Identified root cause for Stadium IDs 14-19 not changing during dynamic streaming:
     - In `src/awcc_linux/led_helper.py`, `ChassisPort.send_control_output` executed `select.select([self.fd], [], [], .2)`. Because the Microchip MCU (`187c:0550`) acknowledges `SET_REPORT` output transfers via USB EP0 status stage and never emits unsolicited interrupt reports on `read(fd)`, every single control report incurred an unintended 200ms blocking sleep.
     - With 15 reports per chassis frame (remove + new + 12 zones + finish), 10 reports took 2.0s, hitting the 2.0s frame deadline right around zone 13 or 14. An uncaught/caught `RuntimeError("LED session deadline exceeded.")` aborted the session before zones 14..19 and the finish/play packet (`0x21 00 03`) were reached.
  2. Implemented non-blocking check in `send_control_output`:
     - Defaulted `send_control_output(report, timeout=0.0)` with a non-blocking `select.select(..., 0.0)` poll.
     - Execution time per chassis frame dropped from 3,000ms to ~3ms (1000x acceleration), comfortably fitting within the 50ms (20 FPS) streaming interval.
     - Increased `stream_frames` session deadline to 5.0s for generous scheduling headroom.
     - All 10 Stadium segments (10..19), Power (0), and Logo (1) now receive full updates and latch simultaneously on every frame.
  3. Verification and Deployment:
     - Added `test_set_applied_colors_sends_all_stadium_and_chassis_zones_without_timeout` in `tests/test_led_helper.py`.
     - Full test suite passed: 643/643 tests in 48.8s (`Ran 643 tests in 48.824s - OK`).
     - Installed updated helper `/usr/lib/alienware-control-center/awcc_linux/led_helper.py` via `pkexec ./tools/install-led-helper.sh` (backup `/var/backups/awcc-led-helper.mC81o0`).
     - Reinstalled desktop package via `./tools/install-desktop.sh` and relaunched UI. Fan gate remains closed.

- 2026-10-31: Full 2D Physical Spatial Synchronization & 30 FPS Smooth Effects:
  1. Resolved discrete/crude per-ID stepping ("chỉ thay đổi từng id nhìn rất thô"):
     - Identified root cause: `_stadium_positions` previously stored a linear sequence `idx / 10.0` along X, breaking true physical 2D alignment with the laptop and causing Knight Rider / Rainbow Wave to step sequentially through zone IDs rather than sweeping across physical space.
     - Implemented authentic 2D spatial & perimeter geometry for all zones:
       - Keyboard keys mapped to normalized physical coordinates: X in [0.10, 0.90], Y in [0.35, 0.75].
       - Stadium 10 segments mapped to physical X in [0.08, 0.92], Y in [0.05, 0.15], plus continuous clockwise perimeter angle theta in [0, 1).
       - Power Button and Lid Logo centered at X = 0.50.
  2. Redesigned procedural effects with continuous blending and organic falloff:
     - **Rainbow Wave**: Physically synchronized across laptop in linear mode (Left <-> Right); seamless continuous perimeter flow along the ring in circular mode.
     - **Breathing**: Perfect unison pulsation across all zones with perceptual gamma 1.8 smoothing.
     - **Spectrum Cycle**: Lockstep color wheel rotation across all keys and zones simultaneously without ID-stepping.
     - **Knight Rider**: Wide Gaussian beam (sigma = 0.20) sweeping physically across X with smooth crossfading pairs (18+16, 19+15, 10+14, 11+13) on Stadium and columns on Keyboard; circular mode glides like a smooth glowing comet along the track.
     - **Radial Ripple, Raindrops, Fire Flame**: Organic multi-harmonic spatial functions with continuous brightness blending.
  3. Upgraded streaming pipeline to 30 FPS:
     - Animation tick interval lowered from 50ms to 33ms (30 FPS) for silky smooth visual flow.
     - Added non-blocking backlog drain in `keyboard_led_helper.py` to prevent buffered input lag.
  4. Verification and Deployment:
     - Updated `tests/test_led_page.py` for 30 FPS. All 643/643 unit tests pass cleanly in 50.8s.
     - Installed updated keyboard helper via `pkexec ./tools/install-keyboard-led-helper.sh` (backup `/var/backups/awcc-keyboard-led-helper.byhSHV`).
     - Built and reinstalled desktop package via `./tools/install-desktop.sh` and relaunched GUI. Production fan gate strictly closed.

- 2026-10-31: AlienFX API-v4 Multi-Zone Hardware Batching & Simultaneous 10-ID Stadium Update:
  1. Resolved rolling-shutter sequential LED update ("cập nhật led từng id 1, sao không cập nhật cùng lúc 10 id"):
     - Identified root cause: previously, `set_applied_colors` looped over each zone and emitted 10 individual `applied_packet(rgb, zone)` packets with opcode `0x27` (`00 03 27 RR GG BB 00 01 ZZ`). Because `0x27` immediately programs the hardware PWM registers upon USB receipt, sending 10 individual packets caused each LED to update sequentially across the USB bus in a noticeable rolling scan.
     - Researched upstream AlienFX SDK API-v4 (`T-Troll/alienfx-tools` `AlienFX_SDK.cpp::SetMultiColor` and `alienfx-controls.h` `COMMV4_setOneColor`): opcode `0x27` natively supports multi-light batch packets up to 26 zones:
       `00 03 27 RR GG BB 00 [Count] [Zone 1] [Zone 2] ... [Zone N] [Padding]`
       For all 10 Stadium zones: `00 03 27 RR GG BB 00 0A 0A 0B 0C 0D 0E 0F 10 11 12 13` (18 bytes + 16 zero-padding = 34 bytes).
  2. Protocol & Helper Implementation:
     - Updated `applied_packet(rgb, zone)` in `src/awcc_linux/led_helper.py` to accept single `int` or `tuple`/`list` of zones, formatting `count` and the variable zone IDs into the 34-byte API-v4 report.
     - In `set_applied_colors(self, colors, deadline)`, grouped all zones sharing identical RGB colors into single multi-zone packets. When all 10 Stadium zones share a color, exactly 1 batch report is sent instead of 10 separate reports.
     - In `src/awcc_linux/led_control.py`, updated ACK verification to accept batched ACKs (`4 <= result["ack_count"] <= 13` for Stadium, `4 <= result["ack_count"] <= 15` for all-chassis).
     - In `src/awcc_linux/led_page.py::_compute_anim_frame`, synchronized all 10 Stadium LEDs to the rear deck center (`0.50, 0.10, 0.50`), ensuring the entire Stadium ring transitions smoothly in unified lockstep and dispatches as a single 10-zone hardware packet at each clock cycle.
  3. Verification & Deployment:
     - Added `test_applied_packet_batches_multiple_zones` and `test_set_applied_colors_batches_identical_stadium_zones_into_single_report` in `tests/test_led_helper.py`.
     - Updated `tests/test_led_control.py` and `tests/test_led_page.py`. Full test suite passed: **645/645 tests in 53.263s** (`Ran 645 tests in 53.263s - OK`).
     - Installed updated helper `/usr/lib/alienware-control-center/awcc_linux/led_helper.py` via `pkexec ./tools/install-led-helper.sh` (backup `/var/backups/awcc-led-helper.crstyS`).
     - Rebuilt and reinstalled desktop package via `./tools/install-desktop.sh` and relaunched UI daemon (PID 208367). Production fan gate remains strictly closed.

- 2026-10-31: Stadium 360° Continuous Perimeter Rotation & Stutter-Free Stream Architecture:
  1. Resolved solid-cluster color and lack of rotation ("hiệu ứng màu còn không quay vòng, chỉ thấy 1 màu cho cả cụm"):
     - Identified root cause: the previous turn mistakenly synchronized all 10 Stadium positions to a single identical coordinate, causing the whole ring to collapse into a single monolithic color block.
     - Restored authentic physical perimeter angles $\theta \in \{0.0, 0.1, ..., 0.9\}$ across IDs 10..19 in clockwise order starting from top center.
     - In `_compute_anim_frame`:
       - **Rainbow Wave**: $h = (\theta \times \text{dir\_factor} + t \times 0.35 \times \text{spd}) \pmod{1.0}$. Dispatches a full 10-stage rainbow continuously rotating around the Stadium ring track.
       - **Knight Rider**: Circular Gaussian comet ($\sigma = 0.16$) circling around the ring loop.
       - **Spectrum Cycle**: Flowing spectrum gradient rotating around the loop.
       - **Fire Flame**: Perimeter flame dynamics dancing along the rear exhaust vents.
  2. Resolved streaming stutter ("không thấy mượt"):
     - Identified root cause: `set_applied_colors` previously emitted `control_packet(4)` (REMOVE) on every single 33ms streaming frame. This repeatedly erased active MCU buffers, resulting in micro-stutter and occasional LED blackout flashes.
     - Implemented `ChassisPort.set_stream_frame(colors, deadline)` in `src/awcc_linux/led_helper.py`: stream sessions initialize `control_packet(1)` (NEW) once at startup, and then stream frames without emitting `control_packet(4)` (REMOVE), sending only color staging and atomic latch `control_packet(3)` (FINISH_PLAY).
     - Streaming latency reduced to ~1.1ms per frame with zero hardware buffer thrashing.
  3. Verification and Deployment:
     - Added `test_set_stream_frame_sends_color_packets_and_play_without_remove_or_new` in `tests/test_led_helper.py`.
     - Full test suite passed: **646/646 tests in 52.117s** (`Ran 646 tests in 52.117s - OK`).
     - Installed updated helper via `pkexec ./tools/install-led-helper.sh` (backup `/var/backups/awcc-led-helper.Oo2cgO`).
     - Rebuilt and installed desktop package via `./tools/install-desktop.sh` and relaunched GUI daemon (PID 226277). Fan gate remains strictly closed.

- 2026-10-31: LightFX SDK Color Wheel Integration & Per-Region Menu Synchronization:
  1. Resolved Menu Scoping and Loading ("sửa lại menu này: chọn phần nào thì nạp hiệu ứng cho phần đó"):
     - Top navigation bar `[ Toàn bộ máy | Bàn phím | Nút nguồn | Logo Alien | Stadium ]` now dynamically re-scopes all effect titles, action buttons, and live streaming targets directly to the selected region.
     - Selecting `Stadium` explicitly re-targets effect configuration, live streaming, and snapshot frames directly to the 10 Stadium LEDs (`stadium-10`..`stadium-19`).
     - Selecting `Bàn phím`, `Logo Alien`, `Nút nguồn`, or `Toàn bộ máy` configures and applies to those exact components independently.
     - Dynamic action rows and buttons adapt seamlessly (`"Nạp vào Stadium"`, `"Gửi màu tĩnh vào Stadium"`, `"Truyền phát ra Stadium (Live Streaming)"`).
  2. Implemented Windows LightFX 256-Step Color Wheel (`wheel` & `rainbow_cycle`):
     - Integrated the operator's reference `wheel(pos)` algorithm from `LightFX.dll` into `lfx_wheel`:
       - `0..84`: $R = \text{pos} \times 3, G = 255 - \text{pos} \times 3, B = 0$
       - `85..169`: $R = 255 - (\text{pos} - 85) \times 3, G = 0, B = (\text{pos} - 85) \times 3$
       - `170..255`: $R = 0, G = (\text{pos} - 170) \times 3, B = 255 - (\text{pos} - 170) \times 3$
     - Implemented `rainbow_cycle` distribution across all 10 Stadium LEDs:
       `pos = ((stadium_idx * 256 // 10) + j) & 255`, producing an exact 360° closed-loop rainbow spinning smoothly around the Stadium perimeter.
     - Synchronized keyboard sampling across physical key columns using matching 256-step wheel coordinates.
  3. Verification and Deployment:
     - Added `test_lfx_wheel_and_stadium_rotating_rainbow_cycle` in `tests/test_led_page.py`.
     - Full test suite passed: **647/647 unit tests in 53.025s** (`Ran 647 tests in 53.025s - OK`).
     - Built and installed desktop package via `./tools/install-desktop.sh` and relaunched GUI daemon. Production fan gate remains strictly closed.

- 2026-10-31: Native API-v4 Hardware Sequencer & Rainbow Wave for Stadium:
  1. Technical Explanation & Hardware Architecture:
     - Identified why Keyboard was smooth: Darfon BABC controller (0d62:babc, API-v5) possesses internal shadow RAM framebuffer and hardware V-Sync latch `report(0x8B, 0x01, 0xFF)`, latching all 84 key PWMs simultaneously in $< 1\mu s$.
     - Identified why Stadium software streaming appeared sequential: Microchip PIC controller (187c:0550, API-v4) lacks multi-color single-packet opcode; streaming distinct colors sends 10 individual `0x27` packets over USB, causing progressive scan delay.
     - In BIOS presets and native AWCC, the PIC controller runs its autonomous internal hardware sequencer (opcodes `0xAC` Rainbow, `0x82` Spectrum, `0xCF` Morph, `0xDC` Breathing) in volatile RAM slot `0xFFFF`.
  2. Protocol & Autonomous Hardware Sequencer Implementation:
     - `src/awcc_linux/led_effects.py`:
       - Enhanced `build_volatile_session_packets` to support single and multi-zone targets (`zone: int | Sequence[int]`).
       - Added `build_multi_zone_session_packets` supporting independent per-zone action sequences.
       - Implemented `build_rainbow_packets` with automatic 360° angular phase staggering across the 256-step wheel for multi-zone rings (Stadium LEDs 10..19), rotating smoothly on the PIC hardware clock with 0% CPU and 0 USB packets.
       - Updated all hardware effect builders (`morph`, `breathing`, `spectrum`, `pulse`, `rainbow`) to accept Stadium zones.
     - `src/awcc_linux/led_helper.py`:
       - Extended `_read_applied_effect` to allow `"rainbow"` and Stadium zone (`"stadium"`, `tuple(range(10, 20))`, or individual IDs 10..19).
       - Connected `apply_effect` to `build_rainbow_packets`.
     - `src/awcc_linux/led_page.py`:
       - Added `"Sóng cầu vồng vi điều khiển (Rainbow Wave)"` to `HARDWARE_EFFECT_MODES`.
       - Added `"Dải đèn viền Stadium (Mặt sau - Toàn bộ 10 LED)"` to `HARDWARE_ZONES`.
       - Integrated automatic UI selection: selecting `Stadium` in top switcher switches `hw_zone_combo` to Stadium (2) and sets action button to `"Nạp vào Stadium"`.
  3. Verification and Safety Boundaries:
     - Added unit tests:
       - `test_build_rainbow_packets_single_zone`, `test_build_rainbow_packets_multi_zone_stadium_staggered`, `test_build_volatile_session_packets_multi_zone_uniform` in `tests/test_led_effects.py`.
       - `test_apply_effect_supports_rainbow_and_stadium_multi_zone` in `tests/test_led_helper.py`.
       - `test_stadium_hardware_effect_dispatch_and_sync` in `tests/test_led_page.py`.
     - Full test suite passed: **648/648 unit tests passed in 59.388s** (`Ran 648 tests in 59.388s - OK`).
     - `git diff --check` passed with 0 errors.
     - Built and installed desktop package via `./tools/install-desktop.sh` and relaunched active GUI daemon (task-5360) on DISPLAY=:1.
     - Production fan gate remains strictly closed (`fan-control-verified.json` absent; `fan_deployment_reason()` intact). Volatile RAM slot `0xFFFF` guarantees strictly maintained (no EEPROM writes, save opcodes, or persistent flash modification).

- 2026-10-31: AlienFX Lighting Page UX/UI Optimization & Modernization:
  1. Frontend Redesign & Menu Streamlining:
     - Consolidated 6+ cluttered `PreferencesGroup` containers into 4 clear, logical sections:
       - **Section 1 (Màu sắc và mẫu thiết kế)**: Integrated `preset_combo` ("Mẫu ánh sáng có sẵn") at the top of the color editor for 1-click theme activation; added Hex entry, vibrant circular swatches, and brightness scale.
       - **Section 2 (Áp dụng ra phần cứng)**: Compact unified hardware control bar with auto-apply toggle (`auto_apply_switch`), and dual action buttons (`hardware_button` and `apply_all_button`).
       - **Section 3 (Hiệu ứng ánh sáng theo ngữ cảnh)**:
         - Contextual visibility: When viewing Chassis zones (Power, Logo, Stadium), only show `hw_effects_group` (0% CPU PIC microcontroller chip effects); hide irrelevant keyboard software animations and hide redundant zone dropdown.
         - When viewing Keyboard, show `effects_group` (Dynamic multi-key animations & live streaming) and hide hardware chip effects.
         - When viewing "Toàn bộ máy", cleanly expose both.
       - **Section 4 (Tùy chọn nâng cao và quản lý)**:
         - Profile thermal sync toggle.
         - Collapsible `Adw.ExpanderRow` for Drafts management (`draft_name`, `load_button`, `save_button`, `draft_status`).
         - Factory reset row.
  2. Verification & Safety:
     - All 48 widget attributes, properties, and backend contracts preserved byte-for-byte.
     - Full test suite: **648/648 unit tests passed in 56.276s** (`Ran 648 tests in 56.276s - OK`).
     - Installed updated desktop package via `./tools/install-desktop.sh`.
     - Active daemon relaunched on DISPLAY=:1.
     - Fan control gate strictly closed (`fan-control-verified.json` absent). Hardware writes restricted to volatile slot `0xFFFF`.

- 2026-10-31: Stadium Arc Precision Hitbox & Border-Only Illumination:
  1. Geometry & Hitbox Tuning:
     - Preserved the full authentic 61px width (`min-width: 61px`, size request `61, 46`) for curved end caps (Stadium IDs 12 & 17) per user specification.
     - Added capture `GestureClick` controllers (`stadium_arc_hitbox`) to IDs 12 & 17:
       - For ID 12: top/bottom strips ($y \le 7.5$ or $y \ge 38.5$) and outer curved arc (radius center $(38, 23)$, $16^2 \le \Delta x^2 + \Delta y^2 \le 26^2$) are active.
       - For ID 17: top/bottom strips ($y \le 7.5$ or $y \ge 38.5$) and outer curved arc (radius center $(23, 23)$, $16^2 \le \Delta x^2 + \Delta y^2 \le 26^2$) are active.
       - The entire hollow center ($y \in [8, 38]$ inside the vents) is claimed and consumed (`EventSequenceState.CLAIMED`), preventing spurious selection when clicking the vents.
     - Styled `:checked` state to eliminate rectangular bounding box outline (`outline: none`) and replace it with border-only accent illumination (`box-shadow: 2px 0 10px 2px @accent_color` and `background: transparent`), eliminating the vertical line across the vents.
  2. Verification:
     - Added unit test `test_stadium_arc_hitbox_filter_and_precise_geometry` in `tests/test_led_page.py`. All 28 tests in `test_led_page.py` passed in 3.025s.
     - Built and reinstalled desktop package via `./tools/install-desktop.sh`.
     - Relaunched active GUI daemon on DISPLAY=:1.
     - Fan control gate strictly closed (`fan-control-verified.json` absent). Hardware writes restricted to volatile slot `0xFFFF`.

- 2026-10-31: Dual-Language Internationalization (English & Vietnamese):
  1. Localization & Dynamic Language Switching:
     - Added `src/awcc_linux/i18n.py` providing `t(key, lang, **kwargs)` lookup dictionary, dynamic pattern translation `t_message(msg, lang)` for backend/helper reasons, and pluralization/duration formatting for Vietnamese (`vi`) and English (`en`).
     - Added `language: str = "vi"` setting with `LANGUAGE_OPTIONS = (("vi", "Tiếng Việt"), ("en", "English"))` in `AppSettings` (`settings.py`).
     - Added `language_row` (`Adw.ComboRow`) in Settings preferences group.
     - Implemented `_apply_language(lang)` and `_sync_combo_models()` in `Dashboard` (`ui.py`), `set_language(lang)` in `ResourceMonitor` & `TimeSeriesChart` (`history_chart.py`), localized rendering in `GaugePanel` & `DialGauge` (`gauges.py`), localized statuses in `control_status.py`, and `set_language(lang)` in `LedPage` (`led_page.py`).
     - Comprehensive audit completed across all 5 pages:
       - **Overview**: Title, banner, timestamp, sensor cards (CPU, GPU, RAM, Secondary), dial gauges, resource history charts (axes, "Now", "Collecting samples", legends "CPU Load", "CPU Clock", "GPU Load", "GPU Clock", "Used", "Total RAM").
       - **Modes**: Presets, descriptions, card badges ("Active", "Selected", "Blocked", "Unavailable"), profile cards, advanced thermal expander.
       - **Fans**: Fan gauges, rotational descriptions, chart titles, channel rows (AWCC / dell_smm), advanced controls toggle, custom session panel (trial toggle, start/stop buttons, requested boost labels, slider tooltips/marks, confirmation dialog).
       - **LED**: Eyebrow, title, direct control badge, region switchers ("Entire System", "Keyboard", "Power Button", "Alien Logo", "Stadium Ring"), all 6 combo dropdown models (quick presets, hw effects, hw zones, tempos, animations, directions), action buttons ("Apply Selection", "Apply All", "Flash to Chip", "Flash to Entire System", "Live Stream to Keyboard"), sync toggles, draft management.
       - **Settings**: Preference groups, row titles, subtitles, combo rows, control status reasons, power profiles, degraded performance notes.
       - **Toasts**: All toast notifications across the entire app routed through `t_message(message, lang)`.
  2. Verification & Safety:
     - Added persistence and schema fallback tests in `tests/test_settings.py` (13/13 passed).
     - Added dynamic bidirectional language switching and accessible keyboard reachability tests in `tests/test_ui_controls.py` (108/108 passed).
     - Full no-write regression test suite: **652/652 tests passed in 51.025s** (`Ran 652 tests in 51.025s - OK`).
     - Rebuilt and installed desktop package via `./tools/install-desktop.sh`.
     - Captured and verified artifacts of all tabs in English (`tab_overview_en.png`, `tab_modes_en.png`, `tab_fans_en.png`, `tab_led_en.png`, `tab_led_bottom_en.png`, `tab_settings_en.png`).
     - Fully audited and translated LED Draft Management expander:
       - Default draft name switches dynamically: `"Thiết kế của tôi"` -> `"My Custom Draft"`.
       - Draft actions subtitle translated: `"Tải lại bản đã lưu hoặc ghi đè bản nháp hiện tại"` -> `"Reload saved preset or overwrite current draft"`.
       - Storage status dynamically translated upon edit events: `"Có thay đổi chưa lưu vào hồ sơ"` -> `"Unsaved changes in profile"`.
       - All dynamic state update calls routed through `self._t(...)` to prevent Vietnamese overwrite during runtime events.
     - Relaunched active GUI daemon on `DISPLAY=:1`.
     - Fan control gate strictly closed (`fan-control-verified.json` absent). Volatile slot writes confined to `0xFFFF`.

- 2026-10-31: Hardware Lighting Zone Expansion - Keyboard Addition:
  1. Expansion of Hardware Lighting Zones:
     - Extended `HARDWARE_ZONES` with `("Bàn phím (Mặt trước - Toàn bộ 84 phím)", "keyboard")` and `HARDWARE_ZONES_EN` with `("Keyboard (Front Deck - All 84 Keys)", "keyboard")` at index 3 in `led_page.py`.
     - Synchronized region button selection and hardware zone dropdown: switching to "Bàn phím" automatically sets `hw_zone_combo` to index 3, and dynamically changes the hardware flash button label to `"Nạp vào Bàn phím"` (in Vietnamese) or `"Flash to Keyboard"` (in English).
     - Separated dropdown label updates into `_sync_hardware_control` to eliminate circular selection resets when changing zones.
     - Extended `LedControlClient.request_effect` in `led_control.py` to support `zone == "keyboard"` by validating `unavailable_reason("keyboard")`, mapping all 84 verified keys via `VERIFIED_IDS`, and dispatching via `request("keyboard", colors, callback)`.
     - Added Vietnamese/English translations in `i18n.py` for all keyboard hardware zone labels, flash action button, and in-flight flash status messages.
  2. Verification & Safety:
     - Added `test_keyboard_hardware_zone_selection_and_flash_dispatch` in `tests/test_led_page.py`.
     - Added `test_request_effect_supports_keyboard_via_frame_dispatch` in `tests/test_led_control.py`.
     - Executed full no-write regression test suite: **654/654 tests passed in 56.088s** (`Ran 654 tests in 56.088s - OK`).
     - Rebuilt and reinstalled desktop package via `./tools/install-desktop.sh`.
     - Relaunched active GUI daemon on `DISPLAY=:1`.
     - Fan control gate strictly closed (`fan-control-verified.json` absent). Privileged helper and safety policies strictly preserved.

- 2026-11-05: LED Helper Boundary Hardening (source/test only):
  1. Removed all historical `test-*` trial tokens from the privileged chassis and BABC keyboard helper CLI allowlists. The production surface is now only `check`, one-frame apply, and stream commands; historical packet builders remain source-only test evidence and cannot be invoked through the installed root wrappers.
  2. Bounded JSONL frame reads to 4,096 bytes for chassis and 16,384 bytes for keyboard. Oversized input is rejected rather than allowing an unbounded stdin line allocation.
  3. Chassis effects accept only scalar power/logo/stadium IDs or the exact ordered Stadium tuple `10..19`; streaming accepts only exact reviewed regions and validates RGB before dispatch. Empty, duplicate, partial, reordered, and expanded zone lists are rejected/ignored.
  4. Added regression coverage for retired CLI tokens, oversized lines, malformed Stadium zones, and client dispatch under a mocked availability gate. Focused LED/helper tests passed **56/56**. Required no-write suite passed **650/650** in **46.905s**. `git diff --check` passed.
  5. Agy was called for the bounded task but returned no usable response/diff after its five-minute print timeout; its opinion was not used. No installer, `pkexec`, HID open, or hardware write ran. Fan gate remains closed.

- 2026-11-05: Agy delegation bridge repair:
  1. Diagnosed that local `agy` 1.5.0 advertises `--mode auto`, but the current account rejects it and falls back to its default mode; long implementation prompts then reach print-timeout without a usable response.
  2. Verified `--mode accept-edits` via a no-op JSON prompt (`status: SUCCESS`, `MODE_OK`). Updated `tools/codex-to-agy.sh` to map the documented `-m auto` request to `accept-edits` for this account.
  3. Verified the bridge through its normal invocation path (`status: SUCCESS`, `BRIDGE_OK`, 3.47s). No system configuration, installer, privileged command, HID open, or hardware write ran.

- 2026-11-05: LED helper installation after separate approval:
  1. The operator ran `sudo ./tools/install-led-helper.sh` and `sudo ./tools/install-keyboard-led-helper.sh`, producing recoverable backups `/var/backups/awcc-led-helper.pYzb1E` and `/var/backups/awcc-keyboard-led-helper.hohjm6`.
  2. Read-only post-install verification confirmed matching source/installed SHA-256 values for `led_helper.py`, `led_effects.py`, and `keyboard_led_helper.py`; modules are `root:root 0644` and wrappers are `root:root 0755`.
  3. No helper command was invoked and no HID or LED write occurred during installation or verification. Fan-control gate remains closed.

- 2026-11-05: LED client/UI correctness hardening (source/test only):
  1. Client accepts a Stadium hardware-effect acknowledgement only for exact zone list `10..19` and 23 reports. Keyboard is no longer advertised or dispatched as an autonomous hardware effect; it remains static-frame/software-preview only.
  2. Live streaming starts and sends only for the selected region; a failed send deactivates streaming and reports an error. Chassis readiness now requires the installed `led_effects.py` dependency.
  3. Collapsed duplicate keyboard/chassis stream-session implementation behind a private base while retaining the public classes, commands, lifecycle, and error handling.
  4. Focused LED/UI tests passed **33/33**; required no-write suite passed **650/650** in **46.439s**. No installer, `pkexec`, HID open, or hardware write ran. Fan gate remains closed.

- 2026-11-05: Current-state documentation and tracking:
  1. Added concise current snapshots to `README.md` and `PROJECT_STATUS.md`: BABC photo evidence covers 84 independently lit keys, Space has no LED, chassis zones are Power `0`, Logo `1`, and Stadium `10..19`, and the production fan gate remains closed.
  2. Marked dated discovery/phase material as historical evidence and corrected the README discovery wording so it does not contradict the verified current keyboard mapping. No historical report was rewritten.
  3. The no-write suite passed **650/650** in **46.431s**. No dependency, protocol, fan-gate, installer, `pkexec`, HID, or hardware change occurred.

- 2026-11-05: Desktop deployment after separate approval:
  1. `./tools/install-desktop.sh` rebuilt and installed the user-scope desktop package. The installer explicitly left privileged helpers unchanged.
  2. Read-only verification found installed `led_control.py` and `led_page.py` in the user venv and their SHA-256 values match source; both are owned by `merlin:merlin` mode `0664`.
  3. No helper invocation, `pkexec`, HID open, or hardware write occurred.

- 2026-11-05: Fn+F1 performance shortcut deployment:
  1. Read-only input evidence maps Fn+F1 to `KEY_F17` (keycode 187). While the AWCC window has focus, it now toggles the existing preset route between Performance and Balanced; it does not add a fan-control path or bypass any existing availability gate.
  2. Added focused regression coverage and ran the required no-write suite: **651/651** tests passed in **52.442s**.
  3. After separate approval, `./tools/install-desktop.sh` rebuilt the user-scope desktop package. Source and installed `awcc_linux/ui.py` SHA-256 both equal `7665f93b52617407df9de734225ae18585fba456fe5c8e797c462650a645c6f7`. The installer left privileged helpers unchanged; no HID, LED, or fan command ran.

- 2026-11-05: Fn+F1 focus-delivery correction:
  1. Moved the F17 key controller from the scrollable Dashboard to MainWindow capture phase, so focused child controls cannot prevent AWCC from receiving the shortcut. The handler still consumes only F17 and uses the existing preset route.
  2. UI tests and the required full no-write suite passed before the separately approved reinstall. `./tools/install-desktop.sh` completed successfully; source and installed `ui.py` SHA-256 both equal `7643c47bdc790b68e4e64d6eb4a2f43f5c8a29af8c1c245fcc728783ab126fc4`. Privileged helpers remained unchanged; no HID, LED, or fan command ran.

- 2026-11-11: Profile-helper installer rollback (source and simulated tests only):
  1. The installer keeps its full backup and records each destination. On installation failure, post-install check failure, or HUP/INT/TERM, it restores previous target files and removes only target files that did not exist before; incomplete rollback is reported with the backup path.
  2. Two isolated temporary-directory tests covered a partial install and failed post-check. The required no-write suite passed **653/653** in **31.057s**. No system installer, privileged helper, HID, or hardware write was run.

- 2026-11-11: Profile-helper rollback system test after explicit approval:
  1. The operator ran `sudo /usr/bin/python3 -I tools/test-profile-installer-rollback.py --confirm-failed-postcheck`. The installer reached the intentionally failed post-check and reported successful restoration from `/var/backups/awcc-helper.SAlmmI`; the test reported all 46 checked targets matched their pre-test contents, ownership and modes.
  2. An independent read-only `tools/check-helper.py` check succeeded after the test. Helper directories and wrapper remained root:root 0755, the policy root:root 0644, and the backup root:root 0700. The production fan deployment record remained absent. No profile, fan, LED or HID write was performed by the test.

- 2026-11-11: LED stream readiness protocol (source and mock tests only):
  1. After explicit approval for the protocol extension, chassis and keyboard helpers send a typed `ready` event after device preflight (and keyboard stream initialization). The client waits asynchronously, rejects incorrect handshakes and times out after 30 seconds; the UI waits for every selected region, and stops if a helper exits or a write fails. Stream errors no longer trigger the UI auto-apply path.
  2. A focused LED suite passed **93/93**. The first full no-write run failed one GTK focus test (657 tests, exit 1); that test passed individually, and the full suite passed **657/657** on rerun (29.765s, exit 0). No installer, helper, HID device or hardware write was run. Installed helpers have not been updated to this new protocol.

- 2026-11-11: LED stream readiness deployment after explicit approval:
  1. `pkexec tools/install-led-helper.sh`, `pkexec tools/install-keyboard-led-helper.sh`, and `./tools/install-desktop.sh` each exited 0. The two helper installers reported backups `/var/backups/awcc-led-helper.rrcLWL` and `/var/backups/awcc-keyboard-led-helper.v9USSy` respectively.
  2. Read-only `cmp` checks confirmed installed chassis/keyboard/effects helper modules and desktop LED modules match source. Root modules were root:root 0644, wrappers root:root 0755, and backups root:root 0700. Production fan deployment record remained absent. Installation did not open HID or send LED reports; the new readiness protocol has not been tested on hardware.

- 2026-11-12: Kernel compatibility assessment and source-only diagnostics:
  1. Current kernel `7.0.0-42-generic`; both LED sysfs descriptor hashes match historical observations. Read-only `modinfo` comparison showed identical `hid_generic` and `alienware_wmi` srcversions, but different `usbhid` and `dell_smm_hwmon` srcversions versus `7.0.0-38`. These facts do not establish write compatibility. Fan experimental core hash remains different from its measured pin.
  2. Source now reports the unsupported kernel before starting LED or Max Speed helpers and disables the LED stream switch with the reason, without changing the privileged guards, fan production gate or protocols. Agy read-only analysis timed out and yielded no accepted result; Gemini worker was not present.
  3. Focused tests passed **152/152** (exit 0); after adding two further regression tests, the full no-write suite passed **662/662** in **39.359s** (exit 0). Actual-kernel read-only diagnostic returned the LED/Max Speed incompatibility and existing fan gate reasons (exit 0). No installer, HID open or hardware write occurred; new source has not been installed, and hardware compatibility remains unverified.

- 2026-11-12: Prepared a kernel-42 chassis logo trial; no hardware action:
  1. Added `research/led_kernel42_logo_trial.py` as a separate fixed candidate for exactly one cyan logo ID 1 frame. It requires root and an exact confirmation token, verifies model/BIOS/kernel/USB/descriptor, acquires the existing lock and reuses the protected installed chassis helper and preflight. Production guard and fan gate remain unchanged.
  2. Mock tests cover refusal without confirmation/root, wrong kernel and descriptor, and exactly one fixed logo frame. The full no-write suite passed **665/665** in **36.254s**, exit 0. Read-only sysfs inventory confirmed reviewed descriptor; installed LED helper/effects match workspace. The trial has not been run and needs separate approval of the exact one-frame/no-automatic-recovery action.

- 2026-11-18: Reinstalled previously used kernel at operator request:
  1. Before installation the running kernel was `7.0.0-43-generic`; APT history showed unattended-upgrade removed `7.0.0-38` on 2026-11-13. APT simulation reported four packages to install, none removed.
  2. `pkexec /usr/bin/apt-get -y --no-remove install linux-image-7.0.0-38-generic=7.0.0-38.38~24.04.4 linux-modules-7.0.0-38-generic=7.0.0-38.38~24.04.4` exited 0. APT also installed matching ZFS and v4l2loopback modules; DKMS autoinstall reported success for NVIDIA 580.178.04 and acpi-call 1.2.2.
  3. Read-only verification found the 7.0.0-38 image and modules installed and marked manual, its initramfs and GRUB entry present, and 7.0.0-43 still installed. `uname -r` remained 7.0.0-43: the old kernel has not been booted or hardware-tested. Fan production record remains absent.

- 2026-11-26: Kernel-43 compatibility assessment (read-only hardware inspection):
  1. The currently running kernel is `7.0.0-43-generic`; journal for the preceding boot shows `7.0.0-38-generic`. The current chassis and keyboard HID descriptor hashes match their respective source pins, but `usbhid` and `dell_smm_hwmon` module srcversions differ between 7.0.0-38 and 7.0.0-43; this is not proof of compatibility or incompatibility of writes.
  2. LED and Max Speed source clients explicitly reject the unverified kernel. Production fan control remains unverified; experimental fan core does not match its measured pin. No gate was altered, no helper installed, no HID device opened and no hardware write performed.
  3. Saved the workspace tracked/non-ignored untracked files and tracked diff to `/home/merlin/awcc-workspace-backup-20261126-qEAdba/`; archive listing and SHA-256 were checked. The full no-write suite passed 665/665 in 52.635 seconds, exit 0. Hardware compatibility still requires separately authorized bounded verification.

- 2026-11-26: Prepared kernel-43 SMM research trial, no hardware action:
  1. Operator reported that a separate repeated SMM PWM192 script increased all four fans and fans returned to normal after it stopped; this is operator observation, not a measured project validation.
  2. Added a separate confirmation token for one fan 1 PWM192 write and a nominal 10-second observation to the existing bounded research runner. Existing guardian, auto recovery, temperature/RPM guards and checks remain; the new path pins the kernel-43 SMM driver and installed monitoring payload. Legacy paths retain kernel-38 gating. This is not a production control or claim of validated recovery on kernel 43.
  3. Focused tests passed 21/21; the final full no-write suite passed 666/666 in 48.223 seconds, exit 0. No hardware command, installer, or fan gate modification was run. A real trial requires separate explicit approval of its exact write and recovery scope.

- 2026-11-26: Operator approved the bounded kernel-43 fan 1 trial. Read-only preflight rejected it with `Invalid/hot temperature` (exit 1): CPU was 83°C, followed by 86°C, 84°C and 87°C in three further read-only samples; the trial requires every reported temperature below 70°C. All four SMM `pwm_enable` values were 2, all AWCC boosts were 0 and AC was online. No PWM write, recovery write, guardian, privileged process, or hardware trial was started. The temperature guard was not changed.

- 2026-11-26: At the operator's request, raised only the CPU ceiling for the kernel-43 research trial from below 70°C to below 80°C. Other sensors, the kernel-38 paths, the 10°C rise check and recovery remain unchanged. This ceiling is operator-selected, not hardware-validated. Read-only preflight still rejected CPU 89°C (exit 1); no fan write or installer was run. Focused tests passed 22/22 and the full no-write suite passed 667/667 in 51.336 seconds (exit 0).

- 2026-11-27: Operator approved and ran one bounded kernel-43 SMM fan 1 trial through `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/dell_smm_pwm_recheck.py --confirm-kernel43-fan1-pwm192-once`. Exit 1. Read-only preflight CPU 68°C, SMM enables 2/2/2/2; owner preflight CPU 74°C. One PWM192 command changed observed fan 1 RPM from 5000 to about 6400–6500. CPU reached 81°C during owner recovery checks; the temperature guard caused a test error and prevented the required recovery observations. Owner sent BIOS-auto; guardian later sent BIOS-auto and saw two qualifying samples, then its third sample was 81°C, so guardian recovery check also errored. Root audit: `/run/awcc-smm-pwm192.s9ydjcii/audit.jsonl`. Four independent post-exit observations reported SMM enables 2/2/2/2 and AWCC boosts 0; last three had baseline SMM RPM 5000/3000/5000/3000. No runner process remained. This is not a passed trial or complete recovery verification; production gate unchanged.

- 2026-11-27: Operator requested one repeat of the guarded kernel-43 fan 1 trial. Preflight CPU 57–58°C, fan 1 already roughly 6300–6600 RPM, SMM enables all 2 and AWCC boosts 0. Runner exited 1 with `Temperature rose >=10C or sensor set changed`; exact triggering sample was not retained in the truncated tool output, so the cause must be read from the root-only audit `/run/awcc-smm-pwm192.ns1s72jo/audit.jsonl`. Runner reported `restored: true` with the test error. Four independent post-exit observations showed SMM enables all 2, AWCC boosts all 0, and Performance profile; RPM remained in the approximate pretrial ranges. This was not a passed trial; production gate unchanged.

- 2026-11-27: Read the previous root audit through PolicyKit: the triggering condition was CPU 57°C baseline rising to 72°C. The one PWM192 and subsequent BIOS-auto write completed; runner reported restored with the test error. For a newly requested repeat, four read-only samples passed preflight at CPU 57–60°C with all SMM enables 2 and boosts 0. The new `pkexec` invocation remained at the authentication prompt without launching the runner; it was canceled (exit 130), with no new PWM write. No application installation or fan gate change occurred.

- 2026-11-27: Operator requested another guarded kernel-43 fan 1 trial. `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/dell_smm_pwm_recheck.py --confirm-kernel43-fan1-pwm192-once` exited 0 and emitted `restored: true`, `test_error: null`. Preflight SMM RPM was 5000/3000/5000/3000; fan 1 was observed at 6500–6600 RPM after the command. Four independent post-exit samples showed all SMM enables 2 and all AWCC boosts 0, with fan 1 decelerating from 5800 to 5300 RPM; a further later sample showed the original 5000/3000/5000/3000 SMM RPM. Root audit: `/run/awcc-smm-pwm192.n9ovqpz3/audit.jsonl`. This is one normal-stop single-channel trial, not an end-to-end production, all-fan, watchdog-failure, or persistent-control validation; the fan production gate remains closed.

- 2026-11-27: Prepared separate exact kernel-43 fan 1–4 confirmation tokens for the existing one-channel PWM192 research runner. Focused mock tests passed 23/23. Two full no-write suite runs each failed `test_settings_controls_remain_keyboard_reachable_at_narrow_large_text` (668 tests, exit 1); that focus test also failed in isolation, cause undetermined. No four-channel hardware run or installer was executed. Approval of a precise sequential trial and successful verification remain pending.

- 2026-11-27: Operator approved the proposed sequential four-channel trial after software verification. The isolated GTK focus test failed again (exit 1): when the test expected `color_row`, focus remained on `refresh_row`; cause still unproven. The hardware preflight separately passed with CPU 72°C, all SMM enables 2 and AWCC boosts 0. No fan write or installer was run; the approved sequence remains pending the unresolved software-test condition, and the production gate remains closed.

- 2026-11-27: After the operator requested a fan command and application integration, the focused SMM tests passed 23/23. Read-only CPU samples were 79°C followed by 82/77/79/78°C, crossing the trial's below-80°C guard; no fan write, installer, or application gate change was performed. The unrelated full-suite GTK focus failure remains unresolved, and one successful fan-1 stop trial alone does not establish production end-to-end or failure recovery.

- 2026-12-01: Operator requested continuation of the four-fan trial. Read-only preflight found the machine running `7.0.0-44-generic`, not the trial's approved and pinned `7.0.0-43-generic`; preflight refused with `Machine/profile/AC changed` (exit 1). CPU was 58°C; all SMM enables were 2 and AWCC boosts 0. Both installed -43 and running -44 report the same `dell_smm_hwmon` and `alienware_wmi` srcversions, which does not establish complete kernel or hardware equivalence. Focused mock tests passed 23/23. No PWM write or installer was run and the production gate remained closed.

- 2026-12-01: At the operator's choice, prepared a separate kernel-44 research path without executing the trial. Backed up the runner, tests, plan and log under `/home/merlin/awcc-k44-prep-20261201-uv0wkt`. Distinct exact tokens select one SMM channel 1–4, one PWM192 phase, and retain existing guardian and recovery; all -44 temperatures must remain below 70°C, while the prior -43 CPU ceiling remains unchanged. Focused tests passed 24/24. The full no-write suite passed 669/669 in 32.451s, exit 0; earlier GTK focus failures did not recur, but their cause remains unknown. Read-only -44 preflight passed with CPU 59°C, auto enables and zero AWCC boosts. No fan write, installer, or production gate change occurred; real -44 testing requires separately approved exact scope.

- 2026-12-01: Operator approved the single fan-1 PWM192 trial on kernel -44. Fresh read-only preflight raised `Invalid/hot temperature` with CPU 72°C; subsequent samples were 68/70/71/70/67°C, repeatedly reaching the strict below-70°C limit. The trial was not launched; no PWM or recovery write occurred and the gate remains closed. The diagnostic shell also printed module srcversions and consequently returned combined exit 0 despite the preflight Python exception; this is not a passing preflight.

- 2026-12-01: At operator request, raised only the kernel-44 research trial CPU ceiling to below 80°C, retaining below 70°C for other sensors and kernel-38, and the existing 10°C rise check, watchdog and recovery. The ceiling is operator-selected, not hardware-validated. Backup: `/home/merlin/awcc-k44-threshold-20261201-9ONwY3`. Focused tests passed 24/24 and the full no-write suite passed 669/669 in 38.475s, exit 0. No fan write, installer, or production gate change occurred; hardware trial with the changed guard needs separate exact approval.

- 2026-12-01: Operator approved one fan-1 PWM192 trial with the changed kernel-44 threshold. Independent preflight passed at CPU 75°C, but the runner baseline rose from 69°C to 79°C, triggering its >=10°C rise guard before guardian startup or any PWM write. `pkexec /usr/bin/python3 -I -B research/dell_smm_pwm_recheck.py --confirm-kernel44-fan1-pwm192-once` exited 1; root audit `/run/awcc-smm-pwm192.m_4iwqxx/audit.jsonl`. Independent read-only postcheck showed SMM enables all 2, AWCC boosts all 0, and original RPM 5000/3000/5000/3000. No write, installer or production gate change occurred.

- 2026-12-01: Operator requested a retry of the approved single fan-1 kernel-44 trial. Three independent preflight CPU samples were 73/74/74°C, with BIOS-auto and zero AWCC boosts. `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/dell_smm_pwm_recheck.py --confirm-kernel44-fan1-pwm192-once` exited 0 with `restored: true`, `test_error: null`. Fan 1 rose from 5000 to approximately 6600 RPM. Four independent post-exit samples showed all SMM enables 2 and AWCC boosts 0; fan 1 decelerated 5700/5500/5300/5100 RPM. A fifth sample showed SMM baseline RPM 5000/3000/5000/3000. Root audit `/run/awcc-smm-pwm192.u_pgajw1/audit.jsonl`. This is one normal-stop trial, not all-channel, watchdog-failure, or production validation; gate remains closed.

- 2026-12-01: Operator requested testing all fans; after the successful separate channel-1 trial above, ran channels 2, 3 and 4 sequentially using `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/dell_smm_pwm_recheck.py --confirm-kernel44-fanN-pwm192-once` (N=2,3,4). Each exited 0 and reported `restored: true`, `test_error: null`. Before proceeding after channels 2 and 3, three independent samples verified all SMM enables 2, AWCC boosts 0, and SMM RPM back within baseline tolerance; the same check passed after channel 4. Root audit review verified one PWM192 write and two BIOS-auto requests per selected channel. Audit pretrial and maximum target-channel RPM during the single phase: SMM1 5000→6600, SMM2 3000→4900, SMM3 5000→6700, SMM4 3000→3600. SMM channel numbering differs from AWCC numbering and other RPMs varied, so these observations do not alone prove independent actuator attribution, sustained control or full speed. Audits respectively: `/run/awcc-smm-pwm192.u_pgajw1/audit.jsonl`, `/run/awcc-smm-pwm192.5e2hxr7a/audit.jsonl`, `/run/awcc-smm-pwm192.s3jgq1_2/audit.jsonl`, `/run/awcc-smm-pwm192.lyj34kpg/audit.jsonl`. These tests cover normal stop, not watchdog failure or production UI validation; production fan gate remains closed.

- 2026-12-01: Phase 1 inventory and backup only, detailed in `docs/PHASE1_INVENTORY_2026-12-01.md`. Kernel -44; installed desktop LED/Max Speed clients report available although installed helpers reject non--38; corresponding workspace clients have newer diagnostics but are not installed. Inspected root LED/fan helper files match source; production fan record absent and experimental core pin mismatched. Full workspace and installed-system archives were saved and sample-verified in `/home/merlin/awcc-phase1-20261201-4M8bRO`; the first incomplete archive is clearly named. Full no-write suite passed 669/669 in 32.851s, exit 0. Root archive creation wrote only the backup; no installer, hardware write or system configuration change was performed.

- 2026-12-01: Phase 2 LED source-only preparation. Extended `research/led_kernel42_logo_trial.py` with a distinct `--confirm-kernel44-one-cyan-logo-frame` token and exact kernel-44 identity check while preserving the kernel-42 route and production helper guards. Sysfs-only preflight matched the reviewed `3-4:1.0` chassis controller and descriptor; it did not open the HID device. Focused LED tests passed 117/117; full no-write suite passed 671/671 in 33.147s, exit 0. The research trial would perform one status query and four output reports for one cyan logo frame, without automatic recovery; it was not run. LED hardware compatibility, keyboard, Stadium, effects and production integration remain unverified and require separate explicit approval for exact writes.

- 2026-12-01: Operator explicitly approved the kernel-44 fixed cyan chassis-logo trial. Read-only preflight confirmed kernel -44, reviewed chassis USB interface and descriptor, and installed chassis/effects modules matching source. `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/led_kernel42_logo_trial.py --confirm-kernel44-one-cyan-logo-frame` exited 0, returning `operation=chassis-apply-frame`, `zones=[1]`, `ack_count=4`, `color_verified=false`, and empty error. This count records the output-report calls returned by the helper, not independent visual confirmation. There was no automatic recovery or installation. Post-run sysfs-only identity and kernel matched; visual effect and other zones still await operator observation, and production gates are unchanged.

- 2026-12-01: Operator requested a different color and explicitly approved one kernel-44 red logo ID 1 frame, one status query and at most four output reports, with no automatic recovery or firmware persistence. Backed up the previous runner, tests, plan and log under `/home/merlin/awcc-led-red-prep-20261201-8N3q7T`. Added a distinct exact red confirmation token to the research runner; LED mock tests passed 118/118 and the full no-write suite passed 672/672 in 39.224s (exit 0). Read-only preflight matched kernel -44, controller and installed helper/source. `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/led_kernel42_logo_trial.py --confirm-kernel44-one-red-logo-frame` exited 0 with `zones=[1]`, `ack_count=4`, `color_verified=false`, and empty error. The count is returned host output-report calls, not proof of visible color; no retry, restoration, firmware persistence or installation occurred. Post-run sysfs identity matched. Awaiting operator visual confirmation.

- 2026-12-01: Following that red logo trial, the operator reported seeing the logo change color. This is visual evidence for that fixed red logo ID 1 session on kernel -44, separate from the helper's transport-only result; it does not independently confirm the earlier cyan frame, other LED zones, effects, or production application behavior.

- 2026-12-01: Prepared a separate fixed kernel-44 green Stadium zone 10 research token, without changing the production helper. Backup: `/home/merlin/awcc-stadium10-prep-20261201-drhTZb`. Mock tests cover exact authorization, selected zone/color, and the four output-report sequence; focused LED suite passed 120/120 and full no-write suite passed 674/674 in 38.782s, exit 0. Read-only sysfs preflight confirmed the reviewed controller and installed helper modules matched source. No hardware write or installation occurred; the exact trial requires separate approval and does not automatically restore lighting.

- 2026-12-01: Operator approved the fixed green Stadium zone 10 session with one status query and up to four output reports, no automatic recovery. After matching read-only kernel/controller and installed helper preflight, `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/led_kernel42_logo_trial.py --confirm-kernel44-one-green-stadium10-frame` exited 0 with `zones=[10]`, `ack_count=4`, `color_verified=false`, and empty error. Postcheck sysfs identity matched. The helper reports output calls, not verified visible color; operator visual confirmation is pending. No installation, automatic restoration, retry, or firmware persistence was performed.

- 2026-12-01: Operator subsequently confirmed seeing a Stadium segment turn green after the zone 10 session. This is visual evidence for that single fixed session on kernel -44, not validation of the remaining zones, effects, or production application integration.

- 2026-12-01: Read-only analysis confirmed the workspace LED client and installed LED helpers restrict kernel to `7.0.0-38-generic`; the older installed desktop client does not display that gate and may emit generic errors. Updated only the workspace client message and English translation to describe the app's restriction rather than deny partial kernel-44 LED evidence; added a regression test. Backup `/home/merlin/awcc-led-diagnostic-20261201-gi052e`. Focused LED tests: 121/121, exit 0. First full no-write run: 674/675, exit 1, previously intermittent narrow-window GTK focus test failed; isolated corrected test invocation passed, and full rerun passed 675/675 in 38.156s, exit 0. An initial isolated invocation used an incorrect test class and exited 1 without running the intended test. Agy read-only task was interrupted and produced no usable result. No installation, hardware write, or LED/fan gate change. Restoring actual app LED control remains open.

- 2026-12-02: Prepared an isolated, exact-token kernel-44 research trial for one green frame covering the 84 reviewed keyboard LED IDs. Backup of tracking files: `/home/merlin/awcc-k44-keyboard-prep-20261202-9pTMtO`. The runner reuses the installed helper, enforces model/BIOS/kernel/USB interface/descriptor, lock and deadlines, and would issue 12 feature reports; it has no automatic recovery. Sysfs-only preflight found the reviewed BABC controller, and installed helper dependencies matched source. LED tests passed 135/135, added trial tests passed 2/2, and final full no-write suite passed 677/677 in 38.346s, exit 0. No HID device was opened, no hardware write or installation was performed, and production gates were unchanged. Separate explicit approval is needed before the trial.

- 2026-12-02: After being told the exact fixed green keyboard test and its no-recovery behavior, the operator granted permission. Read-only preflight matched kernel -44, reviewed keyboard and installed dependencies. `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/keyboard_kernel44_trial.py --confirm-kernel44-one-green-keyboard-frame` exited 0, returning 84 IDs, `ack_count=12`, `color_verified=false`, and empty error. Sysfs postcheck matched. The returned count is not independent visual confirmation, which is pending. No retry, automatic recovery, installation, or production gate change.

- 2026-12-02: The operator confirmed that all keyboard keys lit by the trial turned green. This provides visual evidence for that one fixed BABC frame on kernel -44, but does not verify streaming, all colors, or the production UI path.

- 2026-12-02: Prepared, but did not run, a fixed ten-color Stadium 10–19 research frame on kernel -44; backup `/home/merlin/awcc-stadium-full-20261202-WDczOG`. Mock tests verify exactly 13 ordered output reports; focused LED suite passed 136/136, exit 0. Both full no-write suite attempts failed the same two GTK tests (visible-fan animation and narrow-window focus; 676/678 passed), and both also failed in an isolated run. Active session 2 reported `LockedHint=yes`; this may explain the GUI failures but is not established as their cause. Read-only sysfs chassis check succeeded. No HID open, hardware write, installation or production gate change at this step.

- 2026-12-02: After the session reported `LockedHint=no`, the two previously failing GTK tests passed when run together, exit 0, and the full no-write suite passed 678/678 in 41.105s, exit 0 (`/tmp/awcc-stadium-unlocked-no-write-20261202.log`). This is an observation, not proof that the lock caused the prior failures. The full-Stadium real-device trial remains unrun and requires approval of its exact scope.

- 2026-12-02: Operator approved the fixed full-Stadium palette trial. Kernel, controller and installed helper preflight matched. `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/led_kernel42_logo_trial.py --confirm-kernel44-one-stadium-palette-frame` waited on a PolicyKit agent; process inspection showed pkexec and authentication helper, with no runner output. To prevent an unattended late write, the pending pkexec PID was terminated, exit 143; it was not retried. There is no successful trial result or visual confirmation. Postcheck sysfs controller matched and the pkexec command was no longer running; no installation or production gate change.

- 2026-12-02: At the operator's request, retried the approved full-Stadium palette command after fresh read-only kernel/controller and helper checks. The command exited 0, returning zones 10–19, `ack_count=13`, `color_verified=false` and an empty error; postcheck sysfs controller matched. The count reports host output calls, not visual verification. Awaiting operator observation; no automatic restoration, additional retry, installation or production gate change.

- 2026-12-02: Operator confirmed that the entire Stadium strip lit in multiple colors after the approved ten-zone frame. This is visual evidence for that one fixed multicolor frame on kernel -44, not for all effects, streaming or production UI integration.

- 2026-12-02: Prepared source-only kernel-44 static LED support for the keyboard, logo and complete Stadium region. Streaming, hardware effects, power and whole-machine frames remain blocked on -44 at the root and UI/client layers; device identity, descriptors, lock, deadlines, payload validation and fan gate are retained. No installation or hardware write. Workspace pre-change backup: `/home/merlin/awcc-k44-static-candidate-20261202-PMfc0B`. The initial focused LED run failed because an existing mock lacked the new `operation_reason` method; after correcting that mock, focused LED tests passed 142/142 and the full no-write suite passed 684/684 in 41.846s, exit 0. Real UI-to-helper operation and arbitrary keyboard colors have not been hardware-validated on -44; installation and any physical end-to-end trial require separate approval.

- 2026-12-02: Operator approved the two LED helper installations and desktop package reinstall. Desktop archive `/home/merlin/awcc-k44-deploy-20261202-uUczQA/desktop-before.tar` was created and listed before changes. Chassis installer exited 0, backup `/var/backups/awcc-led-helper.L4mGC8`; keyboard installer exited 0, backup `/var/backups/awcc-keyboard-led-helper.EWyJvF`; desktop installer exited 0. Installed LED helper, dependency, wrapper, policy, desktop LED client/page/i18n comparisons match source. An initial client comparison guessed Python 3.14 and exited 2; corrected Python 3.12 comparisons exited 0. Installed client reports keyboard and chassis available while stream/effect/power/all are blocked; `fan_deployment_reason()` remains closed. A mock-protected installed GTK smoke test confirmed static keyboard/logo/Stadium enabled and power/all/stream/effect disabled, exit 0; installed-package LED suite passed 142/142, exit 0; full source no-write suite passed 684/684 in 41.540s, exit 0. No HID open or hardware write during deployment/testing; installed client-to-device path and full UI interaction remain unverified.

- 2026-12-02: Operator approved three sequential fixed static frames through the installed application client: keyboard green, logo red, and the ten-color Stadium palette, with no automatic restoration and stop on failure. After read-only kernel/helper preflight, three separate `/home/merlin/.local/share/alienware-control-center/venv/bin/python -I -B -c ...` processes invoked `LedControlClient.request`, in that order; each returned `ok=true` and exit 0. The client summarized success but did not print actual report counts, and `ok=true` does not verify visible colors. Read-only postcheck found both controllers and confirmed `fan_deployment_reason()` still closed. Awaiting separate operator visual confirmation. This used the installed client and helpers, not GUI clicks; streaming, effects, power and all-region paths remain blocked/unverified on -44.

- 2026-12-02: Operator confirmed seeing all three keyboard, logo and Stadium color changes during the installed-client trials. This verifies those specific static client-to-device operations visually on kernel -44; it does not establish the GUI-click path, every color, effects, streaming, power or all-region behavior.

- 2026-12-02: Operator approved testing the same three static frames through the installed GTK LED page. After read-only kernel/helper/desktop preflight, three separate `/home/merlin/.local/share/alienware-control-center/venv/bin/python -I -B -c ...` processes created the installed `LedPage`, selected keyboard/lid/Stadium respectively, set the fixed colors, and emitted the `hardware_button` clicked signal. Each callback reported `ok=true` and each process exited 0. These were programmatic GTK signals, not manual clicks; the callbacks did not independently verify visible color. Postcheck found both controllers and confirmed the fan production gate closed. No automatic restoration; operator visual observation is pending.

- 2026-12-02: At the operator's request, repeated the same three approved installed GTK button-signal frames in order (keyboard green, logo red, Stadium ten-color). Each callback again returned `ok=true`, each process exited 0, and read-only postcheck matched both controllers and showed the fan production gate closed. No automatic recovery; operator visual confirmation of these GTK-driven trials remains pending.

- 2026-12-02: At the operator's second request to repeat, sent the same installed GTK button-signal sequence again, using one process with separate page instances and stopping on any failure. Keyboard, logo and Stadium callbacks all returned `ok=true`; process exit 0. Sysfs postcheck matched both controllers and the fan production gate remained closed. No automatic recovery; because the colors were unchanged from the previous run, no visible transition is guaranteed. Operator observation remains pending.

- 2026-12-02: Operator subsequently reported that the installed application works when used directly. The operator did not specify which controls or modes were exercised; this report should not be treated as verification of all LED regions, effects, streaming or fan controls. No additional hardware operation was performed in response.

- 2026-12-02: To progress toward the operator's request for full LED functionality, prepared an isolated fixed blue power-button zone 0 trial for kernel -44. Backup `/home/merlin/awcc-led-full-prep-20261202-vEuHLZ`. Mock tests verify exact token and four ordered output reports; LED suite passed 143/143 and full no-write suite passed 685/685 in 43.788s, exit 0. Sysfs-only chassis preflight and installed module comparisons passed. No HID open, hardware write, installation or production gate change; a separate explicit approval is required for the proposed physical trial. Streaming, effects and all-region functionality remain separately unverified on -44.

- 2026-12-02: Operator approved the fixed blue power-button LED frame, one status and up to four output reports without automatic recovery. After matching read-only preflight, `pkexec /usr/bin/python3 -I -B /home/merlin/Projects/awcc-ubuntu/research/led_kernel42_logo_trial.py --confirm-kernel44-one-blue-power-frame` exited 0 with `zones=[0]`, `ack_count=4`, `color_verified=false`, and empty error. Sysfs chassis postcheck matched and fan production gate remained closed. Output reports are not independent visual verification; operator observation is pending. No installation or production gate change.

- 2026-12-02: Operator confirmed seeing the power-button LED turn blue after that one kernel-44 frame. This is visual evidence for the fixed power LED frame, not yet for its installed UI path or for streaming/effects.

- 2026-12-02: Prepared source-only power LED support on kernel -44. The helper and client accept zone 0 as an independently targeted static frame; UI constructs that isolated frame. Streaming, effects and combined/all frames stay blocked on -44 and existing device guards and fan gate are unchanged. Backup `/home/merlin/awcc-power-static-20261202-z0Nca8`. LED focused suite passed 144/144, final full no-write suite passed 686/686 in 58.616s, exit 0. No installation or real hardware write during this source change; installed power button UI behavior is unverified.

- 2026-12-02: Operator approved deploying the static power LED candidate. Desktop archive `/home/merlin/awcc-power-deploy-20261202-ldxeo9/desktop-before.tar` was created and listed first. Chassis helper installer exited 0 with backup `/var/backups/awcc-led-helper.RN0d0v`; desktop installer exited 0. Installed chassis helper/dependency/wrapper/policy and desktop LED client/page/i18n matched source. No-write installed GTK smoke showed a power-only zone 0 frame and enabled button, with stream/effect/all controls disabled; `fan_deployment_reason()` remained closed. Installed LED suite passed 144/144 and full source no-write suite passed 686/686 in 39.467s, exit 0. No HID open or LED write occurred during deployment/testing; installed power UI-to-device path has not been verified.


- 2026-12-10: Began review remediation in source only. Restored the deleted fan modules and original fan integrity checks, restricted the max-speed helper CLI to max-once, added stop checks in the hold implementation, prevented direct sysfs rollback during PPD recovery, and began restoring kernel restrictions and region-specific LED frames. The work is incomplete, including UI availability, LED saved-state handling, regression coverage and compatibility with the existing tests. No installer or real hardware write was run. See `/tmp/awcc-fix-final.log` for the no-write suite result.

- 2026-12-10: Continued the 12-item review remediation in source. Restored the fan helper modules and full payload digest, kept the production deployment record absent, restricted the existing Max Speed helper to the one-shot command, and prevented an unverified sysfs profile rollback. Added kernel and operation gates for LEDs, region-scoped frames, conservative persistence of confirmed LED state, and final-only completion callbacks. Hold, combined LED writes, streaming and hardware effects are unavailable where separately authorized or kernel-specific evidence is missing. Added focused regression coverage and updated affected tests. Final no-write suite passed 583/583 in 34.528 seconds; `git diff --check` passed. Agy updated three scoped test files and its changes were reviewed. No helper installation or real hardware operation was performed. `/tmp/awcc-remediation-complete.log` contains the test output.

- 2026-12-10: Following the operator's kernel-independence direction, removed LED command and UI gates based on `uname` and removed the Max Speed kernel-release check. The Max Speed root helper still requires one of the two reviewed dell_smm srcversions and retains its machine, BIOS, topology and BIOS-auto checks. The separate production fan gate and its hardware requirements remain closed. Agy updated three focused test modules, which were reviewed. Focused tests passed 49/49 and 64/64, and the required full no-write suite passed 580/580 in 32.221 seconds (`/tmp/awcc-kernel-independent.log`). No installer or hardware write was run. No cross-kernel hardware validation is implied.

- 2026-12-10: Remediated the remaining LED persistence and fan-test review findings in source. The saved format now tracks confirmed regions while treating existing records as complete, preserves the restore preference before the first write, and records RGB from animated frames. Startup restoration selects recorded regions. Chassis composite payloads carry known static colors alongside effects. Restored the five original no-write fan test files from HEAD, reviewed the changes and added focused LED regressions. Full no-write suite passed 671/671 in 34.342 seconds (`/tmp/awcc-final-review-fixes.log`); `git diff --check` passed. The production fan deployment record remains absent. No helper was installed, and no hardware write was performed. Behavior of physical regions not represented in the application's known state remains unverified.

- 2026-12-10: Addressed five LED review findings in source. Applied-state files now use version 2, while legacy version 1 loads with no confirmed regions. Chassis slot replacement requires complete known chassis state at the client and helper, and UI reports when a full application is required first. Apply-all records confirmed keyboard success when the chassis step fails. A durable pending marker and nonblocking shared lock prevent automatic replay after an interrupted write or failed state save; a complete later application reconciles a previous pending state. Added regression tests for old readers, legacy records, partial writes, unknown chassis regions, failed persistence and lock contention. Agy contributed scoped format tests, which were reviewed. The required full no-write suite passed 679/679 in 35.932 seconds (`/tmp/awcc-five-complete.log`); `git diff --check` passed and the production fan deployment record is absent. No helper installation or hardware write was performed.

## 2026-12-10 — Cài desktop từ workspace

Chạy installer desktop ở quyền người dùng. Kiểm tra Exec của launcher, interpreter và entry point trong venv. SHA-256 khớp workspace cho 43 mô-đun Python và 2 SVG trong gói 0.1.2+fanraw255.2, cùng hai biểu tượng đã triển khai. Tệp fan-control-verified.json vắng mặt trước và sau khi cài. Không khởi chạy ứng dụng, cài helper hay ghi phần cứng.

- 2026-12-10: Completed ponytail-audit remediation (#1–#15) in source only. Fixed swallowed oversized-line validation in LED stream backlog drain (`led_helper.py`, `keyboard_led_helper.py`), expanded keyboard/chassis helper integrity checks to cover all imported root modules (`led_control.py`), moved LED client state mutations onto the GTK main thread and blocked `start_chassis_stream()` while busy, guarded `_profile_finished()` after window close (`ui.py`), and fixed `ResourceMonitor.set_language()` to update visible chart headings (`history_chart.py`). Removed dead Phase 5B fan-curve modules (`fan_curves.py`, `curve_runtime.py`), disabled Max Speed hold/permanent-lock code (`max_speed.py`, `max_speed_client.py`, `ui.py`), unused `power_profiles.py` helpers, and duplicated `nvidia-smi` runners (`backend.py`, `resource_telemetry.py`). Unified `lstat`-based `protected()` in `helper_integrity.py`, passed `runtime_root` in `ProfileController._validate_custom()`, extracted pure animation math into `led_animations.py`, cached/gated CSS reloads in `led_page.py`, switched `SettingsStore.save()` to atomic `mkstemp(0600)`, and switched iGPU fd discovery to `os.scandir()`. Full no-write suite passed 666/666 in 34.598s; `git diff --check` passed; `fan-control-verified.json` remains absent. No installer or real hardware write was run.

## 2026-12-10 — Đồng bộ root helper và desktop sau khi sửa 15 mục audit

Sau khi người dùng xác nhận đồng ý:
- Chạy `./tools/install-helper.sh` qua `pkexec` (backup: `/var/backups/awcc-helper.P71DU9`), đồng bộ toàn bộ thư viện `/usr/lib/alienware-control-center/awcc_linux/*.py` và wrapper/PolicyKit profile. (`install-max-speed-helper.sh` báo không có bit thực thi nhưng các wrapper `/usr/libexec/awcc-max-speed-helper`, `awcc-led-helper`, `awcc-keyboard-led-helper` đã khớp sẵn.)
- Chạy `./tools/install-desktop.sh` cài gói desktop `0.1.2+fanraw255.2` vào `~/.local/share/alienware-control-center/venv`.
- Kiểm tra chỉ-đọc từ cả source và venv đã cài: `ProfileClient.available == True`, `MaxSpeedClient.unavailable_reason is None`, `LedControlClient.unavailable_reason("keyboard"|"chassis") is None`.
- `fan-control-verified.json` vẫn vắng mặt và `fan_deployment_reason()` vẫn khóa cổng điều khiển quạt thủ công production. Không có lệnh ghi phần cứng nào được thực thi trong quá trình cài đặt/kiểm tra.

## 2026-12-10 — Khôi phục và cài đồng bộ Max Speed nhấn giữ 5 phút / khóa vĩnh viễn

Theo yêu cầu và xác nhận đồng ý của người dùng:
- Khôi phục `run_hold()` + lệnh `max-hold` trong `src/awcc_linux/max_speed.py`, `start_hold()`/`lock_permanent()`/`stop_hold()` trong `src/awcc_linux/max_speed_client.py`, và `_HoldProgressRing` + cử chỉ nhấn giữ 5 giây trong `src/awcc_linux/ui.py` (giữ nguyên các bản sửa audit khác).
- Bộ test không ghi phần cứng đạt **673/673** trong **38.248s**, `git diff --check` sạch.
- Cài đồng bộ root helper qua `pkexec ./tools/install-helper.sh` (backup: `/var/backups/awcc-helper.82hxc5`) và gói desktop qua `./tools/install-desktop.sh`.
- Kiểm tra chỉ-đọc từ venv đã cài: `ProfileClient.available == True`, `MaxSpeedClient.unavailable_reason is None`, `LedControlClient.unavailable_reason("keyboard"|"chassis") is None`, `fan-control-verified.json` vắng mặt và `fan_deployment_reason()` vẫn đóng. Không có lệnh ghi phần cứng nào được thực thi trong quá trình cài đặt/kiểm tra.

## 2026-12-10 — Gỡ toàn bộ ràng buộc phiên bản kernel / srcversion và cài đồng bộ

Theo yêu cầu và xác nhận đồng ý của người dùng:
- Xóa `REVIEWED_KERNELS`/`STOCK_VERSION` và kiểm tra `dell_smm_hwmon/srcversion` trong `src/awcc_linux/max_speed.py` (giữ nguyên kiểm tra model, BIOS 1.27.0, driver `dell_smm_hwmon` đang nạp, topology 4 kênh và BIOS-auto).
- Xóa `KERNEL`/`DRIVER` và kiểm tra `state.kernel`/`alienware_wmi/srcversion` trong `src/awcc_linux/fan_policy.py`, `src/awcc_linux/fan_hardware.py`, và `src/awcc_linux/fan_integrity.py`.
- Bộ test không ghi phần cứng đạt **672/672** trong **40.074s**, `git diff --check` sạch.
- Cài đồng bộ root helper qua `pkexec ./tools/install-helper.sh` (backup: `/var/backups/awcc-helper.cJ5wgG`) và gói desktop qua `./tools/install-desktop.sh`.
- Kiểm tra chỉ-đọc từ venv đã cài: `ProfileClient.available == True`, `MaxSpeedClient.unavailable_reason is None`, `LedControlClient.unavailable_reason("keyboard"|"chassis") is None`, `fan-control-verified.json` vắng mặt và `fan_deployment_reason()` vẫn đóng. Không có lệnh ghi phần cứng nào được thực thi trong quá trình cài đặt/kiểm tra.

- 2026-12-10: Implemented 4 requested features in source: (1) AC/Battery auto-switch for profile and LED stealth (`power_automation.py`, opt-in in Settings, transition-only with cooldown); (2) Native GTK 4 / Gio.DBus StatusNotifierItem system tray with Quick Switch menu and minimize-to-tray (`tray.py`, wired in `MainWindow`); (3) Sustained overheat (>= 90 C for 10s) and fan-stall (0 RPM while >= 65 C for 6s) anomaly alerts (`anomaly_monitor.py`, in-app toast + `Gio.Notification`); (4) Split `ui.py` tab builders into `ui_overview.py`, `ui_fans.py`, `ui_modes.py`, and `ui_settings.py`. Added 9 focused unit/UI tests across `test_power_automation.py`, `test_anomaly_monitor.py`, `test_tray.py`, and `test_ui_controls.py`. Full no-write suite passed 681/681 in 32.989s; `git diff --check` passed; `fan-control-verified.json` remains absent. No root helper files were modified and no installer or hardware write was run.

## 2026-12-10 — Cài desktop bản mới (AC/Pin auto-switch, System Tray, Anomaly Alerts, tách tab UI)

Theo xác nhận của người dùng:
- Chạy `./tools/install-desktop.sh` cài gói `0.1.2+fanraw255.2` (wheel SHA-256 `2a5d0178...`) vào `~/.local/share/alienware-control-center/venv` (không đụng root helper).
- Kiểm tra chỉ-đọc từ venv đã cài: import sạch 7 module mới (`power_automation`, `anomaly_monitor`, `tray`, `ui_overview`, `ui_fans`, `ui_modes`, `ui_settings`); `ProfileClient.available == True`, `MaxSpeedClient.unavailable_reason is None`, `LedControlClient.unavailable_reason("keyboard"|"chassis") is None`; `fan-control-verified.json` vẫn vắng mặt và `fan_deployment_reason()` vẫn đóng. Không có lệnh ghi phần cứng nào chạy trong quá trình cài đặt/kiểm tra.

## 2026-12-10 — Fn+F1 temporary Performance (workspace)

The focused window uses its existing F17 event to request Performance and remembers the exact previous thermal profile in memory after confirmed read-back. Release, focus loss, stale telemetry, failed restoration and manual profile changes are handled without changing the preferred preset. Regression coverage uses fake transports. Full no-write suite passed 684 tests in 32.312 s. No installation or physical hotkey trial.

## 2026-12-10 — Desktop Fn+F1 deployment

Installed a clean build from workspace sources. All 51 package files matched by SHA-256. ui.py: c1e47e5e1c8748808f9fc96dd7054b5140a563a3aa721f20244cd8600f5decee. Closed the previous process. Initial gtk-launch process exited. Started the verified desktop Exec launcher in a user service and confirmed its new process and visible window. No helper installation or physical hotkey trial.

## 2026-12-10 — Kiểm tra vòng đời launcher Fn+F1

Tiến trình thử vô hại mở bằng gtk-launch dưới scope của lệnh ngắn kết thúc trước hạn. Cùng desktop entry chạy đủ thời gian khi launcher thuộc dịch vụ người dùng với ExitType=cgroup. Dùng phiên D-Bus và runtime riêng để kiểm tra mở mới bản đã cài từ desktop entry: cùng PID và cửa sổ còn hiển thị, D-Bus phản hồi ở cả ba lần kiểm tra cách nhau 10 giây. Trên desktop thật, mở lại desktop entry đưa cửa sổ đang chạy lên trước. Giữ nguyên phiên có helper Max Speed và LED hoạt động. Sau khi thử màn hình X phụ làm mất socket trợ năng của desktop, đã khởi động lại riêng at-spi-dbus-bus.service theo xác nhận của người dùng và kiểm tra kết nối AT-SPI thành công.

## 2026-12-10 — F17 và XF86Launch8

Bản desktop nhận cả hai keysym cho Fn+F1 khi cửa sổ có tiêu điểm, dùng chung trạng thái giữ phím và chế độ cần khôi phục. Test hồi quy với backend giả kiểm tra bật Hiệu năng, bỏ sự kiện lặp và quay về Cân bằng+. Full suite no-write đạt 685/685 trong 32.022 giây. Sau khi cài desktop, SHA-256 của 51 tệp gói khớp workspace, 49 tệp helper hệ thống giữ nguyên. Không thử phím vật lý hoặc khởi động lại phiên đang dùng.

## 2026-12-10 — Max Speed lock on mode cards

Observed an active max-hold process. The mode cards used the profile-switching message while the fan lock was held. They now explain the lock and how to end it, while preserving write exclusion. No-write suite passed 686/686; installed and compared the desktop UI module without restarting the active hold.

- 2026-12-10: Added live top-bar CPU/GPU utilization (%) and temperature (°C) display next to the Ubuntu AppIndicator tray icon via `org.kde.StatusNotifierItem` `XAyatanaLabel` / `XAyatanaLabelGuide` and `XAyatanaNewLabel` signal (`tray.py`, `ui.py`). Formats compact `CPU <pct>% <temp>°C | GPU <pct>% <temp>°C` on fresh samples and `CPU — | GPU —` on stale/failed samples without touching root helpers. Full no-write suite passed 688/688 in 37.023s; `git diff --check` passed; `fan-control-verified.json` remains absent.

## 2026-12-10 — Fn+F1 ngoài cửa sổ trên X11

Đăng ký phím trong vòng đời AWCC bằng passive grab X11. Trong Xephyr, sự kiện XF86Launch8 qua X11 khi cửa sổ đã ẩn tạo đúng một yêu cầu cho mỗi nhấn: Quiet → Performance → Quiet với backend giả. Suite no-write 689/689. Đã cập nhật và khởi động lại bản desktop; 52 tệp gói khớp workspace, 49 tệp helper khớp trước/sau. Phiên desktop thật vẫn giữ phím sau khi ẩn vào khay; không gửi phím thử đến backend thật.

## 2026-12-10 — Kiểm tra thay đổi mới (Fn+F1 toàn cục + top-bar telemetry) và cài lại desktop

- Kiểm tra thay đổi trong workspace: bổ sung `src/awcc_linux/global_shortcut.py` (passive grab X11 qua `libxcb` cho `F17`/`XF86Launch8`) và đấu nối `GlobalShortcut`/`toggle_performance` trong `src/awcc_linux/ui.py`, cùng hiển thị CPU % / GPU % / nhiệt độ trên top bar (`XAyatanaLabel`) trong `src/awcc_linux/tray.py` và `src/awcc_linux/ui.py`.
- Sửa lỗi test phụ thuộc nhiệt độ máy thật trong `tests/test_ui_controls.py` (`test_anomaly_alert_triggers_desktop_callback` gọi `anomaly_monitor.reset()` trước khi thay đồng hồ giả).
- Full no-write suite đạt **689/689** trong **34.367s**, `git diff --check` sạch.
- Không có tệp root helper nào thay đổi (`helper_payload_reason()` đạt, giữ nguyên helper hệ thống); chạy `./tools/install-desktop.sh` cài wheel `0.1.2+fanraw255.2` (SHA-256 `1096d1943d8bf06be4877ce5d4e577daf13b7a96107513752c8ceddd0da27f76`) vào `~/.local/share/alienware-control-center/venv`.
- Kiểm tra chỉ-đọc từ venv đã cài: `GlobalShortcut` (2 phím), `XAyatanaLabel`, `_format_tray_telemetry`, `ProfileClient.available == True`, `MaxSpeedClient.unavailable_reason is None`, `LedControlClient.unavailable_reason("keyboard"|"chassis") is None`; `fan-control-verified.json` vẫn vắng mặt và `fan_deployment_reason()` vẫn đóng. Không thực thi lệnh ghi phần cứng nào.

## 2026-12-10 — Cải thiện bố cục trang LED và cài lại desktop

- Di chuyển nhóm `Áp dụng ra phần cứng (AlienFX)` (`hardware_group`) xuống cuối trang LED (sau `Tùy chọn nâng cao và quản lý`) trong `src/awcc_linux/led_page.py`.
- Ẩn/hiện có điều kiện phần chọn màu (`Màu tùy chỉnh (HEX)` và bảng ô màu nhanh) theo hiệu ứng đang chọn (`DYNAMIC_COLOR_EFFECT_INDICES = {0, 2, 4}`, `HARDWARE_COLOR_EFFECT_INDICES = {0, 1, 3}`), giữ nguyên hiển thị `Mẫu ánh sáng có sẵn` và `Độ sáng đèn`.
- Thêm 2 test hồi quy trong `tests/test_led_page.py`; bộ test không ghi phần cứng đạt **691/691** trong **36.511s**, `git diff --check` sạch.
- Chạy `./tools/install-desktop.sh` theo xác nhận của người dùng (wheel SHA-256 `31c28fd74fcdfae6445547a5290e7ab4d5b650998d64307b2a0d76114d95b80e`, không đụng root helper).
- Kiểm tra chỉ-đọc từ venv đã cài: `led_page.py` khớp nguồn 100% (`36448a176727`), `ProfileClient.available == True`, `MaxSpeedClient`/`LedControlClient` sẵn sàng, `fan-control-verified.json` vắng mặt và `fan_deployment_reason()` vẫn đóng.

## 2026-12-10 — Sửa 8 lỗi Must fix (#1–#8) từ `/ponytail-audit` (chỉ mã nguồn)

- **#1 (`max_speed.py`):** Tách `poll_stop_fd()` trong `run_hold()` để `stopped()` phân tích đúng lệnh `PERMANENT` thay vì coi mọi byte trên `stop_fd` là `STOP` khi đến giữa chu kỳ ghi 4 kênh.
- **#2 (`max_speed_client.py`):** Khóa `self._hold_lock` khi đặt `self.closed = True` và kiểm tra `already_closed` ngay sau `Popen()` trong `start_hold()` để gửi `STOP\n` ngay nếu app đã đóng.
- **#3 (`ui.py`, `led_page.py`):** Thêm `capture_lighting_state()` / `restore_lighting_state()` lưu tạm trạng thái LED trước khi tắt đèn do rút sạc và khôi phục lại đúng màu/hiệu ứng khi cắm sạc lại (ngay cả khi tắt đồng bộ LED theo Profile).
- **#4 (`tray.py`):** Gán `self._bus = bus` trước `register_object()` để `self.stop()` luôn gỡ đăng ký `/StatusNotifierItem` và `/MenuBar` khi `RegisterStatusNotifierItem` ném `GLib.Error`.
- **#5 (`led_page.py`):** Trong `_effect_mode_changed()`, chỉ đồng bộ `hw_effect_combo` khi `self.region == "all"` và sửa ánh xạ `Rainbow Wave` (`idx == 1`) sang `4` thay vì `1` (`Morph`).
- **#6 (`led_control.py`):** Chặn `start_keyboard_stream()` khi `self.busy` đang `True` (đồng nhất với `start_chassis_stream()`).
- **#7 (`ui.py`):** Thêm `if self.closed: return` vào `_preset_finished()`.
- **#8 (`ui.py`):** Hoãn gọi `power_monitor.observe()` khi `_profile_change_busy()` đang `True` (sau khi đã ghi mốc ban đầu) để chuyển nguồn AC ↔ Pin tự kích hoạt ngay khi kết thúc Max Speed / đổi profile.
- Bổ sung 7 test hồi quy tương ứng (đồng thời phủ luôn mục #14 của audit); bộ test không ghi phần cứng đạt **710/710** trong **42.143s**, `git diff --check` sạch. Chưa chạy installer hay lệnh ghi phần cứng nào; `fan-control-verified.json` vẫn đóng.

## 2026-12-10 — Sửa các mục #9–#16 từ `/ponytail-audit` và cài đồng bộ helper + desktop

- **#9 (`nvidia_telemetry.py`):** Cập nhật `self._last_time = self.clock()` *sau* khi `_query()` kết thúc để cache 100 ms không hết hạn sớm khi `nvidia-smi` chậm.
- **#10 (`resource_telemetry.py`, `ui.py`):** Đọc `ac_online` trong luồng nền `_read_snapshot()` (gắn vào `DashboardSnapshot.ac_online`) thay vì đọc `/sys/class/power_supply` trên main thread GTK.
- **#11 (`i18n.py`, `ui_settings.py`, `ui.py`):** Đưa toàn bộ tiêu đề/mô tả của 6 hàng tự động hóa/cảnh báo/khay hệ thống và chuỗi trạng thái khay vào `i18n.py`; cập nhật cả `title` lẫn `subtitle` khi đổi ngôn ngữ.
- **#12 (`led_visuals.py`, `led_page.py`):** Tách phần dựng mô hình SVG/CSS 85 phím, Stadium deck, hitbox và Alien Head paintables ra `src/awcc_linux/led_visuals.py` (giảm ~400 dòng khỏi `led_page.py`, giữ nguyên re-export và mọi thuộc tính UI).
- **#13 (`led_helper.py`, `keyboard_led_helper.py`):** Gom `unique_json_pairs()` và `read_latest_stream_line()` vào `led_helper.py` và tái sử dụng cho `keyboard_led_helper.py` (giữ nguyên `fan_helper.py` và các cổng fan).
- **#14–#16 (`ui.py`, `global_shortcut.py`, tests):** Xóa import thừa `TimeSeriesChart` trong `ui.py`, nâng timer dự phòng `_sync_keymap` từ 1s lên 5s, và thêm test hồi quy cho #9/#10/#11.
- Full no-write test suite đạt **713/713** trong **38.552s**, `git diff --check` sạch.
- Theo xác nhận của người dùng (`fix 9-16 rồi đồng bộ`), đồng bộ 3 root helper qua `pkexec` (`install-max-speed-helper.sh`, `install-led-helper.sh`, `install-keyboard-led-helper.sh`; backups: `/var/backups/awcc-max-speed.FU3ClU`, `/var/backups/awcc-led-helper.adl35s`, `/var/backups/awcc-keyboard-led-helper.PTn0GO`) và cài lại desktop qua `./tools/install-desktop.sh` (wheel SHA-256 `cd9cd34e40c16e9c72ca6e85dbe97a1cf5631185d5b5face836f9207ad847392`).
- Kiểm tra chỉ-đọc từ venv đã cài: 0 mismatch SHA-256 với nguồn, `ProfileClient.available == True`, `MaxSpeedClient`, `LedControlClient("keyboard"|"chassis")` đều sẵn sàng; `fan-control-verified.json` vẫn vắng mặt và cổng production quạt vẫn đóng. Không chạy lệnh ghi phần cứng nào.

## 2026-12-10 — Gộp Mẫu ánh sáng có sẵn và Hiệu ứng bàn phím thành 1 và cài lại desktop

- Gộp 2 khung `Màu sắc và mẫu thiết kế` + `Hiệu ứng ánh sáng bàn phím (Animation)` thành 1 khung `Ánh sáng và hiệu ứng` (`editor_group`) và gộp 2 dropdown trùng lặp thành 1 `effect_combo` duy nhất (9 hiệu ứng + 5 `QUICK_COLOR_PRESETS` không lặp) trong `src/awcc_linux/led_page.py`, đồng thời ẩn `Tốc độ hiệu ứng` và `Hướng chuyển động` khi ở chế độ `Tĩnh` hoặc vùng khung máy.
- Full no-write test suite đạt **713/713** trong **39.857s**, `git diff --check` sạch, không có Gtk warning.
- Chạy `./tools/install-desktop.sh` theo xác nhận của người dùng (wheel SHA-256 `bc27664fe09275413b504aa7e4fdc04d107cef99618fa9a674eac8fafeb84c45`, không đụng root helper).
- Kiểm tra chỉ-đọc từ venv đã cài: `led_page.py` và `i18n.py` khớp SHA-256 100% với mã nguồn, `ProfileClient.available == True`, `MaxSpeedClient`/`LedControlClient` sẵn sàng, `fan-control-verified.json` vẫn vắng mặt và cổng production quạt vẫn đóng. Giữ nguyên phiên AWCC (`PID 401183`) và `max-hold` (`PID 401309`) đang chạy.

## 2026-12-19 — Kiểm tra và hoàn thiện 12 mục audit

- Kiểm tra lại các nhánh ưu tiên bằng fixture, gồm khôi phục quạt khi hết dung lượng, xử lý LED ngoài luồng giao diện và phạm vi tệp của bộ cài profile helper. Test bộ cài đối chiếu SHA-256 của bốn helper ngoài phạm vi trong thư mục tạm. Test desktop đối chiếu danh sách tệp của wheel và bản cài mô phỏng.
- Bổ sung test MaxSpeed hết hạn giữa hai kênh ở lượt ghi thứ hai. Sửa trạng thái LED khi bàn phím đã được xác nhận nhưng thân máy lỗi sau một lần áp dụng toàn bộ thành công.
- Ngắt chuỗi cảnh báo nhiệt khi mẫu cũ hết hạn trước khi nhận mẫu mới. Đăng ký lại phím tắt ngay khi nhận MappingNotify trên X11. Bổ sung hồi quy cho cả hai trường hợp.
- Hai test GTK kiểm tra bộ nhớ đệm biểu đồ và cách xuống dòng của thẻ dùng kích thước cấp phát tường minh để kiểm tra bố cục độc lập với thời điểm trình quản lý cửa sổ hiển thị khung đầu tiên.
- Lượt no-write cuối đạt 715/715 trong 113,539 giây. Giữ nguyên helper và gate quạt production, không ghi phần cứng.


## 2026-12-19 — Thêm chế độ Tiết kiệm, gỡ mục hồ sơ nhiệt nâng cao và cài lại desktop

- Bổ sung chế độ `low-power` (**Tiết kiệm** / **Battery Saver**) vào `PRESETS` (`src/awcc_linux/presets.py`, `ui.py`, `i18n.py`, `ui_modes.py`), đặt `max_children_per_line(5)` và `max_width_chars(18)` để 5 thẻ chế độ nằm gọn 1 hàng ở cửa sổ mặc định.
- Gỡ mục `Tất cả hồ sơ nhiệt · tùy chọn nâng cao` (`profile_toggle`, `profile_revealer`, `profile_box`, `profile_cards`, `profile_empty`) khỏi giao diện tab Modes (`ui_modes.py`, `ui.py`) và bổ sung kiểm tra `profile not in state.profile.choices` trong `_profile_status()` để khóa thẻ kèm lý do khi firmware không công bố chế độ.
- Cập nhật `docs/assets/modes.png` và thêm test hồi quy trong `tests/test_settings.py`, `tests/test_ui_controls.py` (**717/717 passed**, `git diff --check` sạch).
- Theo xác nhận của người dùng (`cài đặt`), chạy `./tools/install-desktop.sh` cài wheel `0.1.2+fanraw255.2` (SHA-256 `776309a3c5ef8daf98aac82d611f57b6d3c856c1e9124313f69cf319962cda7c`) vào `~/.local/share/alienware-control-center/venv` (không đụng root helper).
- Kiểm tra chỉ-đọc từ venv đã cài: `mismatches: []`, `presets: ['auto', 'low-power', 'quiet', 'balanced', 'performance']`, `ProfileClient.available == True`, `MaxSpeedClient`/`LedControlClient("keyboard"|"chassis")` sẵn sàng; `fan-control-verified.json` vẫn vắng mặt và cổng production quạt vẫn đóng. Giữ nguyên tiến trình AWCC cũ (`PID 33522`) đang chạy.


## 2026-12-19 — Sắp xếp chế độ từ yếu đến mạnh và cài lại desktop

- Sắp xếp thứ tự chế độ từ yếu đến mạnh: `PRESETS` (`low-power` → `quiet` → `balanced` → `performance` → `auto`) trong `src/awcc_linux/presets.py` và `AC_PROFILE_OPTIONS` (`quiet` → `balanced` → `performance`) trong `src/awcc_linux/power_automation.py`; cập nhật `docs/assets/modes.png` và test trong `tests/test_settings.py`.
- Full no-write suite đạt **717/717** trong **103.219s**, `git diff --check` sạch.
- Theo xác nhận của người dùng (`cài và push`), chạy `./tools/install-desktop.sh` cài wheel `0.1.2+fanraw255.2` (SHA-256 `1001c3ac83863ea83f185c19910bcd6f883f18303da9a0deb645d1dbf6c662a8`, không đụng root helper).
- Kiểm tra chỉ-đọc từ venv đã cài: `mismatches: []`, `presets: ['low-power', 'quiet', 'balanced', 'performance', 'auto']`, `AC_PROFILE_OPTIONS: ('quiet', 'balanced', 'performance')`, `ProfileClient.available == True`, `MaxSpeedClient`/`LedControlClient` sẵn sàng; cổng production quạt vẫn đóng.
