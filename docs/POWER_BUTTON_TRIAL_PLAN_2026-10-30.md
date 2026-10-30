# Power button LED candidate trial plan — 2026-10-30

## Objective

Investigate whether Zone ID `0` on the Alienware AW-ELC chassis controller (`187c:0550`) physically controls the illuminated Alien Head power button on the Alienware x17 R1.

## Background facts

- Upstream AlienFX-Tools mapping (`devices.csv#L364`) assigns:
  * Zone `0`: Power Button
  * Zone `1`: AlienHead (Lid Logo — visually verified on this machine)
  * Zones `10–19`: Stadium (Ring 1–10 — visually verified on this machine)
- On the tested machine, Logo (Zone 1) and Stadium (Zones 10–19) have been successfully controlled via API-v4 control sessions.
- Zone `0` has not yet been tested on hardware. The UI currently labels the power button as unverified and disables hardware apply.

## Device target

- Controller: `187c:0550` (Alienware AW-ELC)
- Node: dynamically discovered `/dev/hidraw*` (observed at `/dev/hidraw2`)
- Descriptor size: 25 bytes
- Descriptor SHA-256: `820072bd2329c68c6bb5c3c07272778a63fb8f0c999bcf4cb355e7167eb6c1b1`
- DMI / BIOS: `Alienware x17 R1` / `1.27.0` / kernel `7.0.0-38-generic`

## Exact command & payload sequence

Command: `test-api4-power-cyan-3s-violet-fallback`

Total output reports: exactly 8 reports across two volatile API-v4 sessions.

### Phase 1: Cyan candidate session (Zone 0)
1. `00 03 21 00 04 FF FF 00...` (Reset volatile slot 0xFFFF)
2. `00 03 21 00 01 FF FF 00...` (Open new volatile session)
3. `00 03 27 20 60 80 00 01 00 00...` (Set Zone 0 to Cyan: R=32, G=96, B=128)
4. `00 03 21 00 03 FF FF 00...` (Play / finish session)

### Phase 2: Hold & observation
- Sleep for 3.0 seconds (`sleep(3)`).
- Operator visually inspects the Alien Head power button LED on the upper honeycomb grille.

### Phase 3: Violet fallback restoration (Zone 0)
5. `00 03 21 00 04 FF FF 00...` (Reset volatile slot 0xFFFF)
6. `00 03 21 00 01 FF FF 00...` (Open new volatile session)
7. `00 03 27 60 40 80 00 01 00 00...` (Set Zone 0 to Violet: R=96, G=64, B=128)
8. `00 03 21 00 03 FF FF 00...` (Play / finish session)

## Safety & recovery guarantees

- **Exclusive lock**: Acquires non-blocking exclusive lock `/run/awcc-x17r1-led.lock`.
- **Identity & descriptor checks**: Aborts immediately if DMI, BIOS, kernel, USB VID/PID, or descriptor hash deviates.
- **Volatile only**: Uses volatile session slot `0xFFFF`. No EEPROM, flash, startup, or persistent firmware write.
- **Interrupt safety**: If SIGINT (Ctrl+C), SIGTERM, or SIGHUP arrives during the hold, the process catches the signal and immediately attempts the Phase 3 Violet fallback.
- **Production fan gate**: Strictly unaffected. `fan-control-verified.json` remains absent.

## Outcome & Visual Verification

- **Trial Execution**: Executed bounded trial `test-api4-power-cyan-3s-violet-fallback` once under root helper backup `/var/backups/awcc-led-helper.FXUiy6`.
- **Host Transport**: Initial status 0, 4 Cyan output reports returned 34-byte ACKs, held 3.0s, and 4 Violet fallback reports returned 34-byte ACKs; exit code 0, empty error, fallback sent. Dmesg confirmed zero kernel/USB/HID faults.
- **Visual Confirmation**: Operator visually confirmed: *"đã thấy đèn nguồn đổi màu"* (Alien Head power button physically turned Cyan for 3 seconds and restored to Violet).
- **Production Integration**: Zone 0 formally integrated as verified Power Button in `applied_packet()` (`src/awcc_linux/led_helper.py`), `led_control.py` (chassis ACK validation), and `src/awcc_linux/led_page.py` (1-frame hardware apply unlocked). All 603 regression tests passing.
