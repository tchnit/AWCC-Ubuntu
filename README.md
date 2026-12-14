# Alienware Control Center for Linux

[![CI](https://github.com/tchnit/AWCC-Ubuntu/actions/workflows/ci.yml/badge.svg)](https://github.com/tchnit/AWCC-Ubuntu/actions/workflows/ci.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3%2B-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](pyproject.toml)
[![GTK 4 / libadwaita](https://img.shields.io/badge/UI-GTK%204%20%2F%20libadwaita-4A86CF.svg)](https://gnome.pages.gitlab.gnome.org/libadwaita/)

A native GTK 4 / libadwaita control center for the **Alienware x17 R1** on Ubuntu Linux. It provides live hardware telemetry, thermal profile management, AlienFX RGB lighting control, and desktop tray/hotkey integration while keeping all privileged hardware writes isolated behind audited PolicyKit helpers.

## Screenshots

| Overview & Live Telemetry | AlienFX Lighting Studio |
| :---: | :---: |
| ![Overview & Live Telemetry](docs/assets/dashboard.png) | ![AlienFX Lighting Studio](docs/assets/alienfx.png) |

| Thermal Profiles | Fan Monitoring & BOOST |
| :---: | :---: |
| ![Thermal Profiles](docs/assets/modes.png) | ![Fan Monitoring & BOOST](docs/assets/fans.png) |

---

## Features

- **Real-Time Telemetry & History**
  - Background polling of `alienware_wmi`, `dell_smm`, NVIDIA GPU (`nvidia-smi`), Intel iGPU (`fdinfo`), CPU frequency/load, and RAM usage without blocking the UI thread.
  - Circular resource and fan RPM gauges alongside stacked 1-, 2-, or 5-minute history charts with explicit stale/missing-sensor indicators.
- **Thermal & Power Profiles**
  - Switches verified thermal profiles (`Low Power`, `Quiet`, `Balanced`, `Balanced+`, `Performance`, `Custom`) via `power-profiles-daemon` and a dedicated root profile helper.
  - Shared transaction locking, competing-controller detection (`awccd` / `i8kmon`), post-write read-back verification, and automatic rollback on failure.
- **Fan Monitoring & BOOST / Max Speed**
  - 4-channel AWCC and `dell_smm` RPM monitoring with firmware reference scaling.
  - Dedicated `BOOST / MAX SPEED` control supporting one-shot high-state requests and press-and-hold (5-minute or permanent) lock loops via a separate SMM helper.
- **AlienFX Lighting Studio**
  - Interactive visual layout for the Alienware x17 R1: 84-key Darfon BABC per-key keyboard (`0d62:babc`; physical Space key has no independent LED), Power button (`ID 0`), Alien lid logo (`ID 1`), and 10-zone rear Stadium ring (`ID 10–19`) on chassis controller `187c:0550`.
  - Unified preset and 30 FPS software animation selector (`Static`, `Rainbow Wave`, `Breathing`, `Spectrum Cycle`, `Knight Rider`, `Radial Ripple`, `Theater Chase`, `Raindrops`, `Fire Flame`, plus quick color presets) with optional real-time live streaming.
  - Autonomous 0% CPU API-v4 chassis effects (`Breathing`, `Morph`, `Spectrum`, `Pulse`, `Rainbow Wave`) written strictly to volatile RAM slot `0xFFFF`.
  - Local draft management, profile-linked lighting sync, volatile RAM HID packet hex viewer, and headless login restore (`--restore-led`).
- **Desktop Integration & Automation**
  - Native `StatusNotifierItem` system tray with Quick Switch menu, minimize-to-tray, and live top-bar CPU/GPU utilization and temperature readout (`XAyatanaLabel`).
  - Application-lifetime X11 global `Fn+F1` (`F17` / `XF86Launch8`) Performance toggle that restores the previous profile on the next press.
  - Opt-in AC ↔ Battery profile switching with battery Stealth LED blackout and automatic restoration when reconnecting AC power.
  - Sustained overheat (`≥ 90 °C`) and fan-stall (`0 RPM` under load) alerts via in-app toasts and desktop notifications.
  - Light/dark/system themes, 5 accent palettes, configurable refresh rates (`250 ms` – `5 s`), and live Vietnamese / English localization.

---

## Hardware Support & Safety Boundaries

| Model | Telemetry | Profiles & BOOST | AlienFX Lighting | Status |
| :--- | :---: | :---: | :---: | :--- |
| **Alienware x17 R1** (BIOS 1.27.0) | Verified | Verified | Verified (`0d62:babc` + `187c:0550`) | Primary target |
| Other Alienware / Dell G-Series | Read-only (best effort) | Fail-closed | Fail-closed | [Submit hardware diagnostics](https://github.com/tchnit/AWCC-Ubuntu/issues/new?template=hardware_support.yml) |

- **Target hardware:** Developed and tested on **Alienware x17 R1 (BIOS 1.27.0)** running Ubuntu. Privileged helpers validate DMI model/BIOS, USB paths, and HID report descriptors before issuing writes, and fail closed on unrecognized hardware.
- **Production manual fan control is closed by default:** Custom manual fan-write sessions remain gated behind `fan_deployment_reason()` and require a root-owned hardware verification record (`fan-control-verified.json`) that is not shipped with this repository. Unit tests and successful builds do not constitute hardware safety validation.
- **Strict privilege separation:** The GTK application always runs as a regular user. Privileged operations execute through narrow PolicyKit (`pkexec`) wrappers under `/usr/libexec/` whose ownership, permissions, and SHA-256 payload digests are verified by the client before dispatch.

---

## Requirements

- **OS:** Ubuntu Linux (24.04+ / X11 or Wayland; global `Fn+F1` grab requires X11)
- **Runtime:** Python 3.12+
- **System packages:**
  ```bash
  sudo apt install python3-gi python3-gi-cairo python3-cairo python3-venv python3-pip python3-setuptools python3-wheel gir1.2-gtk-4.0 gir1.2-adw-1
  ```
- **Optional:** `power-profiles-daemon` (for standard power-profile routing), `nvidia-smi` (for NVIDIA GPU telemetry), Ubuntu AppIndicators extension (for system tray and top-bar readout).

---

## Installation

### Run from Source (Unprivileged)

```bash
./run.sh
```

### Install Desktop Application (User Scope)

Builds an offline wheel into `~/.local/share/alienware-control-center/venv` and installs the desktop launcher, icons, and optional login LED-restore autostart entry without requiring root privileges:

```bash
./tools/install-desktop.sh
```

### Install Privileged Helpers (Optional, Root Required)

Privileged helpers are intentionally decoupled from the desktop installer. Each installer verifies target paths, creates a backup under `/var/backups/awcc-*`, and installs only its own wrapper, library modules, and PolicyKit action without issuing hardware writes:

```bash
# Thermal & power profile helper
sudo ./tools/install-helper.sh

# BOOST / Max Speed helper
sudo bash ./tools/install-max-speed-helper.sh

# AlienFX chassis & keyboard LED helpers
sudo ./tools/install-led-helper.sh
sudo ./tools/install-keyboard-led-helper.sh
```

### Read-Only Preflight Checks

Verify installed helper integrity or inspect sysfs HID lighting devices without opening any device or issuing writes:

```bash
python3 tools/check-helper.py
python3 -B tools/check-led-devices.py
```

---

## Architecture

```text
GTK 4 / libadwaita GUI (unprivileged user)
├── Telemetry Poller (background thread)
│   ├── HardwareBackend       ──► /sys/class/{hwmon,platform-profile,dmi} (alienware_wmi, dell_smm)
│   ├── ResourceReader        ──► /proc, /sys/devices/system/cpu, Intel DRM fdinfo
│   ├── NvidiaTelemetryReader ──► nvidia-smi (single-flight cached)
│   └── PowerSourceMonitor    ──► /sys/class/power_supply
├── Desktop Integrations
│   ├── TrayIndicator         ──► Gio.DBus StatusNotifierItem + dbusmenu + XAyatanaLabel
│   ├── GlobalShortcut        ──► X11 passive key grab (libxcb)
│   └── AnomalyMonitor        ──► Sustained thermal & fan-stall detector
└── Privileged Clients (pkexec + SHA-256 payload verification)
    ├── ProfileClient         ──► /usr/libexec/awcc-profile-helper
    ├── MaxSpeedClient        ──► /usr/libexec/awcc-max-speed-helper
    ├── LedControlClient      ──► /usr/libexec/awcc-led-helper & awcc-keyboard-led-helper
    └── FanClient (gated)     ──► /usr/libexec/awcc-fan-helper (production gate closed)
```

---

## Development & Testing

Run the complete no-write unit and GTK regression test suite (uses fake sysfs trees and mocked transports; performs zero hardware writes):

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
```

> **Note:** UI tests require a graphical display (`DISPLAY` or `WAYLAND_DISPLAY`; headless environments can wrap the command with `xvfb-run -a`).

---

## Project Structure

```text
.
├── src/awcc_linux/   # GTK 4 UI, telemetry readers, automation, tray, and helper modules
├── data/             # Desktop entries, helper wrappers, and PolicyKit action/rule files
├── tools/            # Offline desktop/helper installers and read-only diagnostic scripts
├── tests/            # No-write unit, protocol, packaging, and GTK UI regression tests
├── docs/             # Architecture notes, roadmap, and dated hardware investigation reports
├── research/         # Offline protocol references, kernel driver patches, and trial runners
├── PROJECT_STATUS.md # Current operational status and open work
└── TASK_LOG.md       # Chronological validation and deployment log
```

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Contributing Guide](CONTRIBUTING.md)
- [Project Status](PROJECT_STATUS.md)
- [Roadmap & Historical Reports](docs/ROADMAP.md)
- [Task Log](TASK_LOG.md)

---

## License

Licensed under the **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). See [LICENSE](LICENSE) for full terms. Third-party kernel sources under `research/` retain their original SPDX identifiers and copyrights.
