# Enable31 EINVAL investigation — offline follow-up, 2026-10-28

Later separately approved hardware trial is now complete:WMI status0,
returned EAXffff,driverEINVAL;stock restored. See
SMM_ENABLE31_LOGGING_TRIAL_2026-10-28.md. Offline/pending wording below records
preparation before that trial. Harness subsequently pinned the new artifact.

## Verified findings

Prior hardware result remains unchanged:one31a3 enable attempt returnedEINVAL22,
stock restored. No successful global recovery or permission to send30a3 follows.
Previous evidence:SMM_GLOBAL_ENABLE31_2026-10-28.md.

Read-only follow-up found a new boot since that trial (previous boot started
08:31,current boot20:36,local time). Current machine is still x17 R1,
BIOS1.27.0/kernel7.0.0-38,stock SMM srcversion597467C636F648DDB75F4DC.
Its hwmon device is bound through WMI GUID
F1DDEE52-063C-4784-A11E-8A06684B9B01,not the legacy platform device.
At observation:AC1,Performance,CPU50/GPU45°C,all boosts0,all stock enables2,
AWCC RPM5000/5000/3000/3000. These are fresh readings,not assumed from history.
No hardware setter,module swap,reboot or installation this turn.

Reviewed retained Linux7.0 source:
`research/sources/upstream-v7.0/dell-smm-hwmon.c`.
WMI chain:`wmi_smm_call` → `wmi_parse_response` → `wmi_parse_register`.
Its explicit errors are EIO,ENODATA,ENOMSG,notEINVAL. After transport returns,
`dell_smm_call` maps unchanged EAX or low16 EAXffff toEINVAL. Legacy direct SMM
can also returnEINVAL when carry is set. Thus errno alone did not establish
the original register outcome or transport. Current WMI binding is not a
saved transport observation from the previous trial. Old boot journal around
the trial has only the enabling-support message,no register diagnostic.

## Prepared artifact — not loaded

Patch0003 adds one conditional pr_info after the existing call,only for input
EAX31a3. Logs transport,input/output EAX/EBX,backend status,unchanged/low16_ffff
flags,duration. No added call,modified request or bypass. Existing pr_debug
and return branches remain. No dynamic-debug/system configuration modified.

Build applies existing exact-DMI patch0002 and new0003,uses matching headers
and writes a separate workspace output:
`research/module-enable31-log/dell-smm-hwmon-x17r1-enable31-log.ko`.
Module:dell_smm_hwmon_x17r1_enable31_log;srcversion4C7B7DAA92160EA4B3AA887;
vermagic7.0.0-38-generic SMP preempt mod_unload modversions;unsigned.
SHA256:b167165e76d9b26b46d6f9c33926a3dade0960cbf381a91915d279359a3d88c0.
Old candidate SHA256 stillccfe196e0896af09ca247415bfe09a962312fc9749eb3131c35094707698616c.

Interpret future actual diagnostics in this order:

| Observed log | What it establishes |
| --- | --- |
| status<0 | Lower-layer failure;register flags may be invalid. Inspect transport/status first. |
| status=0,low16_ffff=1 | Wrapper maps returned failure sentinel toEINVAL;not firmware's exact reason. |
| status=0,unchanged=1 | Wrapper maps unchanged EAX toEINVAL;not a precise firmware mechanism. |
| status=0,both flags0 | Wrapper returns0;still not proof of auto-control state or recovery from disabled. |

## Verification

Three new offline tests:patch applies without fuzz;removing only the added
log leaves original source plus existing DMI change byte-identical;offline
builder has no load/system-install and does not replace the old artifact;
synthetic C harness compiles actual wrapper with fake operations and checks
nine status/register cases,WMI/legacy tags,exactly one backend call and no log
for other opcodes. Synthetic30a3 is only an integer passed to a userspace stub,
never a firmware operation.

Full suite:482 passed,0 failures/errors/skips,20.841s,G_DEBUG=fatal-criticals.
Logs:research/results/smm-enable31-logging-build-2026-10-28.log and
research/results/smm-enable31-logging-tests-2026-10-28.log. Build succeeded.
These verify software only,not firmware support.

## Next separately authorized phase

Review/adapt existing locked enable-only harness for the new exact module
name/hash/srcversion. It still pins the old candidate:do not run unchanged,
relax pins or add an arbitrary module-path option. After explicit approval:
fresh preflight,close ordinary desktop after checking no active helper,back
up stock,load logging candidate temporarily,issue31a3 enable ONCE,collect
diagnostic,restore stock and verify baseline. No30a3,PWM/profile setter,
production record or auto-retry. Stop on first error.

SMM/kernel stalls can defeat userspace recovery. Preserve recovery owner,
never kill a stuck module/privileged process. Logging adds no hardware call,
but loading an out-of-tree driver and repeating31a3 still carry risk and
require separate approval. Production stays closed.
