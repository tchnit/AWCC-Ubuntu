# Enable31 diagnostic candidate — one trial completed, stock restored

Follow-up28/10:separately authorized temporary load/one31a3 enable completed.
WMI status0 returned EAXffff→EINVAL22. No30a3/PWM/profile write;stock restored.
Harness now pins this exact artifact,old confirmation rejected. No retry
without a new hypothesis/approval. Full result:
../../docs/SMM_ENABLE31_LOGGING_TRIAL_2026-10-28.md.
Preparation notes below describe the state before this approved trial.

Build: `bash tools/build-smm-enable31-logging.sh`. Uses retained Linux7.0
GPL-2.0 source plus exact x17 DMI patch0002 and logging-only patch0003.
No additional firmware call, modified request, return value or error bypass.
Original module-30a3 artifact and installed modules remain untouched.

Only an existing input EAX31a3 call emits `AWCC_ENABLE31_DIAG` with transport,
input/output EAX/EBX,status,unchanged/low16_ffff flags and call duration.
A synthetic C test compiles the actual wrapper with fake operations;this is
not hardware validation or proof of working recovery.

Built28/10/2026 for7.0.0-38-generic:

- Name:dell_smm_hwmon_x17r1_enable31_log
- Srcversion:4C7B7DAA92160EA4B3AA887
- SHA256:b167165e76d9b26b46d6f9c33926a3dade0960cbf381a91915d279359a3d88c0
- Build log:../results/smm-enable31-logging-build-2026-10-28.log

Do not use the old research harness unchanged:it pins the old name/hash/
srcversion and must reject this new artifact. Future separately approved
enable-only trial must first pin/review the new identity,back up current stock,
preserve lock/deadline/guardian checks and restore stock afterward. No30a3
disable or PWM/profile write. See
../../docs/SMM_ENABLE31_DIAGNOSTICS_2026-10-28.md.
