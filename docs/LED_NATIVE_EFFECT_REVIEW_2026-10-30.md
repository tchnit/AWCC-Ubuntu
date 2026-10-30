# Native AlienFX effect review — 2026-10-30

## Result

Static evidence is sufficient to prepare one fixed volatile API-v4 logo morph,
but no native effect report was sent. The exact x17 R1 LightFX emulator DLL and
the pinned AlienFX-Tools source agree on the API-v4 action record used here:

`type, phase length, mode opcode, 00, tempo, R, G, B`

For Morph this is type `02` and mode opcode `cf`. The DLL table at virtual
address `0x180027598` is `d0 dc cf dc 82 ac e8`;its builder at
`0x18000522d..0x180005271` emits the fields above. Pinned AlienFX-Tools commit
`8171ac38b97400fd433c09090638af6d87c6fdcb` independently documents the same
API-v4 field layout and opcode table.

OpenRGB commit `aac7e5511439e020ddae88e78bd400c71b8d4a9c` provides a second
API-v4 action encoder and confirms that Morph is action type `02`,zone
selection uses command `23`,action records use command `24`,and volatile
playback uses animation slot `ffff` with finish/play rather than the EEPROM
save slot `0061`. Its duration/tempo representation is not copied into this
trial because the exact local DLL follows the AlienFX-Tools byte layout.

## Fixed source candidate

`test-api4-logo-red-blue-morph-no-recovery` accepts no arguments. After the
existing machine/device/descriptor/lock/competing-handle/status checks,it has a
five-second write deadline and sends exactly five 34-byte API-v4 reports:

1. remove volatile slot `ffff`;
2. new volatile slot `ffff`;
3. select verified logo ID1 with loop flag1;
4. add two Morph actions,phase length7,tempo`64`:full red then full blue;
5. finish/play volatile slot `ffff`.

It has no retry,sleep,second session,recovery,arbitrary input,save (`02`),play
existing (`05`),default (`06`),startup (`07`),EEPROM slot`0061`,or erase-flash
command. Interruption stops the process without inventing a recovery write.
The effect is expected to keep running until a later lighting write or
controller reset,but that behavior and the meanings/speed of phase7/tempo64
remain hardware hypotheses until observed.

The control lifecycle can replace the currently active volatile lighting
program even though only logo ID1 is selected. A failure after some reports can
leave a partial session. The operator has said restoration is not important;
this does not turn host acknowledgements into proof of visible animation.

## Verification and authorization boundary

The offline encoder and helper candidate share exact golden bytes. Focused
packet/helper tests passed35/35;the required full no-write suite passed592/592
in48.356s. Agy was invoked for read-only review and exited0/status SUCCESS but
returned no usable response after its print timeout,so no Agy conclusion was
accepted. `git diff --check` is required before handoff.

Nothing in this review installs the changed helper,opens HID,or sends a report.
Installing the helper and issuing the exact five-report command require a
separate explicit approval after this scope is presented.

## Approved run

The operator explicitly approved the exact install and one-run scope. Passive
checks matched x17 R1,BIOS1.27.0,kernel7.0.0-38,internal controller3-4:1.0,and
the pinned descriptor. Installation backup:`/var/backups/awcc-led-helper.ZHhlQ3`.
The installed module hash matched source at
`80f83615c9a04b0a24b8404dfadb0a5b792b41b5cc5d8ab521a3a96fc15a0a4b`;
root ownership and0644/0755 modes matched the installer contract.

The exact command ran once and exited0 with five host acknowledgements,empty
error,`effect_verified=false`,`recovery_requested=false`,and
`persistence_requested=false`. No second report or recovery was sent. Passive
post-check found no matching recent kernel warning and unchanged controller
identity/descriptor. These are transport results only;the operator's visual
observation is required to establish whether logo ID1 actually morphs red to
blue and how phase7/tempo64 behave.

The operator subsequently confirmed that the logo **is changing color**. This
visually verifies volatile API-v4 Morph playback on logo ID1 with the tested
two-action phase7/tempo64 program. It does not establish persistence,other
effect opcodes,other zones,or an exact wall-clock cycle period.
