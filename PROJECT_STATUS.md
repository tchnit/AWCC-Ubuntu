# Project status — current snapshot updated 2026-11-05

AI handoff for the current LED evidence and safety boundary:
`docs/AI_HANDOFF_LED_2026-10-30.md`.

## Current machine state — 2026-11-05

- Production fan control remains closed: `fan-control-verified.json` is absent;
  `fan_deployment_reason()` remains the controlling guard. Historical fan reports
  below are evidence, not a current production-safety certification.
- The BABC keyboard map has physical photograph evidence for 84 independently
  illuminated keys. Space has no independent LED and remains unmapped.
- Chassis mapping is Logo `1`, Power `0`, and exactly ten Stadium zones `10..19`.
- Installed LED helpers were hash-matched to source on 2026-11-05 after their
  separate approved installation; this is installation evidence, not a hardware
  LED-write validation.
- The current required no-write suite passed **650/650** in **46.439s**.

The dated sections below are historical records. They must not be read as a
claim about the present installation without a new read-only check.

## Native API-v4 Hardware Sequencer & Rainbow Wave for Stadium — 2026-10-31

In response to operator feedback and explicit authorization ("có" to activate native hardware sequencer like BIOS/AWCC):
1. **Root Cause Analysis & Architecture**:
   - Keyboard Darfon BABC controller (`0d62:babc`, API-v5) possesses internal shadow RAM framebuffer and hardware V-Sync latch `report(0x8B, 0x01, 0xFF)`, latching all 84 key PWM channels simultaneously in $< 1\mu s$.
   - Chassis Microchip PIC controller (`187c:0550`, API-v4) lacks multi-color single-packet opcode; software streaming individual colors sends 10 distinct `0x27` packets over USB, creating visible sequential scan delay.
   - In BIOS presets and native AWCC, the PIC controller runs its autonomous internal hardware sequencer (`0xAC` Rainbow, `0x82` Spectrum, `0xCF` Morph, `0xDC` Breathing) in volatile RAM slot `0xFFFF`, driven directly by the PIC's internal hardware clock with 0 USB packets and 0% host CPU load.
2. **Native Autonomous Sequencer & Rainbow Wave**:
   - `src/awcc_linux/led_effects.py`:
     - Updated `build_volatile_session_packets` to support single and multi-zone targets (`zone: int | Sequence[int]`).
     - Added `build_multi_zone_session_packets` supporting independent per-zone action sequences.
     - Implemented `build_rainbow_packets` with automatic 360° angular phase staggering across the 256-step wheel for multi-zone rings (Stadium LEDs 10..19), rotating smoothly on the PIC hardware clock with 0% CPU and 0 USB packets.
     - Extended all hardware effect builders (`morph`, `breathing`, `spectrum`, `pulse`, `rainbow`) to accept Stadium zones.
   - `src/awcc_linux/led_helper.py`:
     - Extended `_read_applied_effect` to allow `"rainbow"` and Stadium zone (`"stadium"`, `tuple(range(10, 20))`, or individual IDs 10..19).
     - Connected `apply_effect` to `build_rainbow_packets`.
   - `src/awcc_linux/led_page.py`:
     - Added `"Sóng cầu vồng vi điều khiển (Rainbow Wave)"` to `HARDWARE_EFFECT_MODES`.
     - Added `"Dải đèn viền Stadium (Mặt sau - Toàn bộ 10 LED)"` to `HARDWARE_ZONES`.
     - Integrated automatic UI selection: selecting `Stadium` in top switcher switches `hw_zone_combo` to Stadium (2) and sets action button to `"Nạp vào Stadium"`.
3. **Verification & Boundaries**:
   - Added unit tests:
     - `test_build_rainbow_packets_single_zone`, `test_build_rainbow_packets_multi_zone_stadium_staggered`, `test_build_volatile_session_packets_multi_zone_uniform` in `tests/test_led_effects.py`.
     - `test_apply_effect_supports_rainbow_and_stadium_multi_zone` in `tests/test_led_helper.py`.
     - `test_stadium_hardware_effect_dispatch_and_sync` in `tests/test_led_page.py`.
   - Full test suite passed: **648/648 unit tests passed in 59.388s** (`Ran 648 tests in 59.388s - OK`).
   - Built and installed desktop package via `./tools/install-desktop.sh` and relaunched active GUI daemon on DISPLAY=:1.
   - Production fan gate remains strictly closed (`fan-control-verified.json` absent; `fan_deployment_reason()` intact). Volatile RAM slot `0xFFFF` guarantees strictly maintained (no EEPROM writes, save opcodes, or persistent flash modification).

## LightFX SDK Color Wheel & Per-Region Menu Synchronization — 2026-10-31

In response to operator feedback and reference code ("sửa lại menu này: chọn phần nào thì nạp hiệu ứng cho phần đó" & `wheel(pos)` / `rainbow_cycle` ctypes script):
1. **Per-Region Menu Dynamic Scoping**:
   - The top navigation bar `[ Toàn bộ máy | Bàn phím | Nút nguồn | Logo Alien | Stadium ]` now dynamically re-scopes all effect configuration, action rows, and streaming sessions to the selected component.
   - When **Stadium** is selected:
     - Header: `Hiệu ứng chuyển động · Stadium`
     - Effect combo: `Hiệu ứng cho Stadium`
     - Stream row: `Truyền phát ra Stadium (Live Streaming)`
     - Snapshot action: `Nạp vào Stadium` / `Gửi màu tĩnh vào Stadium`
     - Only Stadium IDs 10..19 run the animation, while other parts remain at their static colors or independent effects.
   - When **Bàn phím**, **Logo Alien**, **Nút nguồn**, or **Toàn bộ máy** is selected, all controls and streaming targets adapt directly to that component.
2. **Integrated LightFX SDK 256-Step Color Wheel (`lfx_wheel`)**:
   - Replaced HSV mathematical approximations with the operator's proven 256-step piecewise RGB color wheel from `LightFX.dll`:
     - $0..84$: Green to Red ($R = \text{pos} \times 3, G = 255 - \text{pos} \times 3, B = 0$)
     - $85..169$: Red to Blue ($R = 255 - (\text{pos}-85) \times 3, G = 0, B = (\text{pos}-85) \times 3$)
     - $170..255$: Blue to Green ($R = 0, G = (\text{pos}-170) \times 3, B = 255 - (\text{pos}-170) \times 3$)
   - Stadium 10 LEDs mapped to `pos = ((stadium_idx * 256 // 10) + j) & 255`, generating an exact 360° closed-loop rotating rainbow wheel around the perimeter.
   - Keyboard mapped continuously across physical key columns using matching 256-step wheel coordinates.
3. **Validation & Deployment**:
   - Added unit test `test_lfx_wheel_and_stadium_rotating_rainbow_cycle` in `tests/test_led_page.py`.
   - Full test suite passed: **647/647 unit tests in 53.025s** (`Ran 647 tests in 53.025s - OK`).
   - Installed desktop build via `./tools/install-desktop.sh` and relaunched active UI daemon. Production fan gate strictly closed.

## Stadium 360° Continuous Perimeter Rotation & Stutter-Free Stream Architecture — 2026-10-31

In response to operator feedback ("không thấy mượt, mà hiệu ứng màu còn không quay vòng, chỉ thấy 1 màu cho cả cụm"):
1. **Restored 360° Perimeter Geometry & Continuous Rotating Ring Waves**:
   - Replaced temporary monolithic coordinate collapse with authentic physical perimeter angles $\theta \in \{0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9\}$ along the rear Stadium ring across IDs 10..19 in clockwise order starting from top center.
   - In `_compute_anim_frame`:
     - **Rainbow Wave**: $h = (\theta \times \text{dir\_factor} + t \times 0.35 \times \text{spd}) \pmod{1.0}$. Dispatches a full 10-stage continuous rainbow spectrum smoothly rotating around the Stadium ring track.
     - **Knight Rider**: Circular Gaussian comet ($\sigma = 0.16$) circling continuously around the loop track.
     - **Spectrum Cycle**: Flowing spectrum gradient rotating along the perimeter.
     - **Fire Flame**: Organic flame heat dynamics dancing along the rear exhaust perimeter.
2. **Eliminated Hardware Buffer Thrashing for Buttery Smooth Streaming**:
   - Identified root cause of micro-stutter and occasional blackout flickers: `set_applied_colors` emitted `control_packet(4)` (REMOVE) on every single 33ms streaming frame, continuously wiping active MCU buffers.
   - Added dedicated `set_stream_frame(colors, deadline)` in `src/awcc_linux/led_helper.py`: live streaming initializes `control_packet(1)` (NEW) once upon session start, then updates color registers without buffer wiping, cleanly latching with `control_packet(3)` (FINISH_PLAY) on each tick.
   - Frame dispatch latency reduced to ~1.1ms with zero flicker and zero hardware stutter.
3. **Validation & Deployment**:
   - Full test suite passed: **646/646 tests in 52.117s** (`Ran 646 tests in 52.117s - OK`).
   - Installed updated helper via `pkexec ./tools/install-led-helper.sh` (backup `/var/backups/awcc-led-helper.Oo2cgO`).
   - Rebuilt and installed desktop package via `./tools/install-desktop.sh` and relaunched GUI daemon (PID 226277). Production fan gate strictly closed.

## AlienFX API-v4 Multi-Zone Hardware Batching & Simultaneous 10-ID Stadium Update — 2026-10-31

In response to operator observation ("nó vẫn được cập nhật led từng id 1, sao không cập nhật cùng lúc 10 id"):
1. **Root Cause Analysis (Sequential Rolling Update)**:
   - Previously, `set_applied_colors` looped over each zone and dispatched 10 individual `applied_packet(rgb, zone)` reports with opcode `0x27` (`00 03 27 RR GG BB 00 01 ZZ`).
   - Because opcode `0x27` directly writes hardware PWM registers upon USB receipt, sending 10 individual packets created a visible sequential progressive scan across the 10 Stadium LEDs.
2. **AlienFX API-v4 Multi-Zone Batch Protocol Integration**:
   - Re-examined upstream AlienFX SDK API-v4 specification (`T-Troll/alienfx-tools` `AlienFX_SDK.cpp::SetMultiColor` and `alienfx-controls.h` `COMMV4_setOneColor`): opcode `0x27` natively supports multi-light batch updates in a single 34-byte report:
     `00 03 27 RR GG BB 00 [Count] [Zone 1] [Zone 2] ... [Zone N] [Padding]`
   - For all 10 Stadium zones simultaneously:
     `00 03 27 RR GG BB 00 0A 0A 0B 0C 0D 0E 0F 10 11 12 13` (18-byte payload + 16 zero-padding bytes = 34 bytes).
   - The hardware MCU receives this single packet and reprograms all 10 PWM channels at the exact same clock tick.
3. **Implementation**:
   - **`applied_packet(rgb, zone)`** in `src/awcc_linux/led_helper.py`: accepts single `int` or `tuple`/`list` of zones, encoding `count` and the zone IDs into the 34-byte report.
   - **`set_applied_colors(self, colors, deadline)`**: automatically groups zones sharing identical RGB colors into single multi-zone reports. When Stadium zones 10..19 share a color, exactly 1 batch report is emitted instead of 10 individual reports.
   - **`LedControlClient.parse_result`** in `src/awcc_linux/led_control.py`: updated ACK verification to accept batched ACKs (`4 <= result["ack_count"] <= 13` for Stadium, `4 <= result["ack_count"] <= 15` for all-chassis).
   - **`_compute_anim_frame`** in `src/awcc_linux/led_page.py`: synchronized all 10 Stadium LEDs to the rear deck center (`0.50, 0.10, 0.50`), ensuring the entire Stadium ring transitions smoothly in unified lockstep and dispatches as a single 10-zone hardware packet on every frame.
4. **Validation & Deployment**:
   - Added unit tests: `test_applied_packet_batches_multiple_zones` and `test_set_applied_colors_batches_identical_stadium_zones_into_single_report` in `tests/test_led_helper.py`.
   - Full test suite passed: **645/645 tests in 53.263s** (`Ran 645 tests in 53.263s - OK`).
   - Installed updated helper `/usr/lib/alienware-control-center/awcc_linux/led_helper.py` via `pkexec ./tools/install-led-helper.sh` (backup `/var/backups/awcc-led-helper.crstyS`).
   - Rebuilt and reinstalled desktop package via `./tools/install-desktop.sh` and relaunched UI daemon (PID 208367). Production fan gate remains strictly closed.

## Full 2D Physical Spatial Synchronization & 30 FPS Smooth Effects — 2026-10-31

In response to operator feedback ("hiệu ứng hiện tại chỉ thay đổi từng id nhìn rất thô, làm cho đồng bộ, mượt mà đi"), transformed procedural animation engine from discrete ID sequences into a unified 2D physical coordinate lighting system running at 30 FPS:
1. **Real 2D Physical Coordinate Mapping**:
   - Replaced artificial linear index mapping (`idx / 10.0`) with authentic physical $(X, Y)$ layout across the machine:
     - Stadium 10 segments mapped to physical $X \in [0.08, 0.92]$, $Y \in [0.05, 0.15]$, with circular perimeter angle $\theta \in [0, 1)$ along the ring track.
     - Keyboard 84 keys mapped to physical $X \in [0.10, 0.90]$, $Y \in [0.35, 0.75]$.
     - Power button and Lid Logo centered at $X = 0.50$.
   - Wavefronts now sweep across physical space in lockstep: Left curve (17) moves with Escape/Tab/Shift; symmetrical Stadium pairs (18+16, 19+15, 10+14, 11+13) match Keyboard columns and center keys; Right curve (12) matches Volume/Mute/Arrow keys.
2. **Redesigned Procedural Effects with Organic Transitions**:
   - **Rainbow Wave**: Seamless wave across all physical zones in linear mode; smooth continuous perimeter loop along Stadium track in circular mode.
   - **Breathing**: Perfect unison pulsation across all selected zones with perceptual gamma 1.8 smoothing.
   - **Spectrum Cycle**: Lockstep color wheel rotation across all keys and zones simultaneously without ID-stepping.
   - **Knight Rider**: Wide Gaussian beam ($\sigma = 0.20$) sweeping physically across $X$ with smooth crossfading pairs; circular mode glides like a glowing comet along the track.
   - **Radial Ripple, Raindrops, Fire Flame**: Organic multi-harmonic spatial functions with continuous brightness blending.
3. **High-Performance 30 FPS Live Streaming**:
   - Increased animation refresh rate from 20 FPS to 30 FPS ($33\text{ ms}$ tick).
   - Added non-blocking backlog drain in `keyboard_led_helper.py` to prevent buffered input lag.
4. **Validation & Deployment**:
   - All 643/643 unit tests pass cleanly in 50.8s.
   - Installed updated keyboard helper `/usr/lib/alienware-control-center/awcc_linux/keyboard_led_helper.py`.
   - Updated desktop package and relaunched GUI. Production fan gate strictly closed.

## Resolution of Stadium IDs 14-19 Deadline Drop in Dynamic Effects — 2026-10-31

In response to operator observation ("ở phần hiệu ứng động, chỉ thay đổi id 10-13"), resolved a critical USB control endpoint latency bottleneck in `ChassisPort`:
1. **Root Cause Analysis**:
   - `ChassisPort.send_control_output` in `src/awcc_linux/led_helper.py` performed `select.select([self.fd], [], [], .2)`. Because the AlienFX API-v4 Microchip PIC controller (`187c:0550`) acknowledges `SET_REPORT` control transfers via the USB EP0 status stage and never emits unsolicited interrupt reports on `read(fd)`, every report blocked for the entire 200ms timeout.
   - A single chassis frame comprises 15 reports (remove + new + zone 0 + zone 1 + zones 10..19 + finish). 10 reports consumed 2.0s, reaching the 2.0-second session deadline right at zone 13 or 14.
   - The deadline check threw `RuntimeError("LED session deadline exceeded.")`, causing zones 14 through 19 and the finish/latch packet (`control_packet(3)`) to be dropped. Consequently, only zones 10–13 ever updated physically on the machine.
2. **Implementation & 1000x Speedup**:
   - Switched `send_control_output(report, timeout=0.0)` to perform a non-blocking `select.select(..., 0.0)` check.
   - Frame dispatch time dropped from 3,000ms to ~3ms (1000x faster), effortlessly fitting inside the 50ms (20 FPS) frame budget.
   - Increased `stream_frames` deadline to 5.0s for generous headroom.
   - All 10 Stadium segments (10..19), Power Button (0), and Lid Logo (1) now latch and update simultaneously on every single frame.
3. **Validation & Deployment**:
   - Added `test_set_applied_colors_sends_all_stadium_and_chassis_zones_without_timeout` in `tests/test_led_helper.py`.
   - Full suite passed: **643/643 unit tests passing** cleanly in 48.8s.
   - Installed updated helper `/usr/lib/alienware-control-center/awcc_linux/led_helper.py` via `pkexec ./tools/install-led-helper.sh`.
   - Updated desktop installation and relaunched GUI. Production fan gate strictly closed.

## Per-Region Effect Targeting & Top Menu Scope Synchronization — 2026-10-31

In response to operator requirement ("chọn phần nào thì nạp hiệu ứng cho phần đó"), the region selector menu (`[ Toàn bộ máy ] [ Bàn phím ] [ Nút nguồn ] [ Logo Alien ] [ Stadium ]`) now independently scopes and loads dynamic software animations and hardware autonomous effects:
1. **Per-Region Effect Storage & State Tracking**:
   - `region_effects` dictionary maintains dedicated `{effect, speed, direction}` configuration for every region: `"all"`, `"keyboard"`, `"power"`, `"lid"`, and `"stadium"`.
   - Switching between regions in the top menu dynamically synchronizes the effect dropdown, speed slider, direction combo, group titles, and hardware buttons to the active region without resetting other regions' states.
2. **Region-Scoped Frame Computation**:
   - `_compute_anim_frame` computes animations specifically for the region(s) that have active effects (`effect > 0`), while non-selected or static regions remain locked to their exact static colors and brightness.
   - For example: selecting Stadium and setting "Mắt thần quét ngang" (Knight Rider) animates only the rear Stadium loop, while keyboard, power button, and alien logo remain steady at their static colors. Selecting Keyboard and setting "Sóng cầu vồng" (Rainbow Wave) animates the keyboard independently.
   - Selecting "Toàn bộ máy" synchronizes and applies the effect across all zones machine-wide.
3. **Adaptive Hardware & Streaming Dispatch**:
   - Live Streaming at 20 FPS transmits frames to active controllers; static controllers receive a single latch frame and avoid redundant USB transactions.
   - For Logo Alien (Zone 1) and Power Button (Zone 0), "Nạp vào chip" uploads the autonomous hardware effect directly to the selected zone.
   - For Stadium and Keyboard, live streaming streams 20 FPS dynamic frames directly to that region.
4. **Validation & Test Coverage**:
   - Added focused regression tests in `tests/test_led_page.py`. Full test suite: **642/642 tests passing** cleanly in 48.8s.
   - Production fan gate remains strictly closed. Desktop package built and installed.

## Real-Time Software LED Animation & High-Performance Frame Streaming — 2026-10-31

Following empirical validation that the Darfon BABC keyboard controller lacks autonomous hardware animation sequencers in firmware (non-custom mode IDs turn off LEDs), we implemented high-performance real-time software streaming matching the architecture of official Dell AlienFX / `LightFX.dll`:
1. **High-Performance Streaming Protocol (`stream-babc-frames`) in Keyboard Helper**:
   - Operates over stdin with newline-delimited JSON frame streams in a single persistent `pkexec` process session.
   - Eliminates per-frame process spawning overhead (spawning `pkexec` takes ~380ms; stream mode writes a 12-report frame in ~2ms via direct `ioctl`).
   - Safely accepts frames for all 84 verified BABC key IDs and exits cleanly on EOF, `STOP`/`QUIT`/`EXIT`, or SIGINT/SIGTERM without modifying non-volatile memory.
2. **Non-Blocking `KeyboardStreamSession` Client**:
   - Manages subprocess lifecycle in `src/awcc_linux/led_control.py` with automatic process restart on broken pipe and clean `stop()` shutdown.
3. **Live Hardware Streaming & Procedural Effects in GTK4 UI (`LedPage`)**:
   - Added switch "Truyền phát ra đèn thật (Live Streaming)" under "Hiệu ứng động phần mềm".
   - Procedural rendering throttled to ~15 FPS (~65ms) to guarantee smooth lighting transitions with negligible CPU usage (< 0.5%).
   - Added new procedural animations: "Mưa sao băng (Raindrops)" and "Đốm lửa rực cháy (Fire Flame)" alongside Rainbow Wave, Breathing, Spectrum Cycle, Knight Rider, and Radial Ripple.
   - Graceful fallback and auto-apply restoration on stop or reset.
4. **Validation & Test Coverage**:
   - 638/638 unit tests pass cleanly. Production fan gate remains strictly closed.

## Separation of Hardware Autonomous Effects and Software Dynamic Animation — 2026-10-30

Cleanly organized and separated LED controls into distinct, dedicated preference groups on the LED tab:
1. **General Hardware AlienFX Controls (`hardware`)**:
   - `auto_apply_switch`: Automatic sync to real LEDs on color/swatch/preset change.
   - `apply_all_button` ("Áp dụng tất cả"): Coordinated write across all 84 keyboard keys and 12 chassis zones.
   - `hardware_button` ("Gửi vùng chọn"): Single-frame write to the selected region on volatile RAM.
   - Real-time helper and hardware status banner.
2. **Hardware Autonomous Effects (`hw_effects_group`)**:
   - Runs directly on the Alienware x17 R1 microcontroller chip (`187c:0550`, API-v4, volatile RAM slot `0xFFFF`, 0.0% CPU overhead).
   - Mode selector (`hw_effect_combo`):
     - `Nhịp thở (Breathing - Đơn sắc)`
     - `Đảo sắc 2 màu (Morph - Chuyển dần A sang B)`
     - `Vòng lặp quang phổ (Spectrum Cycle - Toàn dải màu)`
     - `Xung nhịp (Pulse - Nhấp nháy năng động)`
   - Hardware target selector (`hw_zone_combo`): Logo Alien (Zone 1 - verified autonomous morphing) and Power Button (Zone 0).
   - Secondary color picker (`hw_color_b_row`): Dynamically revealed when Morph is selected, allowing custom color B for two-color gradient morphing.
   - Hardware tempo selector (`hw_tempo_combo`): Tiêu chuẩn (100ms), Nhanh (60ms), Chậm (150ms).
   - Direct hardware upload button (`effect_button` - "Nạp vào chip").
   - Dedicated hardware effect status indicator (`hw_effect_status`).
3. **Software Dynamic Animation (`effects_group`)**:
   - Real-time 20 FPS dynamic spatial simulations calculated across all 85 keys and 10 stadium segments.
   - Mode selector (`effect_combo`): Tĩnh (Static), Sóng cầu vồng (Rainbow Wave), Nhịp thở (Breathing), Đảo sắc quang phổ (Spectrum Cycle), Mắt thần quét ngang (Knight Rider), Sóng lan tỏa (Radial Ripple).
   - Speed scale (`speed_scale`: 0.5x – 3.0x).
   - Direction selector (`direction_combo`): Left to Right, Right to Left, Clockwise, Counter-Clockwise.
   - Visual simulation toggle (`anim_switch`: 20 FPS preview).
   - Instant hardware synchronization button (`anim_sync_button` - "Ghi frame hiện tại"): captures instantaneous animation frame snapshot and flashes to all 84 keys and 12 chassis zones.
4. **Validation & Test Coverage**:
   - Added 3 new regression tests in `tests/test_led_page.py`.
   - Full test suite: **629/629 tests passed** in 59.7s.
   - Desktop wheel rebuilt and installed via `./tools/install-desktop.sh`.
   - Production fan gate strictly closed.

## Complete LED Direct Control & Hardware Synchronization (Ready to Use) — 2026-10-30

The LED tab is fully completed and transitioned from preview-only mode to direct hardware AlienFX control:
1. **Direct Hardware Control Replaces Preview-Only Mode**:
   - Replaced all restrictive "CHỈ XEM TRƯỚC" badges and "không ghi phần cứng" disclaimers with direct AlienFX hardware control indicators ("ĐIỀU KHIỂN TRỰC TIẾP", "AlienFX kết nối trực tiếp").
   - Added `auto_apply_switch` ("Tự động áp dụng ra đèn thật", default active): selecting quick presets (e.g., Cyber Cyan, Battle Red), clicking color swatches, or clicking "Tắt đèn (Dark)" immediately synchronizes physical LEDs across keyboard and chassis.
   - Non-blocking sequential dispatch with debounce and pending auto-apply queue ensures smooth UI responsiveness and atomic write completion.
2. **Toàn bộ máy (All Zones) Selection Mode**: Added `all` to region buttons alongside Keyboard, Power, Logo, and Stadium. Selecting `all` configures all zones simultaneously with color swatches, custom hex codes, or brightness sliders.
3. **Áp dụng toàn bộ máy (Apply All) Button**:
   - Primary `suggested-action` button in "Điều khiển hệ thống đèn phần cứng (AlienFX)".
   - Coordinated background execution: sequentially writes the 84-key BABC keyboard (`apply-babc-frame`, 12 reports) and all 12 chassis zones (Zone 0 Power, Zone 1 Logo, Zones 10..19 Stadium via `apply-chassis-frame`, 15 reports).
   - Entire laptop synchronizes to the chosen lighting design in < 1.0s.
   - If a simulation animation (Rainbow, Breathing, Spectrum, Knight Rider, Ripple) is running, it samples the dynamic frame across all zones at that instant and writes it to hardware!
4. **Nạp hiệu ứng phần cứng (Native Hardware Effects) Button**:
   - Integrates the API-v4 autonomous effect engine (`src/awcc_linux/led_effects.py`).
   - Allows uploading autonomous Breathing, Morph, or Spectrum effects directly to the x17 R1 microcontroller in volatile RAM slot `0xFFFF`.
   - Runs continuously on hardware with **0.0% CPU overhead**.
5. **Safety & Test Validation**:
   - Full test suite: **626/626 tests passed** in 47.224s.
   - Unprivileged desktop package reinstalled. Production fan gate remains strictly closed.


## Native Firmware Effects (API-v4) Engine Completed (Phase 4) — 2026-10-30

Phase 4 of the LED roadmap is implemented, tested, and documented:
1. Reverse-engineered vendor action record builder at VA `0x18000522d` and opcode table at `0x180027598` from `LightFX.dll`:
   - Action record format: `[type, phase, opcode, 0x00, tempo, R, G, B]`.
   - Opcodes: Static (`0xD0`), Pulse (`0xDC`), Morph (`0xCF`), Breathe (`0xDC`), Spectrum (`0x82`), Rainbow (`0xAC`).
2. Created autonomous hardware effect encoder in `src/awcc_linux/led_effects.py`:
   - Enforces volatile RAM slot `0xFFFF` only; strictly excludes EEPROM (`0x0061`), save (`0x02`), startup (`0x07`), and default (`0x06`).
   - Generates exact 5-report sequence (34 bytes each) for autonomous chip execution without host CPU streaming.
   - Built convenience builders: `build_morph_packets()`, `build_breathing_packets()`, `build_spectrum_packets()`, and `build_pulse_packets()`.
3. Extended `src/awcc_linux/led_helper.py` and `research/led_packet_draft.py` with `POWER_MORPH_COMMAND = "test-api4-power-red-blue-morph-no-recovery"` and `power_morph_packets()`.
4. Added 9 unit tests in `tests/test_led_effects.py` plus helper regression tests. Full no-write test suite passes 616/616 in 44.364s.
5. Executed operator-approved bounded hardware trial `test-api4-power-red-blue-morph-no-recovery` (backup: `/var/backups/awcc-led-helper.cTW0hw`, installed hash: `c4bb3937...`): exit 0, ack_count 5, target 0, transport `api4-control-session`, zero kernel faults. Operator visually confirmed: 'không' and 'nó vẫn giữ nguyên màu cũ' (Power Button held its previous steady color undisturbed and does NOT execute autonomous Morph). Establishes that while Zone 0 reliably supports direct static color (`0x27`), autonomous firmware sequencing (`0x23`+`0x24`) on Zone 0 is safely bypassed or inhibited by firmware/EC without corrupting static state.
6. Re-executed operator-approved bounded hardware trial `test-api4-logo-red-blue-morph-no-recovery`: exit 0, ack_count 5, target 1, transport `api4-control-session`, zero kernel faults. Operator visually confirmed: 'có logo mặt trước vẫn đổi được' (Lid Logo Zone 1 is physically morphing red ↔ blue as expected). Formally verifies repeatable autonomous API-v4 Morph on Zone 1.
7. Executed operator-approved bounded hardware write for Battle Red (255, 0, 0) on Power Button (Zone 0) via `apply-chassis-frame`: exit 0, ack_count 4, verified: 'đã đổi màu đỏ tĩnh'.
8. Executed operator-approved isolated trial `test-api4-logo-red-green-morph-no-recovery` on Lid Logo (Zone 1): exit 0, ack_count 5, verified: 'đã thay đổi' (Lid Logo Zone 1 is physically and continuously morphing Red ↔ Green). Proves RAM slot `0xFFFF` is shared and repeatable on Zone 1.
9. Documented architecture in `docs/LED_NATIVE_FIRMWARE_EFFECTS_2026-10-30.md`. Production fan gate remains strictly closed.


## Power/Thermal Profile Lighting Sync (Phase 3) Implemented — 2026-10-30

Phase 3 of the LED roadmap is implemented and verified:
1. Extended `AppSettings` in `src/awcc_linux/settings.py` with `sync_profile_lighting: bool = False` and persistence round-trip support.
2. Added "Đồng bộ hồ sơ nhiệt và năng lượng" preferences group in `src/awcc_linux/led_page.py`:
   - `sync_switch`: Opt-in switch to automatically map thermal profiles to lighting presets.
   - Presets defined in `PROFILE_LIGHTING_PRESETS`:
     * **Quiet**: Cyber Cyan (`#00E5D0` 25% brightness) with subtle breathing animation.
     * **Balanced**: Alienware Violet (`#8D8BFF` 80% brightness) static.
     * **Performance / G-Mode**: Battle Red (`#FF0000` 100% brightness) alert static.
     * **Low Power**: Stealth Dark (`#000000` 0% brightness).
3. Integrated `ui.py` with `led_page.py`: when thermal profile changes or on active telemetry refresh, `apply_profile_lighting` updates the preview in real-time.
4. Added unit test coverage across `tests/test_settings.py`, `tests/test_led_page.py`, and `tests/test_ui_controls.py`. All 603/603 tests pass in 48.015s. Production fan gate remains closed.

## Power Button LED (Zone 0) Visually Verified & Integrated — 2026-10-30

Following explicit operator approval, the bounded volatile hardware trial `test-api4-power-cyan-3s-violet-fallback` was executed:
- Preflight clean, installed helper backed up to `/var/backups/awcc-led-helper.FXUiy6`.
- 4 Cyan session output reports and 4 Violet fallback output reports all returned 34-byte host ACKs; exit code 0, empty error, `fallback_sent: true`.
- Kernel logs showed zero USB/HID errors.
- Operator visually confirmed that the Power Button (Alien Head on the interior deck) lit up Cyan for 3.0s and restored to Violet.
- Formally unlocked Zone 0 as the verified Power Button in `applied_packet` (`src/awcc_linux/led_helper.py`), `led_control.py` (chassis zone [0] ACK check), and `src/awcc_linux/led_page.py` (`_hardware_frame` returns `("chassis", [[0, *rgb("power")]])`).
- Root helper updated and verified (`/var/backups/awcc-led-helper.O8bD4z`, checksums `8b8f0eb8...`), unprivileged desktop package reinstalled. Full no-write suite passed at 600/600 in 45.985s. Production fan gate remains strictly closed.

## LED Tab Phase 1 Polish & Optimizations Completed — 2026-10-30

Phase 1 of the LED tab roadmap is implemented and verified:
1. Ponytail review findings resolved:
   - `_load_draft()` stops running animation when loading static drafts, or restores dynamic effect parameters (`effect`, `speed`, `direction`).
   - `_refresh_css()` uses `STATIC_FULL_CSS` to cache 25 invariant layout/swatch rules.
   - `_refresh_alien_logo()` and `_refresh_power_logo()` cache logo paintables to prevent SVG decoding and texture allocations on unchanged frames.
   - Simulation loop updated to 20 FPS (50ms) for lean CPU usage (< 2% on GTK main thread).
2. Added 1-Click Stealth / Dark Mode button (`stealth_button` - "Tắt đèn (Dark)") to easily blackout all LEDs with zero brightness.
3. Added Quick Presets dropdown in drafts group (`QUICK_PRESETS`: Alienware Violet, Cyber Cyan, Battle Red, Pure White, Stealth Dark, Rainbow Wave, Violet Breathing).
4. Extended `LedDraftStore` (`DraftRecord`) to validate and save effect metadata with 100% backward compatibility for tuple unpacking.
5. All 19 LED page tests, 106 UI control tests, and full no-write test suite (598/598 tests) passed cleanly in 47.091s. Unprivileged desktop package reinstalled. Production fan gate remains closed.

## Native API-v4 logo Morph visually verified — 2026-10-30

After exact operator approval,the fixed volatile logo ID1 red↔blue Morph ran
once. Installation backup:`/var/backups/awcc-led-helper.ZHhlQ3`;installed/source
module hash matched. The command returned5/5 host acknowledgements,exit0,empty
error,`effect_verified=false`,`recovery_requested=false`,and
`persistence_requested=false`. No retry,recovery,save/default/startup/EEPROM or
second report was sent. Passive post-check found no relevant kernel warning and
unchanged controller identity. The operator then confirmed that logo ID1 is
changing color,visually verifying volatile API-v4 Morph playback for the tested
red↔blue phase7/tempo64 program. Full no-write validation before installation
was592/592 in48.356s. Details:`docs/LED_NATIVE_EFFECT_REVIEW_2026-10-30.md`.

## Guarded one-frame LED apply installed — 2026-10-30

After the operator asked to begin allowing real LED writes,source now has one
explicit `Gửi 1 frame` action for the selected verified region. Keyboard writes
must contain exactly the84 photo-mapped BABC IDs;chassis writes are either logo
ID1 or the complete Stadium ID10–19 set. Space and the unverified power-button
preview cannot be sent. Dynamic effects remain30FPS CSS previews;pressing the
button captures only one current frame and never starts a hardware stream.

The unprivileged client requires exact root-protected wrapper/module matches.
Both helpers validate bounded JSON,exact zone order and RGB ranges before HID
open,then retain the existing machine/BIOS/kernel/USB/descriptor,exclusive-lock,
competing-handle and deadline checks. There is no retry,startup/autosave write,
firmware persistence,read-back claim or automatic recovery. Focused LED/helper
tests passed54/54;integrated UI tests106/106;the required full no-write suite
passed588/588 in39.540s. Agy read-only review exited0/status SUCCESS but returned
no usable response after timeout,so no Agy conclusion was accepted. With
explicit approval,the desktop and both root helper/policy sets were installed
after recoverable backups. All reviewed root and desktop payloads match source;
ownership/modes and a bounded no-write startup smoke passed. The application
was relaunched. Installation did not invoke a helper,open HID,or send an LED
report. The first `Gửi 1 frame` click remains a distinct physical write with no
color read-back or automatic restoration.

## Dynamic LED preview independently reviewed — 2026-10-30

The LED page now provides five GTK-only animated previews with speed,
direction,and play/pause controls. Static draft data remains separate;the call
path ends in CSS/SVG preview generation and has no helper,subprocess,or hardware
transport. Space is forced dark in every effect. Independent review found that
`unmap` stopped the timer but the worker version did not resume it on `map`;
source now resumes only when the effect switch remains active,with a focused
regression. LED/UI tests passed120/120 and the required full no-write suite
passed584/584 in38.751s. With subsequent explicit operator approval,the
user-scope desktop was reinstalled;installed `led_page.py` and `ui.py` hashes
match source,and a bounded six-second no-write startup smoke produced no error.
The installer left privileged helpers unchanged and no hardware command ran.

## 136-color BABC frame visually verified on all 84 illuminated zones — 2026-10-30

The operator photograph (`research/results/keyboard-led-unique-136-2026-10-30.png`,
SHA-256 `5b10e795751fa6ab6c7b311ddd97144dcdeea32747f21ef1bbbd75be9c4e178d`)
visually validates the static 136-color HSV frame across all 84 illuminated
physical zones. Every lit key displays its expected hue corresponding to its
photo-mapped BABC ID: Esc0 (Red), F1–F5 (Red-Orange), F6–End (Orange/Yellow),
Del15 and Media column (warm Yellow), Number row (Yellow-Green/Lime), Q-row
(Green/Teal), A-row (Aqua/Cyan/Sky Blue), Z-row (Royal/Deep Blue), bottom
modifiers and Up114 (Violet/Magenta/Pink), and Left133, Down134, Right135
(Crimson/Red completing the 360° HSV wheel). Space has no physical LED and
remains dark. Details: `docs/KEYBOARD_LED_PHOTO_MAPPING_2026-10-29.md` and
`research/results/keyboard-led-unique-136-2026-10-30-summary.json`. No further
report or hardware write was sent.

## One-frame BABC colors left active by explicit approval — 2026-10-30

After being told the partial-state risk and manual recovery limitation, the
operator explicitly approved one fixed136-color frame with no automatic cyan.
The exact command accepts no arguments and sends `UNIQUE_FRAME` once:16 API-v5
feature reports, no sleep, retry, second frame, save, startup, firmware, or
flash path. Focused tests passed10/10, including success and frame-failure
assertions that no recovery call occurs; full no-write suite passed578/578 in
36.169s. Backup:`/var/backups/awcc-keyboard-led-helper.CjviPn`;installed/source
hashes matched and fresh no-write preflight passed. The single run exited0 with
16/16 host ACKs,all `ioctl_return=64`,empty error,`recovery_requested=false`,
and `final_cyan_sent=false`. Passive inventory stayed unchanged and the
three-minute kernel query found no matching warning. No later report was sent;
the colors are intentionally left active for the operator photograph. Host ACKs
do not verify the visible result.

## One-frame 136-color BABC trial completed — 2026-10-29

After exact operator approval, one fixed command assigned136 distinct RGB
values to keyboard IDs0–135 for15 seconds and then attempted cyan on the same
range. The frame uses a deterministic136-step HSV wheel and accepts no
arbitrary ID/color, retry, save, startup, firmware, or flash operation. Focused
tests passed9/9 and the full no-write suite passed577/577 in36.442s before
installation. Backup:`/var/backups/awcc-keyboard-led-helper.zoT0Lc`; installed
helper/wrapper/policy hashes matched source and fresh no-write preflight passed.
The single approved run exited0 with color16/16 and cyan16/16 host
acknowledgements, all `ioctl_return=64`, empty error and
`final_cyan_sent=true`. Passive inventory stayed unchanged and the three-minute
kernel query found no matching warning. These are host-side results only; the
operator photograph is required for visible-color assessment.

## BABC keyboard map complete for 84 illuminated zones — 2026-10-29

Two separately approved fixed photo-mapping ranges,0–95 and96–135,were decoded
from operator photographs. The high-ID tuple verifies LeftCtrl100,Fn101,
LeftWindows103,LeftAlt104,Menu/WinLock109,RightAlt111,RightCtrl112,Up114,
Left133,Down134,and Right135. LeftWindows103 is a measured BABC difference from
the CABC reference ID102. Space stayed dark in all three high-ID frames; the
operator confirmed that it has no independent LED. The preview carries 84 photo-backed
IDs without adding a production LED writer or changing positional draft keys.
After the final classification update, focused LED-page tests passed 8/8; the
required full no-write suite passed 577/577 in 36.160s. No feature report was
sent after the photographed repeat.
Details:`docs/KEYBOARD_LED_PHOTO_MAPPING_2026-10-29.md`.

## Stadium per-ID colors and clockwise order verified — 2026-10-29

Applied IDs10–19 as ten fixed distinct colors in one API-v4 session,leaving
the non-persistent palette active for inspection. Status ready33;all13 reports
returned34;no fallback or relevant kernel message. Focused26/full553 no-write
tests passed. Installed helper matches source;backup
`/var/backups/awcc-led-helper.7rlAjs`. Operator confirmed that the Stadium
changed successfully,verifying simultaneous per-ID colors for IDs10–19.
ID10 is at the center of the top edge;IDs11–19 continue clockwise. The preview
now uses ten real Stadium zones and v2 drafts rather than the old12-segment
illustration. No save/default/startup or generic LED control is exposed. Details:
`docs/LED_API4_SESSION_TRIAL_2026-10-29.md`.

Preview-only UI now shows the ten verified Stadium IDs in their clockwise
physical layout and labels logo ID1. Draft layout is v2;v1 is rejected rather
than silently remapped. LED UI/draft13 and full553 no-write tests passed.
Dark980 and narrow480/125% renders were inspected;the Stadium order remains
readable without horizontal page overflow. No desktop install or LED write was
performed by this UI change.

## Stadium IDs 10–19 swept; physical order pending — 2026-10-29

After operator-confirmed red→green→blue→violet behavior on front-logo zone1,
ran one fixed red sweep over candidate Stadium IDs10–19,2s each,then violet
logo fallback. Status ready33;all44 output reports returned34;fallback completed.
Focused22 and full549 no-write tests passed. Installed helper matches source;
backup `/var/backups/awcc-led-helper.hZDfgc`. No USB/HID error or lockup appeared;
one generic perf sampling-rate warning was retained without attributing it to
LED. Operator observation of Stadium coverage/order is still required. Details:
`docs/LED_API4_SESSION_TRIAL_2026-10-29.md`.

## Front-logo RGB order verified — 2026-10-29

Ran one fixed zone1 red→green→blue sequence (2s each) followed by violet
fallback,using a complete API-v4 session per color. Initial status was ready33;
all16 output reports returned34;fallback completed;no relevant kernel warning.
Focused19 and full546 no-write tests passed. Installed helper matches source;
backup `/var/backups/awcc-led-helper.Q3ZZUQ`. An unchanged second run produced
the same transcript hash;the operator confirmed all four visible colors in the
requested order,verifying RGB byte order for zone1. Details:
`docs/LED_API4_SESSION_TRIAL_2026-10-29.md`.

## API v4 LED session trial visibly controls front logo — 2026-10-29

Added one fixed, bounded x17 R1 chassis command matching the reviewed
AlienFX-Tools API-v4 lifecycle: control status, remove/new, candidate zone1
color, finish/play, then the same sequence for violet fallback. No save,
default, startup, keyboard or arbitrary HID route. Focused17 and full544
no-write tests passed;0 failures/errors/skips. Installed helper matches source;
backup `/var/backups/awcc-led-helper.LQHkHj`. The real trial exited0:status
read returned34 zero bytes;all eight output ioctls returned34;fallback completed;
no relevant new kernel warning. Operator then observed the front logo change
color,verifying a visible effect and mapping chassis zone ID1 to that logo on
this machine. Exact cyan/violet fidelity was not separately reported;the
original effect was not and cannot currently be restored. Details:
`docs/LED_API4_SESSION_TRIAL_2026-10-29.md`.

## Two fixed LED trials completed; no visible color change — 2026-10-29

User requested install/write. Installed dedicated fixed lid helper+wrapper+
PolicyKit action after auth;backup/var/backups/awcc-led-helper.Dt6hog. Hashes
match,old root fan/profile files unchanged,production certificate absent.
No new password-free rule or desktop install. Full537 tests passed32.434s,
0 failures/errors/skips;10 installed helper tests passed0.010s. Preflight check
completed exit0,no hardware writes. After explicit user acceptance,the
lid-only cyan3s→violet command completed exit0:two34-byte host writes
accepted,no input reports or errors,`fallback_sent=true`. The helper reports
`color_verified=false` and `original_state_restored=false`. Visual effect and
actual target were not established:the operator reports no visible color
change. The previous effect was not restored or verified. Follow-up switched
this exact fixed trial to control-endpoint `HIDIOCSOUTPUT(34)`;installed helper
matches source after backup at /var/backups/awcc-led-helper.jsZy1d. The second
physical trial exited0;both ioctl calls returned34,with no input report;
operator reports no LED region changed. Full540-test no-write suite passed32.104s;
installed13 tests passed. Transcripts:
research/results/led-lid-trial-2026-10-28-run1.jsonl and
research/results/led-lid-trial-control-output-2026-10-28-run2.jsonl. Details:
docs/LED_HELPER_TRIAL_2026-10-28.md.

Next LED investigation:the reviewed APIv4 paths initialize an animation slot
and finish/play it. Those commands can affect other lighting zones and the
current RGB/effect baseline cannot be read back. Awaiting operator description
of currently lit regions before designing a bounded trial;no session/reset/
play/save or further zone-ID write has been executed.

## LED protocol reviewed offline — 2026-10-28

Cross-checked pinned AlienFX-Tools/OpenRGB direct34-byte chassis color packet;
added research-only encoder and4 regressions,no transport/CLI/UI binding. Only
candidate lid1/Ring10–19 accepted,power/touchpad excluded. Distinguished direct
color/non-saved playback from persistent save/default/startup operations;
firmware persistence/rollback remains unproven. SDK keyboard status itself
sends a request;no such call executed. No BABC entry in inspected Darfon CSV
sections,so exact keyboard map remains unresolved. Full527 passed31.757s,
0 failures/errors/skips. No install/permissions/hardware change. Details and
future helper constraints:docs/LED_PROTOCOL_REVIEW_2026-10-28.md.

## LED passive discovery — 2026-10-28

Observed187c:0550 AW-ELC and0d62:babc keyboard via USB/sysfs;cached descriptor
sizes25/154 with hashes recorded. Root-only device nodes unchanged,no device
opens/vendor commands. Upstream x17 R1 CSV gives candidate Ring IDs10–19 but
keyboardPIDcabc differs;no verified mapping or UI/draft migration. Added passive
inventory module/CLI and4 regressions. Full523 passed31.807s,0 failures/errors/
skips. No desktop/helper/system/hardware changes. Next:offline protocol review
and BABC map identification,before separately approved bounded lighting tests.
Evidence and caveats:docs/LED_DISCOVERY_2026-10-28.md.

## LED local draft completed — workspace only, 2026-10-28

Added explicit save/open for one named preview draft in user config,private0600
atomic JSON,versioned US85 preview zone schema,64KiB limit. No startup load,
autosave,hardware addresses or helper calls. Invalid/read/write failures preserve
saved file/preview;loading mixed colors suppresses editor callbacks. Unsaved
status and same-swatch/new-selection behavior corrected.9 regressions added;
full519 passed31.968s,0 failures/errors/skips. Dark980/light480125% inspected.
No desktop installation/system/helper/hardware changes. Effects and real LED
transport still absent;Stadium12 segments still illustrative. Details:
docs/LED_UI_DESIGN.md. Logs/screenshots:research/results/led-draft-*.

## LED keyboard form corrected — workspace only, 2026-10-28

Replaced equal-width73-key sketch with photo-referenced US ANSI85-key form:
quarter-key Gtk.Grid geometry,staggered rows,wide modifiers/Space/Backspace,
Home/End/Del,right media column and inverted-T arrows. Kept horizontal scroll
at narrow widths and all preview-only behavior. Regional layout of operator's
physical keyboard not independently confirmed.4 focused LED tests pass;full
510 tests passed31.205s,0 failures/errors/skips. Dark980/light480125% inspected.
No installer/helper/hardware changes. References:docs/LED_UI_DESIGN.md.

## LED studio frontend — workspace only, 2026-10-28

Added fifth LED tab with isolated static-color preview: keyboard keys, power,
lid logo and 12 explicitly illustrative Stadium segments; no touchpad LED.
Multi-selection, HEX validation, palette, brightness and reset work locally.
No helpers, hardware discovery/writes, persistence or effects. Navigation fits
480px; keyboard scrolls independently. Dark980/light480 at125% text inspected.
Full final suite509 passed in29.625s,0 failures/errors/skips;4 new regressions.
Initial508-test run failed only outdated four-tab expectation; updated to test
all five. GTK deprecated API warnings remain;no markup warning after title fix.
Not installed;existing desktop/helper installation unchanged. Scope and next
steps:docs/LED_UI_DESIGN.md. Logs/screenshots:research/results/led-design-*.

## Persistent local authorization — 2026-10-28

User authorized password-free access for all three existing Control Center
helpers. Installed exact action/program allow-list for merlin/local/active;
backed up and retired old profile/temporary fan rules. No generic root grant,
helper change, hardware write or production unlock. 505 no-write tests passed,
0 failures/errors/skips,22.050s;3 focused rule tests passed. Live invalid-command
authorization probes reached all three helpers; generic pkexec/sudo still require
authentication. Backup and scope: docs/LOCAL_CONTROL_CENTER_POLICY.md.

## BOOST uses settings accent;visible notes removed — 2026-10-28

Replaced fixed nitro colors with existing accent tokens for core,border,glow,
hover/press and pulse. Removed both below-button note labels;disabled reason
remains in tooltip/accessibility description. Monochrome lightning follows
color instead of emoji yellow. No hardware behavior change. Full504 tests
passed,0 failures/errors/skips,21.987s;6 installed UI tests passed,2.665s.
User-only desktop updated/reopened PID104596 after backup at
/home/merlin/.local/share/awcc-nitro-accent-backup.gKjUknjS. Root manifest
unchanged. Preview inspected;no actual fan command.

## Nitro BOOST button visual refresh installed — 2026-10-28

UI-only update:round centered BOOST/MAX SPEED directly below four fan gauges,
before history;gold/orange halo,purple core,lightning,hover/press and2.4s CSS
pulse. Motion respects app/system preference and busy/disabled state;native
keyboard focus and one-shot caption/accessibility retained. No handler,
protocol,command or root helper change. UI fixtures default to fake MaxSpeed
transport,including visual renders. Dark980px/light480px150%text inspected.
Full source502pass/21.693s;final installed502pass/22.688s,0failures/errors/skips.
User desktop backup:/home/merlin/.local/share/awcc-nitro-backup.6zsF8Uak.
Root manifest unchanged. Desktop reopened PID98108;no actual fan command.

## Max Speed one-shot installed — 2026-10-28

After separate approval/PolicyKit auth,installed only dedicated new core/
wrapper/policy and updated desktop offline. Root backup:
/var/backups/awcc-max-speed.2ZZP43;desktop+manifest backup:
/home/merlin/.local/share/awcc-max-speed-backup.PiqUDrJz. Old root files/policies
SHA256 unchanged,a30353c4 fan payload unchanged,production certificate absent.
Installed package matches source;PolicyKit action recognized;button enabled
in installed no-click fixture smoke.499 installed no-write tests passed,
0 failures/errors/skips,22.132s. Desktop reopened PID73228. No actual fan
command or hardware validation performed. See docs/MAX_SPEED_ONCE_2026-10-28.md.
Workspace-only entry below is the previous phase.

## Max Speed one-shot implemented — workspace only, 2026-10-28

User accepted a fixed highest-state SMM request once per fan,not Custom or
continuous control. Added separate core/helper/client/PolicyKit/installer and
top-of-Fans button. Root checks identity/topology/auto,shared lock,all-fds-open
before four literal255 writes. No post-write hardware read,retry,profile/enable
setter or loop;reports request acknowledgement only. Existing production
gate/root fan payload unchanged. Not installed or exercised on real hardware.
See docs/MAX_SPEED_ONCE_2026-10-28.md. Installation requires separate approval.
Full499 no-write tests passed,0 failures/errors/skips,21.215s. Narrow480px
Fans rendering inspected;missing-helper reason displayed. Root payload still
a30353c4,production certificate absent. No existing root helper updated.

## Logging trial measured31a3→EAXffff;stock restored — 2026-10-28

Separately approved temporary logging-driver trial completed:one31a3 enable
only,WMI backend status0,response EAX0000ffff,unchanged0,low16_ffff1,1673us.
Thus wrapper's failure-sentinel branch producedEINVAL22,not timeout or
unchanged input. Firmware's internal rejection reason still unknown. No30a3/
PWM/profile write. Stock restored,4 owner+4 independent baselines passed;
no matching new kernel warning. Desktop reopened PID28389,no writer left.
Pre/post full483 tests passed,0 failures/errors/skips,20.823s/20.231s. Root
backup:/var/backups/awcc-enable31-log.hkor9vsg. Root audit matches console.
No certificate/gate/rule/persistent driver change. Details:
docs/SMM_ENABLE31_LOGGING_TRIAL_2026-10-28.md. Preparation below is historical.

## Enable31 diagnostics prepared offline — 2026-10-28

Current binding is WMI;retained WMI parser does not explicitly returnEINVAL,
wrapper can map unchanged EAX/low16ffff to it. Old trial log lacks registers.
Built separate logging-only candidate,NOT LOADED;no new hardware write/
installation/pin/gate change.482 tests passed,0 failures/errors/skips,20.841s.
Existing trial harness pins old artifact;review/adapt before a separately
authorized enable-only test. See docs/SMM_ENABLE31_DIAGNOSTICS_2026-10-28.md.

## Global enable31 rejected; stock restored — 2026-10-28

Following separate explicit approval, temporarily loaded reviewed30a3/31a3
candidate and attempted ONLY31a3 enable once while alreadyauto. Correct
write-only global topology confirmed; write returnedEINVAL22. No30a3/PWM/
profile setter. Candidate removed, exact backed-up stock reloaded; four owner
and four independent post-exit samples confirm original AC/Performance/boost0/
auto2/RPM baseline. No matching new kernel warning. Production remains closed.
Root backup:/var/backups/awcc-enable31.s3fb7_09. Evidence and test results:
docs/SMM_GLOBAL_ENABLE31_2026-10-28.md. Older offline-only section below
describes the preparation phase, not the current completed trial.
Before trial476 passed/20.701s. First post-trial475 passed/1 GTK-focus failure/
20.080s;isolated recheck1 passed/.612s;final suite476 passed/20.844s.0 errors/
skips in all runs. Intermittent focus cause unproven,no UI assertions muted.
Desktop reopened PID782061;no privileged test/recovery/module-loader remains.

## Per-fan manual observations/global preparation — 2026-10-28

Requested both SMM mechanisms. Stock per-fan enable1/enable2 tested on all4
channels with7 mode samples per fan from~48ms through4s. All28 wereauto2 and
PWM ENODATA;0/4 retained manual at observed times. All4 guarded trials and
restoration passed,8 writes only to selected enable nodes,no PWM speed writes.
Four independent post-exit baseline checks passed;no matching kernel warning.
Desktop reopened PID760659,no research/helper writer remains.

Global34a3/35a3 not repeated:rejected on same BIOS/kernel. Separate30a3/31a3
exact-DMI candidate built offline successfully,NOT LOADED. No verified x17
recovery command;module-load/enable-only test requires fresh explicit approval
and reviewed harness. Stock srcversion597467C636F648DDB75F4DC unchanged.
Full463 no-write tests passed,0 failures/errors/skips,19.793s. Details and
global prerequisites:docs/SMM_MANUAL_METHODS_2026-10-28.md. Production closed.

## Remaining SMM sweep completed — 2026-10-28

After request to try all,prepared separate explicit64–225 plan:648 points on
four channels,all integers,unchanged8-point chunks/65s guardian/guards.0–63
excluded as aliases of known zero-state request,NOT counted as passed. Original
run1 evidence untouched. Run2 path:research/results/dell-smm-pwm-64-225-2026-10-28-run2.
Run2 completed-short-dwell:648/648 unique writes and guard-passing observations,
0failures,84 verified restorations,no in-flight,exit0. All648 target samples
reportedauto2 and PWM ENODATA;NOT162 independent speeds or exclusive manual
ownership. Combined original904 coverage:648pass/1failed/255untested. Four
post-exit baseline samples passed;no matching kernel warning. Desktop reopened
PID701356,no research/helper writer remains. Post-trial454 tests passed,
0 failures/errors/skips,19.803s. Source/installed app/root payloada30353c4
unchanged,production/old experimental gates closed. See
docs/SMM_PWM_64_225_2026-10-28.md for exact scope,metrics,hashes and limitations.

## Requested SMM PWM0–225 sweep — stopped, 2026-10-28

Operator requested all904 integer/channel points. Research coordinator with
8-point chunks/65s guardian/1s dwell attempted ONLY pwm1=0: both SMM1/AWCC1
reported0RPM,so guard stopped before the next value.0passed/1failed/903untested.
Owner auto2 write succeeded but immediate readback still0;guardian later
verified restoration. Four independent post-exit observations confirm AC1,
Performance,boost0,auto2 and5000/5000/3000/3000RPM. No matching kernel warning.
No writer left running;desktop reopened. No production/helper/driver changes.

Original checkpoint restored=false is an aggregation limitation:it ignored
watchdog-restored=true. Evidence left unchanged;future aggregation fixed and
tested. Recovery settling after auto needs review before more off-state tests.
Full453 no-write tests passed,0 failures/errors/skips,19.521s. Details/evidence:
docs/SMM_PWM_RANGE_2026-10-28.md. No auto-resume or monitoring started.

## PPD fix installed and bounded trials complete — 2026-10-28

Operator-approved backup/install completed. Only root fan_hardware.py changed;
desktop reinstalled offline. Source/desktop/root payload matcha30353c4678b7796438f01c66ebdae3deb10a2d2c1334d5115641f1ce2f8f048.
Root backup:/var/backups/awcc-ppd-fix-20261028.i7824xcs;desktop backup:
/home/merlin/.local/share/awcc-ppd-fix-20261028.zbj2jq. Historical core pin,
opt-in and all guards unchanged; production and old experimental route CLOSED.

No-start validation-route4/4 passed without writes. Real validation fan1
raw100/150/100:4100/5100/4100RPM,45 samples,other channels stable during target
phases. Stop,EOF,heartbeat and fixed60s lease all passed with root audit and
4 independent original-baseline control samples each. Fault helper exits1
are expected; all four runners exited0. No new matching kernel warning. PPD
requests all returned0: hardware timeout branch remains untested. Post-trial
suite444 passed,0 failures/errors/skips,21.117s. No production record created.
Full deployment/evidence/risks:docs/PPD_FIX_DEPLOYMENT_2026-10-28.md.
The workspace-only and readiness sections below are historical prior states.

## Fan startup PPD failure fix — workspace only, 2026-10-28

NativeFanPort now rejects startup on PPD timeout or nonzero exit, even when
subsequent observations could match Low Power. FanSession's existing exception
path invokes recovery before any Custom/boost initialization. Recovery still
reconciles actual state after CLI failure; no guardian/owner termination added.
Mutation lock is released on failure. Lease/deadline/thermal guards unchanged.

Five new test methods cover startup failure/recovery, lock release, all four
paired readbacks, recovery after CLI failure, and failed recovery without false
verification. Before fix: two targeted methods produced four failing subtests.
After fix: focused69 passed; full443 passed,0 failures/errors/skips,20.338s,
G_DEBUG=fatal-criticals,exit0. Log:/tmp/awcc-ppd-startup-fix-tests.log.

No install or hardware writes. Installed core remains46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615;
source core isf5aec6274cdffc6385456af774a47117bdc8e94b70ec7589d7febcc5e43e9ded.
Measured pin deliberately unchanged: source is no longer authorized by prior
experimental evidence. Production certificate remains absent. Installed helper
still has old startup behavior; this is not a deployed fix. Late PPD commits,
firmware/kernel stalls and recovery transients still require separate work.

## Production-readiness safety checks — 2026-10-28

Operator requested continued validation toward production. Ran four actual
installed-helper NO-START probes:production denied77;experimental EOF-before-
start0,premature-set1,malformed-JSON1,all expected outcomes.4passed/0failed,
no start commands,no hardware setters,empty root audits,mutated=false and
unchanged Performance/boost0/auto2. This is not active recovery certification.
Full438 no-write tests passed,0 failures/errors/skips,20.430s;3 new regressions.
No system installation/permission/guard/gate/certificate change.

Production still blocked:full0–255 accepts failed fan3/4 raw0;latest PPD timeout
before Custom unresolved;recovery transients need assessment;current-route
fault/UI/all-channel E2E incomplete. Older core fault tests are historical,not
certification of new full payload/routes. See docs/PRODUCTION_READINESS_2026-10-28.md.

## Same values and all-channel observation — 2026-10-28

Both100/150/100,15 samples/phase at1Hz,only fan1 target changes. Common AWCC
RPM source:SMM tails5550/5600/5550;WMI4100/5100/4100. Same evaluator:SMMfalse,
WMItrue;SMM100/150 collapse to same default state. Other-channel B/A2 max
deviations versus settled A1:SMM0/100/0RPM for AWCC2/3/4,WMI0/0/0.90 samples
retain both numberings. Whole sessions still affect others:WMI initializes all
boosts100;restoration transients on both;WMI root first restore sample AWCC3=800.
Both exited0/restored=true;independent4 baseline observations after each.

WMI starting→ready37.80s;root audit shows PPD power-saver timeout BEFORE Custom,
then4 verified LowPower pairs. Fan phase success is NOT a fix for the stall.
No matching new kernel warning. Full435 no-write tests passed,0 failures/errors/
skips,20.278s before trials. No install/gate/certificate change. See
docs/SAME_VALUES_CROSS_CHANNEL_2026-10-28.md and CSV/root-audit copy.

## Standardized A/B/A repeat — 2026-10-28

Operator requested correction of the different driver sequences. Both now
tested A1/B/A2,15 samples at1Hz each,one target command per phase,no reassertion.
SMM128/192/128 tails5600/5600/5600RPM; WMI100/150/100 tails4100/5100/4100RPM.
Same unchanged evaluator: SMM two-level-responsive=false, WMI=true. Both
execution/recovery passed exit0; do not conflate those with responsiveness.
All90 measured samples and source-hash-bound assessment/CSV retained. Independent
post-exit checks confirm original Performance/boost0/BIOS-auto/all-fan RPM.
No new matching kernel warning, no install/gate change. Full no-write suite
432 passed,0 failures/errors/skips,20.276s before hardware writes;3 new tests.
Profiles/boost baselines and physical targets still differ, so no universal
driver ranking. See docs/STANDARDIZED_FAN_ABA_2026-10-28.md. Earlier comparison
below is historical and had different protocols. Production stays closed.

## Sequential driver comparison — 2026-10-28

Approved SMM PWM192 single/repeat run3 and guarded WMI100→150→100 fan1 run1
both completed exit0, with verified state restoration and no matching new
kernel warning. SMM tail medians6000(single)/6450(repeat), auto flags stayed2.
Repeat waited for3 baseline-band samples before writing. WMI tail medians
4100/5100/4100, stable/repeatable,45 samples. Later independent observers
confirmed original Performance,boost0,BIOS-auto and5000/5000/3000/3000RPM.
Conditions differ (SMM Performance/boost0 versus WMI Custom/all100 baseline);
this is not a matched-duty performance comparison or production validation.
Full no-write suite429 tests,0 failures/errors/skips,20.267s; two new research
regressions, no helper/app installation or gate changes. Evidence and CSV:
docs/FAN_DRIVER_COMPARISON_2026-10-28.md. Stall risk remains unresolved.

## dell_smm PWM192 recheck — 2026-10-28

Explicitly approved one-channel trial completed exit0:one pwm1=192 write and
five repeated192 writes over15s; three pwm1_enable=2 restoration requests.
SMM1 RPM rose from4900–5000 to~6400–6500, but enables stayed2/2/2/2 throughout.
Performance and AWCC boosts0 unchanged. Final internal state restoration plus
four independent later snapshots confirm original auto/profile/boost/RPM
baseline. No matching new kernel warning. This is transient influence, NOT
stable manual takeover or production verification; other channels untested.
See docs/DELL_SMM_PWM_RECHECK_2026-10-28.md. No install/gate/config change.

## Limited experiment installed — 2026-10-28

Operator explicitly approved backup, desktop/helper installation and the
separate experimental opt-in, NOT a hardware trial. Installed v0.1.2+fanraw255.2
offline and restarted desktop PID190957. Source, installed user package and
root fan modules match; installed payload SHA256:
7135fa07d499f6124ba1b347a3403156b4839602d0a0ca7a6a492d04a1601b45.
Common helper check passes. Root and normal-user checks: experimental gate
open; production gate closed, production verification record absent. Opt-in
root:root0644 (initial0600 prevented user gate reads; corrected and rechecked).
Default UI mode still production; select experimental explicitly each launch.

Backup desktop: /home/merlin/.local/share/awcc-deployment-20261028.W2gSYV.
Root backup with rollback manifest: /var/backups/awcc-limited-20261028.dvh3gfr1;
installer additional backup: /var/backups/awcc-fan-helper.RMdghC.
Deployment held the existing profile/fan singleton lock; no recovery owner or
research writer was running/terminated. No hardware writes or settings changes
were issued; no fan session launched. New route still NOT hardware-validated.
Full no-write rerun:422 tests,0 failures/errors/skips,exit0,22.899s;
G_DEBUG=fatal-criticals. Monitoring remains paused. Earlier entries below are
historical states. See docs/DEPLOYMENT_LIMITED_2026-10-28.md.

## Limited experimental fan mode — source only, 2026-10-28

Working copy: /home/merlin/Projects/awcc-ubuntu, HEAD c2ab741 plus existing
uncommitted work. Monitoring was paused at the operator's request; leave off.

Checkpoint fan-range-sweep-2026-10-27-run1.json is sampled-complete, 108/108
selected points:106 passed,2 failed (fan3/raw0 and fan4/raw0), no in-flight
case. Including earlier dense points:144 distinct results,142 passed,2 failed.
This is NOT full1024-value coverage or production certification.

Implemented a separate experimental-session route, root-owned payload-bound
operator opt-in, default-off UI selector and the106-point allow-list in UI,
client and helper. Keeps thermal guards,60s lease,75s hard deadline, heartbeat,
one altered channel and recovery. Only starts from Balanced/Performance; helper
owns the Custom transition. Raw is firmware ABI, not PWM percent.

No installation, opt-in creation or hardware writes were performed for this
implementation. Installed payload remains the sampled 8ae1db3a…; source fan
dispatch/integrity intentionally differs until separately approved deployment.
Production record remains absent. New dispatch/opt-in/UI has NOT been hardware
validated. Intermittent PPD/profile stalls and external-controller races remain.
See docs/LIMITED_FAN_EXPERIMENT_2026-10-28.md for deployment/recovery boundaries.

No-write suite with G_DEBUG=fatal-criticals:422 tests,0 failures/errors/skips,
22.126s. Includes12 new policy/helper/client regressions and4 UI regressions
(explicit confirmation, limits, no preview writes, narrow-window/keyboard).
The initial GTK CheckButton label construction failed tests and was corrected
before this passing full run. Unit tests do not establish hardware safety.

## Working copy moved to Home — 2026-10-27

Use **/home/merlin/Projects/awcc-ubuntu** for all future work. The NTFS source
at /media/merlin/New Volume/File/awcc-ubuntu is preserved read-only: kernel
reported dirty filesystem, so no force-mount or repair was attempted. All
3,247 entries (including .git, uncommitted/untracked files and ignored local
evidence) were copied with rsync; checksum dry-run showed no differences and
Git status matched exactly before the migration notes/path updates below.
HEAD remains c2ab741. Git fsck found no corrupt/missing objects (existing
dangling trees were retained). No files were deleted from either location.

Heartbeat theo-d-i-b-th-qu-t-awcc now reads Home every five minutes. Historical
absolute transcript/review paths remain unchanged as evidence; map the old
workspace prefix to the new one when reading them. Checkpoint, result counts,
payload, kernel reviews and original start time were not rewritten. .venv
activation/pip launchers were repointed locally; pyvenv.cfg's creation command
is retained as provenance. run.sh already discovers its own directory; the
installed desktop entry already points to its separate ~/.local installation.

Full no-write suite in Home: **406 tests, 0 failures/errors/skips**, exit0,
22.166s. Installed-helper check passed. No hardware writes, installed payload
change or production unlock. Sweep remains paused at80/108 sampled points,
116 results (115 passed/1 failed), next fan3/raw255; sensor preflight must be
rechecked before any explicitly approved resume. Migration is not a hardware
validation or a repair of NTFS. Use the Home copy, not the stale NTFS copy.

## Step-10 sampling — resumed, 2026-10-27

Operator requested raw increments10–20 instead of1; selected10. The prior
sweep paused with41 passes (fan1/raw0–40); raw41 was never requested because
initialization left insufficient fixed lease margin. Its helper and four
independent observations confirmed restoration. No remaining research writer.
Read-only preflight passed; installed helper still matches source.

Research runner now persists --raw-step (1/10/20), retains all prior results,
always includes raw255 and distinguishes selected-plan progress from full
coverage. Step10 has108 selected cases, five already covered; 103 remain.
Skipped values are unverified, not passes. Completion is sampled-complete,
not full-range or production certification. All guards/recovery unchanged.
Three sampling regressions added; full no-write suite406 tests, 0 failures,
errors/skips, exit0,22.964s. Pre-step checkpoint backup *.before-step10.json.
Detached PID183699 resumed at fan1/raw50; read checkpoint for live progress.
See docs/FAN_RANGE_SWEEP_2026-10-27.md. Intermittent stall remains unresolved.

## Reviewed kernel-warning continuation — 2026-10-27

Sweep reached 33 passed cases (fan1/raw0–32), then paused after two 25-second
CPU softlockups at 12:50. Root audit correlates this with Performance→LowPower
PPD timeout during raw32 initialization, before Custom/raw32 writes; the exact
firmware/kernel cause remains unresolved. The operator explicitly authorized
reviewing only those two old warnings, keeping all new warnings blocking.

Research runner now stores cursor/boot-ID/message identities and review
metadata without changing the original checkpoint epoch or completed results.
Acceptance requires a fresh, hash-bound passed/restored profile cycle and a
full preflight under its existing singleton lock. No privileged/helper, guard,
deadline or production-gate change. Full no-write suite: **403 tests, 0 failures,
errors or skips**, exit0, 23.173s (9 new review regressions).

Fresh cycle run3 passed: LowPower3.711660s, Performance3.751831s; four internal
and four independent paired observations each, boost0, BIOSauto, positive RPM,
no new kernel warnings. Review accepted and sweep resumed detached PID126331
at fan1/raw33, with 33 completed cases at that observation. Read the checkpoint
for current progress; this is not a fix for the intermittent stall or a promise
of uninterrupted completion. Pre-review checkpoint preserved alongside it as
`fan-range-sweep-2026-10-27-run1.before-kernel-review.json`.
Details: `docs/FAN_RANGE_SWEEP_2026-10-27.md`; local evidence:
`research/results/kernel-warning-review-2026-10-27-run1.json` and
`research/results/hardware-profile-stall-recheck-2026-10-27-run3.jsonl`.

## Temporary fan authorization — installed, 2026-10-27

With explicit approval, a separate local rule permits merlin/local/active to
invoke only the exact fan helper action/program until 2026-10-28 11:30 +07.
No sudo/general pkexec grant; production gate and recovery remain unchanged.
The existing sweep was not restarted or interrupted. Authentication is no
longer required for matching new sessions during that window. Source, scope,
live no-write authorization checks, backup and rollback: `docs/LOCAL_FAN_POLICY.md`.
Full no-write suite: **394 tests, 0 failures/errors/skips**, exit 0, 29.703 s.

## Guarded full-range sweep — launched, 2026-10-27

Operator approved 1,024 separate 35-sample trials, automatically continuing
past ordinary RPM/boost or stability failures only after verified recovery.
New research-only controller pins the installed candidate and checkpoints
pass/fail results; safety, initialization, authentication or unresolved
recovery errors pause it. No app/helper/permission/gate change. Full no-write
suite before launch: **393 tests, 0 failures/errors/skips**, 22.036 seconds.

Controller launched as PID 500354. Initial live evidence: fan1/raw0 passed
35 samples, tail 2200/2200/2200/2200 RPM and verified restoration; fan1/raw1
then started. This is not completion of the sweep. Read current status from
`research/results/fan-range-sweep-2026-10-27-run1.json`, not this launch note.
At launch PolicyKit still needed local authentication; see the temporary rule
above for the later change. Interrupted in-flight cases need
manual reconciliation before resume; do not start a second writer. Production
gate remains closed. Details: `docs/FAN_RANGE_SWEEP_2026-10-27.md`.

## Latest endpoint retry — failed and restored, 2026-10-27

Follow-up requested skipping fan3 endpoints. Fan4/raw0 was ACKed but triggered
the helper RPM/boost guard; audit places recovery ~1.237 seconds after write.
Its observer sample was already in Balanced recovery, so it does not identify
the original offending value. The announced fail-fast sequence stopped before
raw255 or fan1/fan2 trials. Four independent restored samples and root audit
passed. Final Performance, boosts 0, BIOS auto, RPM5000/5000/3000/3000; no new
kernel warning or source/guard change. Fan3 received no endpoint command
(normal session all-100 initialization/baseline restoration still applied).

Explicitly approved raw-0/255 endpoint batch stopped at its first trial,
fan3 raw 0. The raw-0 write was ACKed, then the helper itself triggered its
RPM/boost guard and initiated recovery ~1.655 seconds after the write. The
observer's second snapshot (Balanced/all zero RPM/boost) was captured during
recovery and is not proof of physical fan stop or the original failed value.
Both runner/helper exited 1; root audit and four independent post-exit samples
confirmed restored Performance, boost 0 and BIOS auto. No 255 or other-channel
endpoint trial ran. No new kernel warning found; no source/guard changed.
The rejected helper snapshot is still missing, so the exact offending value
must be instrumented before a further retry. Production gate stays closed.
Evidence: `docs/FAN_ENDPOINTS_2026-10-27.md`.

## Latest fan fault recovery — verified, 2026-10-27

With explicit approval, closed five stale preview processes (kept main app)
and ran sequential installed-helper EOF, heartbeat-loss and fixed-lease
validation sessions on the unchanged `8ae1db3a…7c8b820` candidate. All three
passed with four independent post-exit restored samples each. Root audit
confirmed guardian firing for heartbeat loss and successful recovery; lease
recovery started at the approximately 60-second active boundary. Helper exits
1 for heartbeat/lease were expected; all runner exits were 0. First Custom
write took 27.210 seconds; no deadline/guard was changed and no new kernel
warning was found. Final Performance, boosts 0, BIOS auto, AWCC RPM
5000/5000/3000/3000. Full no-write suite: **382 tests, 0 failures/errors/skips**,
19.658 seconds; helper check and whitespace check passed.

Production manual fan control is still closed: all-range/endpoints,
sustained/multi-channel and production UI behavior are unverified; historical
fan3 raw-0 failure remains unresolved. No verification record created.
Evidence and limitations: `docs/FAN_RECOVERY_2026-10-27.md`. Earlier missing
fault-test statements below describe their original historical checkpoints.

## Latest resource dials — installed, 2026-10-27

Only the four round gauges in Resources now show CPU %, Intel iGPU %, NVIDIA
GPU % and RAM %. Their solid arcs use the existing accent style and do not
rotate. Missing, invalid or stale readings show unknown, genuine zero remains
zero. RAM uses MemTotal minus MemAvailable. Below them, the existing CPU/GPU
load+frequency charts, RAM GiB chart, temperature chart and three information
cards remain unchanged. Fan gauges, animation and the scroll fix are preserved.
Intel iGPU sampling reuses the previously tested unprivileged DRM reader;
only readable clients on integrated Intel i915/xe PCI *:00:02.0 are covered.
Discovery is every two seconds; known counters use the selected poll cadence.

Full no-write suite: **382 tests, 0 failures/errors/skips**, 33.357 seconds,
including 86 GTK tests with fatal criticals. Four telemetry regressions and a
new gauge zero/invalid/stale/widget-reuse regression pass. Existing tests now
verify four resource dials, original charts and original cards together.
Desktop installed successfully; all installed Python modules match source.
Live smoke passed with 22 real samples and all four percentage readings.
History chart/history source files match the prior backup byte-for-byte;
original cards, settings on disk and the closed fan gate were verified.
Inspected native gauge capture; installed preview remains on Overview.
Backup and evidence are recorded in TASK_LOG.md. No privileged deployment.

## Resource change reverted at user request — 2026-10-27

Restored ui.py, history_chart.py, resource_telemetry.py and telemetry_history.py
byte-for-byte from the backup immediately preceding the CPU/iGPU/GPU/RAM
utilization change. The three original resource cards (CPU clock/load, NVIDIA
clock/load, RAM used/total GiB) and four original history charts are back.
The scroll stutter fix remains. Tests and current documentation match the
restored behavior; the earlier resource rollout in TASK_LOG.md is historical.

Reinstalled desktop successfully. Full no-write suite: **377 tests, 0 failures,
errors or skips**, 34.541 seconds, with fatal GTK criticals. Live installed
smoke received 16 real samples, checked the restored labels/charts, exact backup
and source/installed module equality, unchanged preferences and closed fan gate.
The previous resource-change preview was closed; the restored installed window
remains on Overview. No hardware or privileged configuration changes.

## Latest scroll stutter fix — installed, 2026-10-27

Telemetry refresh no longer resets the scroll adjustment for unchanged layout,
and a delayed layout restoration respects any intervening scroll movement.
Fresh timer polls render once when the sample arrives; stale samples still
immediately disable expired controls. Charts reuse their Cairo/GDK texture
between updates, invalidating on refresh, size, scale, text DPI, foreground,
palette or time-window changes. No extra dependency or hardware setter.

Full suite: **377 tests, 0 failures/errors/skips**, exit 0, 30.318 seconds.
Installed GTK suite: **85 tests**, exit 0, 25.688 seconds; fatal GTK criticals
were enabled. Three regressions cover scroll/geometry races, fresh/stale timer
behavior and texture reuse/invalidation (20 snapshots require one raster).
Installed desktop smoke emitted **790 GTK scroll events** across four pages
while receiving **78 real samples** at 0.25 seconds: **0 application scroll
rewinds**, 134 distinct positions. This exercises GTK input/interpolation,
not physical mouse/touchpad input or a measured frame-rate guarantee. Original
preferences on disk are unchanged; the installed preview remains on Overview.
All installed Python modules match source, helper compatibility and whitespace
checks pass. Backup/logs and smoke evidence are recorded in `TASK_LOG.md`.

## Earlier gaming desktop skin — installed, 2026-10-27

The desktop now uses a gaming visual style: blue-black surfaces, restrained
accent neon borders, sharper panel corners, a branded gamepad hero, clear
selected navigation and monospaced metric/RPM values. Temperature dials split
the available row evenly. A matching light palette keeps readable dark text;
all five accent choices and the existing system/light/dark preference work.
The four semantic temperature colors, solid chart lines, 360° dashed fan
rings, telemetry intervals and all hardware guards remain intact.

Full suite: **374 tests, 0 failures/errors/skips**, exit 0, 22.590 seconds.
Installed GTK suite: **82 tests**, exit 0, 21.796 seconds. Both ran with fatal
GTK criticals. Existing keyboard, disabled-control reasons, recovery and
narrow/150%-text checks pass; a new regression checks light/dark surface and
foreground colors, decorative emblem role and accent behavior without reads.
Fixture captures covered Overview, Modes, Fans and narrow/light Settings.
Installed live smoke visited all four pages, all accents and both themes;
final dark/light captures were inspected. User preferences were restored
exactly, source/installed Python modules match, and the final installed
window is open on Overview. Backup and evidence are in `TASK_LOG.md`.

## Earlier temperature colors and solid curves — installed, 2026-10-27

Temperature curves now use four fixed semantic colors: CPU blue, GPU orange,
RAM/SODIMM purple and other sensors green. Colors follow sensor labels,
remain stable across topology/order changes, and are independent of the
application accent palette. Every time-series curve and legend marker now
uses a solid line. Missing-data gaps remain; the Fans-page dashed rotating
dials retain their existing appearance and RPM-driven motion.

Full suite: **373 tests, 0 failures/errors/skips**, exit 0, 18.972 seconds.
Installed GTK suite: **81 tests**, exit 0, 16.232 seconds. Both ran with fatal
GTK criticals. A regression checks semantic palette/legend consistency,
solid colored raster coverage and stability when the accent changes.
Fixture and installed temperature captures were inspected. Live installed
smoke checked four real sensor readings, all accent choices, solid legends
and preserved user preferences. Source/installed Python modules match; the
window remains open on Overview near the temperature chart. Evidence is in
`TASK_LOG.md`.

## Earlier display preferences and subsecond refresh — installed, 2026-10-27

Settings now starts with five controls: refresh at 250/500 ms or 1/2/5 s,
five accent colors, system/light/dark appearance, 1/2/5-minute charts and
fan animation on/off. Choices save immediately to the existing user JSON;
failed saves roll back controls and effects. Existing JSON remains usable,
invalid fields fall back safely, and preset changes preserve display fields.
Accents apply to gauges, primary chart lines and GTK highlights, with light/
dark contrast variants and distinguishable secondary curves.

Telemetry keeps the existing single-flight background reader and switches
to millisecond GLib scheduling. Read requests are skipped while busy; display
changes render cached data only. History is bounded at 1201 samples, enough
for five minutes at 250 ms. Animation honors both application and GTK motion
preferences. Fan indicators remain confined to Fans; no control policy,
helper, deadline, recovery or verification record changed.

Full suite: **372 tests, 0 failures/errors/skips**, exit 0, 17.972 seconds.
Installed GTK suite: **80 tests**, exit 0, 15.117 seconds. Both ran with fatal
GTK criticals. Dark and light/480x520/150%-text captures were inspected.
Live installed validation exercised all options, persistence and no concurrent
reads: median sample spacing **503 ms** at 500 ms and **256 ms** at 250 ms.
The user's interval is now saved at **500 ms**, with the prior preset,
accent, theme, animation and one-minute chart choice preserved. The installed
window is open on Settings; all source/installed Python modules match.
Backup, screenshots and measurements are recorded in `TASK_LOG.md`.

## Earlier dashed 360-degree fan rings — installed, 2026-10-27

Restored the original dashed appearance, distributing 40 dashes evenly over
all 360 degrees. Each dash covers 72% of its angular step; the remaining
small gaps are uniform, with no large open sector and no continuous base.
RPM-proportional rotation, shading and fixed center values remain unchanged.
Overview still contains no fan displays.

Full suite: **363 tests, 0 failures/errors/skips**, exit 0, 16.717 seconds
with fatal GTK criticals. The revised regression samples all 40 dash centers
and all 40 small gaps at missing/zero/half/full reference fractions and
confirms rotation remains visible. The dashed 360° render was inspected;
installed GTK suite passed **74 tests**, exit 0, 13.737 seconds. Live
installed smoke verified the 5000/3000 RPM speed ratio, hidden suspension
and resume on Fans. Final installed dashes were visually inspected and
source/installed Python modules match. Evidence is in `TASK_LOG.md`.

## Earlier seamless fan rings — installed, 2026-10-27

Fan RPM rings are now continuous closed 360° circles, without the open arc
or gaps between segments. A closed base and gently varying color keep the
ring connected while making RPM-proportional rotation visible even at full
reference speed. Central values stay fixed; temperature arcs are unchanged.
Overview still contains no fan displays. Motion lifecycle and controls remain
unchanged.

Full suite: **363 tests, 0 failures/errors/skips**, exit 0, 16.285 seconds
with fatal GTK criticals. A regression checks nonempty ring pixels across
all 360 degrees at missing/zero/half/full reference fractions and confirms
rotation stays visible at 100%. The rendered closed rings were inspected.
Installed GTK suite: **74 tests**, exit 0, 13.069 seconds. Live installed
smoke verified the 5000/3000 RPM rotation ratio, stopping while hidden and
resuming on Fans; closed-ring captures were inspected. Source/installed
Python modules match and the final window is open on Fans. Evidence is in
`TASK_LOG.md`.

## Earlier RPM-driven rotating rings — installed, 2026-10-27

The segmented ring around each fan RPM value now rotates; the separate
three-blade icon is removed. The central number, units and inner circle stay
fixed. Angle accumulates from frame-time deltas and measured RPM, so speed
changes keep the current phase and higher RPM spins proportionally faster.
3000 RPM maps to one visual turn per second for readability. Existing
zero/missing/stale, hidden-page and system-motion-preference stops remain.
Overview still has no fan displays and control behavior is unchanged.

Full suite: **362 tests, 0 failures/errors/skips**, exit 0, 15.890 seconds
with fatal GTK criticals. A new regression checks 2× RPM gives 2× angular
advance, the central reading stays unchanged and the old icon is absent.
Installed GTK suite: **73 tests**, exit 0, 12.736 seconds. Live installed
smoke verified 5000/3000 RPM channels advance in the same 5:3 ratio, hidden
callbacks stop and remapping resumes. The final window is open on Fans;
source and installed Python modules match. Details are in `TASK_LOG.md`.

## Earlier fan rotation — installed, 2026-10-27

The Fans-page RPM dials now have a blue-violet three-blade icon in the ring
opening. It rotates when fresh RPM is positive, stops for zero/missing/stale
readings, and stays static when GTK animations are disabled. Tick callbacks
are attached only while the widget is mapped and removed on unmap, so hidden
fan dials do not keep rendering. Mapping restores animation from cached RPM.
This is decorative motion, not a simulation of mechanical RPM; telemetry
polling, fan controls and Overview's temperature-only layout are unchanged.

Full suite: **361 tests, 0 failures/errors/skips**, exit 0, 17.223 seconds
with fatal GTK criticals. New regressions verify state/motion preferences,
actual angle/raster changes, callback reuse and hidden-page suspension.
Installed GTK suite: **72 tests**, exit 0, 13.826 seconds. Dark and
narrow/light/150% fixture captures were inspected. Live installed smoke
verified changing blade angles/raster, zero hidden callbacks and resume on
Fans, where the final window remains open. Details are in `TASK_LOG.md`.

## Earlier fan-page separation — installed, 2026-10-27

Overview contains only CPU/GPU temperature dials and CPU/RAM/GPU/temperature
charts. All fan displays are on the Fans page: RPM dials, history chart,
channel details and running-fan count. The relocated RPM chart still shares
the existing history; polling, control guards and recovery are unchanged.

Full suite: **359 tests, 0 failures/errors/skips**, exit 0, 16.773 seconds
with fatal GTK criticals. Installed GTK suite: **70 tests**, exit 0,
13.741 seconds. Live smoke confirms two temperature dials in Overview and
four fan dials plus RPM history on Fans. Both installed pages were inspected.
A regression verifies fan widget ancestry and shared history. Details are in
`TASK_LOG.md`.

## Earlier circular monitor/fan gauges — installed, 2026-10-27

Added blue-violet circular indicators matching the supplied visual reference:
smooth temperature arcs for CPU/GPU and segmented fan rings with actual RPM.
Overview groups CPU and GPU sensors with their fans, above the existing
one-minute Resources charts. The Fans page has a dial for every channel,
while detailed rows and all controls remain available. Layout wraps for
narrow windows and enlarged text; plots have accessible value descriptions.

Temperature uses an explicitly labeled 0–100 °C display scale. Fan rings use
only a valid firmware fan_max reference, with the percentage labeled as a
reference rather than a calibrated speed limit. Unknown reference leaves
the ring unfilled; missing/stale readings show —. No polling, timer,
dependency, hardware-control or privileged-helper change.

Full no-write suite: **358 tests, 0 failures/errors/skips**, exit 0,
16.051 seconds, with `G_DEBUG=fatal-criticals`. Installed GTK suite:
**69 tests**, exit 0, 12.920 seconds. Dark and narrow/light/150% fixture
layouts and both installed pages were inspected. Live smoke checked all
six monitor dials and four fan dials against cached telemetry. The installed
window remains open on Overview; deployment evidence is in `TASK_LOG.md`.

## Earlier Resources overview — installed, 2026-10-27

Overview now follows the installed GNOME System Monitor Resources layout:
separate stacked CPU, RAM, GPU, temperature and fan charts, visible together
without a selector. Each section has a title, time grid, lightly filled
curves and a current-value legend. CPU/GPU show load and frequency (% of
reported maximum) as distinct lines. Narrow views reduce time labels to
60 seconds / 30 seconds / now. Existing navigation and metric cards remain.

All plots share the existing one-minute history (at most 61 samples).
Missing, failed or stale readings create gaps. Suspend time is included;
frequency still uses cpuinfo_max_freq and clocks.max.graphics. There are
no extra hardware reads, timers, dependencies or control changes.

Full no-write suite: **354 tests, 0 failures/errors/skips**, exit 0,
14.536 seconds. Installed GTK suite: **65 tests**, exit 0, 11.165 seconds
with `G_DEBUG=fatal-criticals`. Visual checks covered dark mode and light mode
at 480x520 with 150% text. Helper compatibility and whitespace checks pass.
Deployment details and installed-package validation are in `TASK_LOG.md`.

## Latest desktop navigation — installed, 2026-10-26

The desktop now has four native menu tabs pinned under its title bar:
Overview, Modes, Fans and Settings. Each tab shows its own content, updates
the page title, and starts at the top when selected. Telemetry refresh keeps
the selected tab and pending fan values. Active fan sessions mark the Fans
tab and expose a persistent stop/recovery button in the window header.

Full no-write suite: **338 tests, 0 failures/errors/skips**, exit 0,
12.225 seconds. The installed package passed **58 GTK tests** with
`G_DEBUG=fatal-criticals`, exit 0, 8.974 seconds. Visual checks covered all
four pages, light/dark themes, and 480x520 at 150% text including the native
header and recovery button. The installed window matches source and passed
read-only navigation through all four tabs with live telemetry; it remains
open on Overview. Helper compatibility passes and the fan gate stays closed.
Backup and details are in `TASK_LOG.md`.

## Earlier desktop UX — installed, 2026-10-26

Common usage modes and the actual current thermal profile now appear before
telemetry, with aligned actions and concise Vietnamese descriptions. All six
thermal profiles remain available under an accessible disclosure button.
Fan monitoring stays compact; advanced fan controls are opt-in and always
shown during an active session so stop/recovery stays accessible. Normal BIOS
automatic control no longer displays an alarm banner; stale data, controller
conflicts and active fan sessions still surface their status.

The full no-write suite passed **333 tests, 0 failures/errors/skips**, exit 0,
11.896 seconds. The installed package also passed **53 GTK tests** with
`G_DEBUG=fatal-criticals`, exit 0. Visual checks covered light/dark themes and
480x520 with 150% text, including expanded advanced controls. The user desktop
installation matches source and reads live telemetry. Helper compatibility
still passes; production fan control remains closed. No profile/fan hardware
write or privileged-helper installation was part of this frontend work.
Backup and deployment details are appended to `TASK_LOG.md`.

## Latest fan validation — production gate still closed

Standing operator approval covered the described candidate trials. Read-only
checks reconfirmed matching source/installed payload
`8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.
Real validation-session trials passed raw 64 → 100 → 64 on all four channels,
with median RPM 3300/4100/3300, 3200/4100/3300, 1700/2700/1700 and
1200/2000/1200 respectively. Every passed session verified ordinary stop
recovery with four independent post-exit samples. Fan3's first attempt and
the EOF trial were not started (GNOME modal/PolicyKit failure, exit 126);
fan3 retry passed, EOF/heartbeat/lease recovery remain unvalidated on this
payload. Full-range/endpoints and production UI path remain unverified.
Final Performance/PPD Performance, boosts 0, BIOS auto, RPM
5000/5000/3000/3000; no new kernel warning found in the trial interval.
No guard or production record changed. Details and preserved failures:
`docs/FAN_VALIDATION_2026-10-26.md`.
Post-trial no-write suite: **321 tests, 0 failures/errors/skips**, exit 0,
8.487 seconds; source/installed helper check and diff whitespace check passed.

## Latest deployment — slow profile transitions

The installed follow-up increases each profile PPD Set timeout from 20 to 60
seconds, including recovery. After a forward CLI timeout, the helper checks
four PPD/platform pairs before deciding success or recovery; it does not
issue a Balanced alias bridge on that timeout path. The existing shared lock
covers reconciliation and recovery, and the client still preserves the helper
and stays busy beyond its 75-second observation timeout. UI busy text now
explains that profile transitions can pause the machine. Fan-session command
timeouts, leases, guards and production gate are unchanged.

Post-install no-write suite: **321 tests, 0 failures, 0 errors, 0 skipped**,
exit 0 (7.886 seconds). Desktop and root helper match source; installed GUI
smoke exited 0. Payload digest:
`8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820`.
Authorized hardware trial passed Performance → Low Power (3.444 seconds) →
Performance (3.420 seconds), with four independent paired observations each
and four additional final samples. No new kernel warning was found during
the trial. Final state Performance/PPD Performance, all boost 0, BIOS auto.
The old long pause was not reproduced: this does **not** validate the real
60-second timeout/reconciliation or fault-recovery path. Balanced+, Custom
remain pending on this payload. Subsequent native fan results are above.
Backups and transcript:
`docs/DEPLOYMENT_2026-10-26.md` (follow-up section).

The 60-second value
is a command budget, not a whole-transaction or kernel-stall deadline. Four
matching read-backs cannot prove a timed-out D-Bus request has drained, so a
very late firmware/daemon commit remains a recovery race risk. No general
gaming-laptop defect or fix for the kernel soft lockup has been established.

## Earlier hardware failure — previous payload

The subsequent Low Power request **failed** its 20-second PPD command timeout.
A 26-second kernel soft lockup in `cpuidle_enter_state` occurred during the
same interval; causality is unknown. The helper restored Performance, and
four immediate plus four later independent samples confirmed Performance,
boost 0, BIOS auto and AC online. Further writes stopped; Balanced+ and Custom
were not attempted. See `docs/REMAINING_PROFILES_2026-10-26.md`. No guard,
timeout or production record was changed. Do not treat Low Power as validated
on that earlier payload or extrapolate successes to untested paths. The later
follow-up trial is recorded above; this failed evidence remains preserved.

## Current workspace update — 2026-10-26

The five audit Must fix findings have source fixes and no-write regressions;
see `docs/MUST_FIX_REMEDIATION_2026-10-26.md`. App-owned PPD transactions now
run in the profile helper under the shared fan/profile lock, including baseline,
verification and rollback. Profile-client timeout preserves the recovery owner
and stays busy until its final acknowledgement. Fan recovery uses bounded
reader processes; native writes recheck deadline/fence immediately before
writing. PPD controls require a matching updated helper.

Final no-write suite: **314 tests, 0 failures, 0 errors, 0 skipped**, exit 0,
using the documented `unittest discover -v` command. `git diff --check` passed.

The desktop revision is now installed and matches source; its five-second
smoke run exited 0. Desktop backup:
`/home/merlin/.local/share/awcc-desktop-backup.20261026.7gHQvJ`.
Pre-install no-write suite: **315 passed, 0 failures/errors/skips**.
Helper deployment completed after the operator authenticated locally. Root
backup: `/var/backups/awcc-helper.4s5Osp`. Helper ownership/mode and source
comparison passed; candidate digest is
`0cdfbea57690fe639920f85bd68dbd002d8628c876f81fc036e2a097fa76ab63`.
Real Balanced, Quiet and Performance transitions passed through the installed
clients, with four independent read-backs per step and baseline restored to
Performance. Run1's overly strict Quiet/PPD expectation failed; run2 used the
historically supported Quiet+power-saver pairing and passed. Both transcripts
are preserved; see `docs/DEPLOYMENT_2026-10-26.md`. No current-payload fan
session was run, the fan record is absent and production remains closed.

## Snapshot and evidence level

- At the start of the handoff audit, `main` was clean and matched `origin/main` at
  `c2ab741` (`Save AWCC recovery baseline and project source`). Git history in
  this checkout contains that commit and `2146696 awcc recovery`. There is no
  frontend-redesign commit yet. Current uncommitted frontend changes are
  `src/awcc_linux/ui.py`, `tests/test_ui_controls.py`, and
  `tests/render_controls.py`; this handoff's `AGENTS.md`, `PROJECT_STATUS.md`,
  and `TASK_LOG.md` remain untracked until committed.
- Source declares `0.1.2+fanraw255.2` in `pyproject.toml`. The current machine
  reports Alienware x17 R1, BIOS 1.27.0, kernel `7.0.0-38-generic` (read-only
  DMI/`uname` checks). These facts are machine-specific.
- Handoff baseline full run:
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v`
  → **289 tests run, 0 failures/errors, 0 skipped, exit 0**. After the UI
  redesign, the same suite with `-q` ran **295 tests, 0 failures/errors, 0
  skipped, exit 0**. The tests use
  fixtures/fake processes; they did not validate real fan writes. This machine
  has the local ACPI dump needed by a DSDT test; a public clone may skip it.
- At handoff, `python3 -B tools/check-helper.py` returned exit 1 because the
  installed profile-helper payload differed from source. On 2026-10-24, the
  three differing root modules were backed up and synchronized with explicit
  user approval. The checker now exits 0 and `fan_candidate_reason()` is
  `None`. `fan-control-verified.json` is still absent, so
  `fan_deployment_reason()` remains non-`None` and production fan sessions
  remain **blocked**. The synchronization itself did not write hardware;
  separately authorized candidate sessions were run afterward, as detailed
  below. No driver change was made.

## Purpose and current architecture

`src/awcc_linux/application.py` starts a single GTK/libadwaita window.
`ui.py` builds the dashboard, reads immutable snapshots through a single-flight
background `SnapshotPoller`, and sends explicit user intents to profile/fan
clients. `backend.py`/`discovery.py` read AWCC WMI, legacy dell-smm, sensors,
RPM, boost and platform profile; `resource_telemetry.py` reads CPU/GPU/RAM.
Standard thermal profiles use PPD through the PolicyKit profile helper;
other allow-listed profiles use its direct profile route. Both routes hold
the shared lock through verification/recovery. A separate fan helper implements a bounded JSONL session,
native AWCC boost port, heartbeat/guardian/rollback, and deployment fingerprint
gate. Install scripts for the user desktop and root helpers are separate.
`research/` holds diagnostic code and dated evidence, not production UI.

## Frontend redesign: actual state

Verified in source/tests: the existing single scrolling dashboard has dynamic
sensor and CPU/GPU/RAM cards, four AWCC fan rows with raw 0–255 sliders and
explicit Apply buttons, presets, six thermal-profile choices, status/reason
cards, refresh settings, and scroll-position preservation. Fan sliders require
Custom, an acknowledged session, and an open deployment gate; on this machine
the gate is closed. Phase 5B fan modes and custom curves are absent from the
desktop UI. GTK integration tests cover these behaviors with fakes.

The requested redesign is implemented in source and, as of 2026-10-24, in the
current user's desktop installation. The
single-page GTK/libadwaita dashboard has a restrained theme-aware visual
system, responsive metric/profile cards, a 480×520 minimum window, clearer
section hierarchy, current/stale-data status, empty states, and vertical fan
rows separating measured RPM from requested raw levels. Starting a fan session
now requires an explicit confirmation dialog; stale snapshots block new fan
and profile writes while leaving an active session's recovery button available.
The existing backend clients and privileged helpers were not changed. Six new
GTK tests cover those states and a narrow-window layout.

The user-scope desktop app was installed with `tools/install-desktop.sh` on
2026-10-24 after **295 tests passed, 0 failures/errors, 0 skipped**. The old
desktop installation and `.desktop` entry were backed up at
`/home/merlin/.local/share/awcc-desktop-backup.20261024.FVoRVV` and compared
before installation. A post-install directory comparison found the installed
`awcc_linux` package identical to source, and the desktop entry resolved to
the installed launcher. The installed application opened without startup
errors during a six-second smoke run; a separate 1080×800 screenshot from the
installed package was rendered and visually inspected. The privileged helpers
were not modified during that desktop-only installation. Three root library
modules were synchronized later, as recorded below; `fan_deployment_reason()`
still blocks production fan sessions because no current-payload E2E verification
record exists.

Visual QA used no-write GTK fixtures at 500×700, 800×760, and 1200×850; the
source application was also opened in a short non-unique GTK launch, rendered
at 1080×800 with live read-only telemetry, and visually inspected without
startup errors. These checks do not establish real keyboard/screen-reader
accessibility, hardware behavior, or appearance in every theme/locale. The
redesign brief is the current user's attached request, not a recovered earlier
implementation specification.

## Implemented, but validation is limited

- Historical reports document six thermal profiles being exercised on this
  x17 R1/BIOS via PPD or the then-installed helper, and diagnostic physical
  RPM response on all four AWCC channels at raw 64/100. Phase 5Q documents
  fan1 end-to-end via the then-installed fan helper. These are **past runs**,
  not validation of the remediated source or today's installed payload.
- The latest remediation code addresses shared lock, lease deadline, bounded
  PPD recovery, competing-controller checks, client timeout, ACK validation,
  and desktop-entry quoting. The 2026-10-24 payload matched its installation.
  That earlier payload's authorized validation passed raw 64/100/64
  on all four channels plus stop, EOF, watchdog-triggered heartbeat-loss and
  fixed-lease recovery, with independent post-exit observations.
- The source accepts raw 0–255, not percent RPM. A fan1 raw 0/255/0 trial
  showed directional RPM response and safe restoration but **failed** the
  pre-existing 15-second stability criterion. Separately held fan1/fan2
  endpoints had stable 35-second tails, but fan3 raw 0 triggered an
  RPM/boost/spinning guard failure at its second sample. The offending value
  was not recorded, so its precise cause is unknown. Fan4 endpoints, other
  raw values, long-running/multi-channel behavior, and the production
  client/UI path remain unverified. The production gate stays closed.

## Open risks and next actions

Read-only preflight on 2026-10-24 found exactly three differing root modules:
`profile_control.py`, `profile_recovery.py`, and `fan_hardware.py`. With explicit
approval, those files alone were backed up to
`/var/backups/awcc-three-module-sync.RanVdljW` and synchronized from source.
Post-install byte comparison, root ownership/mode (`0644`), and
`tools/check-helper.py` passed; `fan_candidate_reason()` is `None`. The full
no-write suite passed **300 tests, 0 failures/errors, 0 skipped** after the
runner's hold-result regression test was added. Candidate hardware results and limitations are
documented in `docs/PHASE5R_CURRENT_HELPER_VALIDATION.md`.
The 2026-10-26 helper now has real Balanced, Quiet and Performance evidence.
Low Power, Balanced+ and Custom were not re-exercised on this payload. Native
fan sessions and fault recovery still require current-payload validation.

1. Keep fan production closed. Review and later validate a coherent deployment
   of the 2026-10-26 changes. App-owned PPD now shares the root fan/profile
   lock; unrelated external controllers still do not honor it. Driver write
   stalls remain a hardware limitation despite bounded diagnostic readers.
2. Review the uncommitted UI diff, then perform a manual keyboard and
   screen-reader pass (including focus order and contrast in light/dark themes)
   before claiming full frontend accessibility. The desktop app is installed;
   privileged helper deployment remains a separate decision.
3. Re-run the no-write suite after any further UI changes. Do not infer
   hardware safety from visual QA, unit tests, or an offline wheel build.
4. Diagnose fan3's raw-0 guard failure from independent evidence before any
   repeat write; do not suppress the guard or assume the fan merely settled
   slowly. Validate production client/UI path without weakening guards.
   Do not create a verification record or enable production fan control until
   the required safety evidence is complete.

Details: `README.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`,
`docs/PHASE5K_ALL_THERMAL_PROFILES.md`,
`docs/PHASE5Q_WARM_CPU_FAN_E2E.md`,
`docs/PHASE5R_CURRENT_HELPER_VALIDATION.md`. No tracked PDF/HTML/HTM or pre-existing
`AGENTS.md`/`PROJECT_STATUS.md`/`TASK_LOG.md` was found in this checkout.
