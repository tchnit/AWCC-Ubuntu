# Deployment and real-profile validation — 2026-10-26

## Follow-up deployment — 60-second profile command budget

User explicitly authorized installation and real hardware trials after the
source-only fix. This follow-up supersedes the installed digest below, not
the historical evidence or failures. Profile and desktop payloads now match
workspace source; root helper files were checked root-owned/mode 0644.

- Desktop backup:
  `/home/merlin/.local/share/awcc-desktop-backup.20261026-timeout.IX9dHw`
  (application and desktop entry).
- Root backup: `/var/backups/awcc-helper.zMgUg7` (library, launcher, action).
  Installer ran under the shared hardware lock after local PolicyKit auth.
- Wheel SHA256:
  `439d881fd99eb255bc71e77ec5320a49587b6c855274a26abe6e98886c9f5e70`.
- Installed candidate digest:
  `8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.
- Five-second installed GUI smoke exited 0. Post-install no-write suite:
  **321 tests, 0 failures/errors/skips**, exit 0, 7.886 seconds.

Real writes used installed `PowerProfilesClient`, not a direct sysfs writer.
The observer waited for the final helper ACK (not an interim busy timeout),
then independently read PPD and platform four times after each transition.

| Transition | Client completion time | Result |
| --- | --- | --- |
| Performance → Low Power | 3.443515 seconds | Pass, four stable low-power/power-saver pairs |
| Low Power → Performance | 3.419857 seconds | Pass, four stable performance/performance pairs |

Four extra final observations confirmed the original Performance baseline.
CPU 46–47 C, NVML GPU 42–44 C; AC stayed online, boost stayed 0 and SMM
BIOS-auto stayed 2/2/2/2. AWCC fan3 reported 0 RPM in Low Power and briefly
after returning to Performance, then recovered. No manual fan write occurred;
these readings do not resolve the earlier fan3 raw-0 guard failure. A later
read-only check found AWCC RPM 5000/5000/3000/3000 and Performance in both APIs.
Kernel-journal checks found no new soft/hard lockup, BUG, hung-task or blocked
task warning during the trial. This is not proof that the intermittent
kernel/firmware pause is fixed: the 28-second delay, real CLI timeout,
reconciliation and fault recovery were **not exercised**. Balanced+, Custom,
other profile routes and fan safety remain unvalidated on this new digest.

Local JSONL evidence (ignored by Git):
`research/results/hardware-slow-profile-2026-10-26-run1.jsonl` (trial exit 0).
Earlier failed transcripts are untouched. No driver, kernel, service, fan
policy or temperature guard was changed, no fan verification record created;
production fan control stays closed.

Recovery if the deployment must be reverted: first ensure no profile/fan
transaction is active, keep the shared lock around helper replacement, restore
the saved root library/launcher/action and paired desktop/entry from the
backups above, then repeat read-only integrity checks. Reverting files does
not set hardware state. No file rollback was needed in this trial.

## Earlier deployment — before slow-transition follow-up

User authorized installing this revision and testing real profiles. Desktop
and privileged helper are installed. Real Balanced, Quiet and Performance
transitions passed through the installed application clients. Fan production
control remains closed.

Completed:

- Full no-write suite: 315 tests, 0 failures/errors, 0 skipped, exit 0
  (9.696 seconds), including the optional local PolicyKit rule regression.
- Desktop backup:
  `/home/merlin/.local/share/awcc-desktop-backup.20261026.7gHQvJ`, containing
  `application/` and `desktop-entry`.
- `tools/install-desktop.sh` completed. Installed version:
  `0.1.2+fanraw255.2`. Wheel SHA256:
  `a4b2c65f737283f15da94691a29e208d9fe2f1ef51b6d71f1c5f346e7a7908d9`.
- Every installed `awcc_linux/*.py` matched the workspace source byte-for-byte.
  A five-second installed-application smoke run exited 0 without startup errors.
- Initial read-only baseline: x17 R1 / BIOS 1.27.0 / kernel 7.0.0-38-generic;
  PPD and platform Performance; AC online; CPU 51 C, NVIDIA GPU 43 C; four
  AWCC boosts 0, four SMM enable values 2; awccd/i8kmon inactive.

Initial authentication failure:

- The approved helper installation was wrapped in the existing root-owned
  shared lock. `pkexec` exited 126 before executing the installer. The journal
  reported that GNOME could not show its modal authentication dialog and
  dismissed the request. No system helper file changed in this attempt.
- Asked the operator to close menus/dialogs, release modifier keys, and report
  readiness for local authentication. No password is requested in chat.
- The profile-only passwordless rule does not authorize arbitrary root
  installation commands. No authorization scope was broadened to bypass this.

Completed after the operator confirmed readiness and authenticated locally:

- Ran `tools/install-helper.sh` under the root-owned shared fan/profile lock.
  Existing helper library, profile launcher and PolicyKit action were backed up
  at `/var/backups/awcc-helper.4s5Osp`. Installer and compatibility checker
  exited 0. No driver, service or kernel change was made.
- Core and fan module files match source, are root-owned and mode 0644.
  `fan_candidate_reason()` is `None`. Payload digest:
  `0cdfbea57690fe639920f85bd68dbd002d8628c876f81fc036e2a097fa76ab63`.
- Profile authorization was checked noninteractively before each request;
  every check exited 0. Actual writes used `PowerProfilesClient` for PPD
  profiles and `ProfileClient` for Quiet, imported from the installed desktop
  venv. These were not direct sysfs writes from the validation process.

| Transition | Independent evidence | Result |
| --- | --- | --- |
| Performance → Balanced | Four samples: platform and PPD Balanced, boosts 0, BIOS-auto 2/2/2/2 | Pass, run1 |
| Performance → Quiet | Four samples: platform Quiet, stable PPD power-saver, boosts 0, BIOS-auto | Pass, run2 |
| Quiet → Balanced | Four samples: platform and PPD Balanced, boosts 0, BIOS-auto | Pass, run2 |
| Balanced → Performance | Four samples: platform and PPD Performance, boosts 0, BIOS-auto | Pass, run2 |

Run1 is preserved as **failed**, exit 1: its observer incorrectly required PPD
Balanced while the thermal profile was Quiet. Quiet changed successfully but
PPD reported power-saver; baseline Performance was then restored and checked
four times. The historical app runner already accepts Quiet with Balanced or
power-saver (`research/app_profile_write_e2e_runner.py`). Before run2, the
observer was corrected to accept either mode while requiring all four samples
to stay in the same mode. Run2 passed, exit 0; no application or helper source
change was needed for this protocol correction.

Local evidence, excluded from Git:

- `research/results/hardware-profile-installed-2026-10-26-run1.jsonl`
- `research/results/hardware-profile-installed-2026-10-26-run2.jsonl`

CPU was 48–54 C and NVIDIA GPU 42–45 C in these samples. AWCC fan3 (and later
fan4) sometimes read 0 RPM under firmware-controlled Balanced/Quiet, and fan3
briefly read 0 during return to Performance. All boost values stayed 0 and
SMM stayed in BIOS auto. This does not prove physical fan stop or resolve the
separate manual raw-0 failure; its guards remain unchanged.

Final observations confirmed original Performance/PPD Performance and boost 0.
The post-helper installed GUI opened with both profile transports available;
the five-second smoke run exited 0 without startup errors. The fan record
is absent and the production gate rejects fan sessions. No fan validation
session or manual boost write was performed. Low Power, Balanced+ and Custom,
and real fault recovery/GUI-exit behavior, were not exercised on hardware here.
