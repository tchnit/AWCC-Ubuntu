# Global SMM candidate — enable-only trial rejected, stock restored

Follow-up28/10: separately approved temporary load completed. One31a3 ENABLE
write returnedEINVAL22; no30a3 disable or speed write. Candidate removed and
stock restored/verified. Do not load/retry without a new approved hypothesis.
See ../../docs/SMM_GLOBAL_ENABLE31_2026-10-28.md. Build-only description below
records preparation; it is not the latest hardware result.

Build only: `bash tools/build-experimental-30a3.sh` from the project root.
Uses the retained Linux7.0 source (SPDX/GPL-2.0,see ../../LICENSES/GPL-2.0.txt)
and adds one exact Alienware/x17 R1 DMI entry selecting30a3/31a3. Build output
stays here;no modules tree,driver load,service,sysfs or production-gate changes.

Evidence is only other Dell models using this pair. No verified x17 R1 recovery
command exists for it. Old34a3/35a3 remains rejected on BIOS1.27.0/kernel7.0.0-38.
See ../../docs/SMM_MANUAL_METHODS_2026-10-28.md for prerequisites and scope.
Building is NOT permission to load or proof of hardware support.
