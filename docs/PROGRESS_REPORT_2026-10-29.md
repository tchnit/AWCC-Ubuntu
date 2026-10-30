# Alienware Control Center (Ubuntu) — AI Progress Report
**Generated Date:** 2026-10-29  
**Target Architecture:** Alienware x17 R1 (Ubuntu Linux 24.04 / Kernel 7.0.0-38-generic HWE)  
**Document Purpose:** Machine-readable engineering status report for AI coding agents (Codex / Antigravity / Claude) summarizing the 2026-10-29 sprint, system constraints, verified changes, test evidence, and open roadmap items.

---

## 1. System Overview & Core Guardrails

This project provides a native GTK 4 / libadwaita control application and hardware telemetry suite for the Alienware x17 R1 on Ubuntu.

### Mandatory Operational & Safety Rules (DO NOT BYPASS)
1. **Fan Control Safety Gate is CLOSED:**
   - Never create `fan-control-verified.json` or bypass `fan_deployment_reason()` without explicit user authorization and verified hardware safety evidence.
   - Never describe unit test success, build success, or fan-boost read-backs as hardware validation.
2. **Read-Only / No-Write Execution by Default:**
   - Normal test runs must use the no-write suite:
     ```bash
     PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
     ```
   - Do NOT run hardware setters, validation sessions, research probes, or root installers during ordinary development.
3. **Privileged Boundaries & Watchdogs:**
   - Root helper (`awcc-fan-helper`, `awcc-led-helper`) runs with dedicated timeouts, watchdogs, monotonic deadlines, and PolicyKit actions.
   - Preserve all backend API contracts, profile recovery mechanisms, and failure fallbacks.

---

## 2. Sprint Summary (2026-10-29)

### Phase 1: Frontend Audit & Defect Remediation (Findings 1–4)
Addressed all high-impact findings from the code audit without touching backend or hardware layers:

1. **Missing Theme Foreground Color Fallback:**
   - **Files:** [`src/awcc_linux/history_chart.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/history_chart.py), [`src/awcc_linux/gauges.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/gauges.py)
   - **Fix:** Added null checks and a white fallback (`#ffffff`) when `style_context.lookup_color("window_fg_color")` returns `(False, None)` in headless, offscreen, or incomplete theme environments.
2. **Headless / Disconnected Display Resilience:**
   - **File:** [`src/awcc_linux/ui.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/ui.py)
   - **Fix:** Guarded `Gdk.Display.get_default()` with null checks during `Dashboard.__init__` and `Dashboard.close()` when attaching/detaching `Gtk.CssProvider`.
3. **NTP Clock Skew & Chart Monotonic Timing:**
   - **Files:** [`src/awcc_linux/resource_telemetry.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/resource_telemetry.py), [`src/awcc_linux/ui.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/ui.py)
   - **Fix:** Added `monotonic_at: float | None` to `DashboardSnapshot`. In `Dashboard._snapshot_ready()`, delivery delay is calculated monotonically against `time.monotonic()`, and history timestamps are strictly clamped (`target_at = max(target_at, last_sample + 0.0001)`) to avoid dropping samples during NTP adjustments.
4. **GaugeRing GSK Render Transform & Texture Caching:**
   - **File:** [`src/awcc_linux/gauges.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/gauges.py)
   - **Fix:** In `GaugeRing.do_snapshot()`, replaced repetitive Cairo CPU rasterization and texture allocation with an unrotated cached base texture (`_cached_texture`) transformed through a GSK rotation node (`snapshot.rotate(math.degrees(self.angle))`). The cache invalidates upon fraction, size, scale, foreground, or ring-color changes. Actual GPU use remains renderer-dependent.

---

### Phase 2: LED Studio Redesign (Alienware x17 R1 Authentic Aesthetics)
Redesigned the lighting preview card in [`src/awcc_linux/led_page.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/led_page.py) based on authentic Alienware x17 R1 hardware photographs:

1. **Lid Geometry & Branding:**
   - Silver/white dual-tone gradient matching the "Lunar Light" chassis finish.
   - Centered glowing Alien head logo with SVG vector rendering and drop-shadow glow.
   - Vector SVG outline of the debossed "17" graphic on the bottom-right of the lid.
2. **Rear Deck Ventilation & I/O Ports:**
   - Dark recessed chassis deck (`#0c0e14`, 720px wide, 46px high).
   - Vector SVG honeycomb hex ventilation grilles flanking both sides.
   - Rear I/O port cutouts (DC barrel jack, Thunderbolt 4 Type-C, RJ45 LAN 2.5G, HDMI 2.1, USB 3.2 Gen 1 Type-A with blue inserts, MicroSD).
3. **Stadium LED Loop & Zone Topology:**
   - Replaced numbered buttons with a clean, continuous neon light ring.
   - Zone sequence mapped clockwise according to hardware verification:
     - **Top row (left to right):** ID 18 (top-left), ID 19 (top center-left), ID 10 (top center-right), ID 11 (top-right).
     - **Right outer arc:** ID 12.
     - **Bottom row (right to left):** ID 13 (bottom-right), ID 14 (bottom center-right), ID 15 (bottom center-left), ID 16 (bottom-left).
     - **Left outer arc:** ID 17.
4. **Closed Loop Integration ("Vòng kín"):**
   - Attached ID 17 at `(column=0, row=0, width=1, height=3)` and ID 12 at `(column=5, row=0, width=1, height=3)`.
   - Both arcs span the full 46px deck height, connecting with 0 vertical gap to row 0 (y: 0..7px) and row 2 (y: 39..46px).
   - Removed horizontal stretch (`hexpand=False` on columns 0 and 5).
5. **Equal Straightened Segment Lengths:**
   - **Requirement:** All 10 segments must have equal perimeter length when unrolled/straightened out ("kéo thẳng bằng nhau").
   - **Outer zones (IDs 17 & 12):** Configured to 61px width (`set_size_request(61, 46)`, `min-width: 61px`). Each zone forms a U-cap consisting of:
     - 1 semicircular end ($R = 23$px): arc length = $\pi \times 23 \approx 72.25$px.
     - 1 straight top wing: $61 - 23 = 38$px.
     - 1 straight bottom wing: $61 - 23 = 38$px.
     - **Total straightened length:** $38 + 72.25 + 38 = 148.25$px.
   - **Central straight segments (IDs 10, 11, 13, 14, 15, 16, 18, 19):**
     - Total available width across columns 1..4 = $720 - (2 \times 61) - (5 \times 2) = 588$px.
     - Divided among 4 columns: $588 / 4 = 147$px per segment.
     - **Total straightened length:** $147$px (variance < 1% from 148.25px).
6. **Narrow Window Responsiveness:**
   - Wrapped the rear chassis deck in a horizontal `Gtk.ScrolledWindow` (`AUTOMATIC`, `NEVER`).
   - Ensures the application shrinks smoothly to 480px width without triggering horizontal overflow or failing regression tests.

---

## 3. Current Working Tree & File Status

Current read-only inspection after checkpoint `a695e9f` shows branch `main` one commit ahead of `origin/main`. The frontend implementation remains uncommitted.

### Modified Files:
| File | Changes Made |
| :--- | :--- |
| [`src/awcc_linux/gauges.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/gauges.py) | Cached base ring texture, GPU GSK node rotation, fallback theme foreground. |
| [`src/awcc_linux/history_chart.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/history_chart.py) | Null check and fallback color for missing `window_fg_color`. |
| [`src/awcc_linux/resource_telemetry.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/resource_telemetry.py) | Added `monotonic_at` field to `DashboardSnapshot`. |
| [`src/awcc_linux/ui.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/ui.py) | Monotonic delivery calculation, history timestamp clamping, Gdk.Display guards. |
| [`src/awcc_linux/led_page.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/led_page.py) | Authentic rear deck & lid redesign, SVG vents/ports, 10 equal-length closed-loop Stadium zones. |
| [`tests/test_led_page.py`](file:///home/merlin/Projects/awcc-ubuntu/tests/test_led_page.py) | Updated `STADIUM_LAYOUT` 5-tuple query assertions. |
| [`tests/test_ui_controls.py`](file:///home/merlin/Projects/awcc-ubuntu/tests/test_ui_controls.py) | Added regression tests for gauge rotation cache, theme fallback, monotonic arrival, display nulls. |
| [`TASK_LOG.md`](file:///home/merlin/Projects/awcc-ubuntu/TASK_LOG.md) | Chronological engineering audit log appended with all trial results. |

Additional tracked support changes are present in `AGENTS.md` and `plan.json`. Untracked files are `PROGRESS_REPORT.md`, this dated report, and `tools/codex-to-agy.sh`. These support files are not part of the seven-file frontend implementation diff.

---

## 4. Verification & Testing Evidence

- **Full No-Write Test Suite Command:**
  ```bash
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
  ```
- **Test Results:**
  - **Total Tests:** 576
  - **Failures:** 0
  - **Errors:** 0
  - **Execution Time:** 45.853s on the current verification run
  - **Status:** `OK` (100% passing)
- **Focused Frontend Tests:** 113/113 passed in 40.479s (`tests.test_led_page` and `tests.test_ui_controls`).
- **Diff Validation:** `git diff --check` passed.
- **Installed Desktop State (read-only):**
  - The executable currently exists and is executable at `/home/merlin/.local/share/alienware-control-center/venv/bin/alienware-control-center`.
  - This continuation did not reinstall or relaunch the application and did not revalidate any privileged helper.

---

## 5. Architectural Map for Subsequent AI Agents

```mermaid
flowchart TD
    subgraph UI_Layer ["Frontend / GTK 4 & libadwaita"]
        Dashboard["Dashboard (ui.py)"]
        Gauges["GaugeRing (gauges.py - GSK Texture Transform)"]
        Charts["HistoryPlot (history_chart.py)"]
        LEDPage["LedPage (led_page.py - 10 Equal Stadium Zones)"]
        DraftStore["LedDraftStore (led_draft.py - Local JSON v2)"]
    end

    subgraph Backend_Telemetry ["Unprivileged Telemetry"]
        HwBackend["HardwareBackend (backend.py)"]
        ResReader["ResourceReader (resource_telemetry.py)"]
        NvReader["NvidiaTelemetryReader (nvidia_telemetry.py)"]
    end

    subgraph Privileged_Layer ["Root Helpers (Polkit + Watchdogs)"]
        FanHelper["awcc-fan-helper (fan_helper.py)"]
        LedHelper["awcc-led-helper (led_helper.py - API v4)"]
    end

    Dashboard --> HwBackend
    Dashboard --> ResReader
    ResReader --> NvReader
    HwBackend --> NvReader
    Dashboard --> LEDPage
    LEDPage --> DraftStore
    Dashboard -.->|Gated / Authorized| FanHelper
    LEDPage -.->|Trial Only / Gated| LedHelper
```

### Key Reference Files for Lighting:
- [`src/awcc_linux/led_page.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/led_page.py): Interactive UI, SVG graphics, CSS generator, zone selection logic, dynamic effects engine.
- [`src/awcc_linux/led_draft.py`](file:///home/merlin/Projects/awcc-ubuntu/src/awcc_linux/led_draft.py): Local JSON serialization (v2 format, pins IDs 1, 10–19).
- [`docs/KEYBOARD_LED_PHOTO_MAPPING_2026-10-29.md`](file:///home/merlin/Projects/awcc-ubuntu/docs/KEYBOARD_LED_PHOTO_MAPPING_2026-10-29.md): Verified physical hardware trial logs for API v5 keyboard BABC zones and 136-color photo decode.
- [`docs/LED_UI_DESIGN.md`](file:///home/merlin/Projects/awcc-ubuntu/docs/LED_UI_DESIGN.md): Visual design specifications and user interactions.
- [`docs/LED_API4_SESSION_TRIAL_2026-10-29.md`](file:///home/merlin/Projects/awcc-ubuntu/docs/LED_API4_SESSION_TRIAL_2026-10-29.md): Verified physical hardware trial logs for API v4 chassis zones.

---

## 6. Sprint Update: Dynamic LED Effects & 136-Color Verification (2026-10-30)

### Phase 3: Hardware Visual Validation (BABC Keyboard 136 Colors)
- **Execution:** Ran single fixed frame `test-babc-unique-0-135-no-recovery` via API-v5 helper (`ioctl_return=64`, 16/16 ACKs, exit 0, backup `/var/backups/awcc-keyboard-led-helper.CjviPn`).
- **Visual Evidence:** Operator photograph decoded (`research/results/keyboard-led-unique-136-2026-10-30.png`, SHA-256 `5b10e795751fa6ab6c7b311ddd97144dcdeea32747f21ef1bbbd75be9c4e178d`).
- **Result:** Visually validates all 84 illuminated zones matching deterministic 136-step HSV wheel; Space confirmed unlit (no hardware LED). Summary: `research/results/keyboard-led-unique-136-2026-10-30-summary.json`.

### Phase 4: Dynamic LED Effects Menu in Frontend (`LedPage`)
Implemented dynamic lighting effects controls and real-time preview simulation engine without hardware side-effects:
1. **Dynamic Effects Controls (`Adw.PreferencesGroup`):**
   - **Mode Selector (`Adw.ComboRow`):** 6 supported effect modes:
     1. `Tĩnh (Static)` — Baseline user design.
     2. `Sóng cầu vồng (Rainbow Wave)` — Continuous chromatic wave across keyboard & Stadium.
     3. `Nhịp thở (Breathing)` — Sinusoidal luminance pulse maintaining chosen base colors.
     4. `Đảo sắc quang phổ (Spectrum Cycle)` — Synchronous 360° HSV hue rotation.
     5. `Mắt thần quét ngang (Knight Rider)` — Sweeping scanning beam with Gaussian decay falloff.
     6. `Sóng lan tỏa (Radial Ripple)` — Concentric radial wave expanding outward from center.
   - **Speed Adjustment (`Gtk.Scale`):** Continuous rate control from 0.5x to 3.0x (default 1.0x).
   - **Direction Selector (`Adw.ComboRow`):** 4 directional vectors: Left-to-Right, Right-to-Left, Clockwise, Counter-Clockwise.
   - **Simulation Switch (`Gtk.Switch`):** Immediate toggle to start/pause live preview animation.
2. **Real-Time Simulation Engine:**
   - Precomputes 2D normalized spatial coordinates for all 85 keyboard keys, 10 Stadium segments (clockwise angle $\theta$), Lid logo, and Alien head power button.
   - Renders at smooth 30 FPS (`GLib.timeout_add(33, ...)`) generating transient CSS rules via `_compute_anim_frame` and `_refresh_css(override_colors)`.
   - **Hardware Safety & Space Key Boundary:** Space key (`key-5-4`) remains strictly unlit `("#000000", 0)` across all dynamic modes, honoring physical hardware reality.
   - **Lifecycle & Resource Cleanup:** Stops timers on widget `unmap` or application `close()` and resumes on `map` only when the preview switch remains active.
3. **Verification:**
   - Worker added 5 effect regressions; independent Codex review added the missing visibility-resume regression.
   - Focused LED/UI tests passed **120/120**; the complete no-write suite passed **584/584 tests in 38.751s** with 0 failures or errors.
   - After explicit operator approval, the user-scope desktop reinstall exited 0; installed `led_page.py` and `ui.py` match source hashes. A bounded six-second no-write startup produced no error and was intentionally stopped by the test timeout. Privileged helpers were unchanged.

### Phase 5: Guarded one-frame hardware apply deployment
- Added an explicit `Gửi 1 frame` action for exactly one selected verified region:84 BABC keyboard IDs,logo ID1,or Stadium IDs10–19. Space and the unverified power-button preview have no transport.
- A running effect can be captured as one snapshot only. The30FPS GTK timer is never connected to HID;there is no loop,retry,startup/autosave write,firmware save,read-back claim,or automatic recovery.
- Root helpers validate bounded JSON,duplicate/unknown fields,complete zone order and RGB ranges before retaining all existing identity,descriptor,lock,competing-handle and deadline checks. The UI requires exact root-protected wrapper/module matches and shows a disabled reason otherwise.
- Focused LED/helper tests passed **54/54**,integrated UI tests **106/106**,and the complete no-write suite passed **588/588 in39.540s**. Agy returned no usable review text after timeout,so Codex independently reviewed the diff.
- After explicit approval,the desktop and both helper/policy sets were installed with backups `/home/merlin/.local/share/awcc-led-one-frame-backup.9NHb4e`,`/var/backups/awcc-led-helper.T8JDBi`,and `/var/backups/awcc-keyboard-led-helper.Ox6A08`. Source/installed hashes,root ownership/modes,and a bounded no-write startup smoke passed. No helper was invoked and no LED report was sent during deployment.

---

## 7. Open Items & Recommended Next Steps

1. **One-frame LED operation:**
   - Deployment is complete. The first UI click remains a distinct physical action with no color read-back or automatic restoration.
2. **Stadium Lighting Profile Persistence:**
   - Currently, lighting modifications are stored as local drafts in `~/.config/alienware-control-center/led-draft.json` (layout v2).
   - Writing user lighting palettes to physical hardware via `awcc-led-helper` remains gated until explicit user confirmation.
3. **Fan Control Safety Gate:**
   - The production fan control gate remains **CLOSED**. Any future work on fan curves or custom boost requires formal hardware verification according to [`docs/FAN_VALIDATION_2026-10-26.md`](file:///home/merlin/Projects/awcc-ubuntu/docs/FAN_VALIDATION_2026-10-26.md).
4. **Commit & Version Control:**
   - The seven frontend source/test files pass focused and full no-write validation. The wider working tree also contains project-instruction, plan, log, report, and Agy bridge changes; review that complete scope before the next commit.
