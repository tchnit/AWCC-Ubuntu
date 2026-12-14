# Contributing to Alienware Control Center for Linux

Contributions are welcome — from bug fixes, UI refinements, and translations to read-only hardware diagnostics for additional Alienware and Dell G-Series models.

## Development Setup

Install the GTK 4 / libadwaita system dependencies on Ubuntu:

```bash
sudo apt install python3-gi python3-gi-cairo python3-cairo python3-venv gir1.2-gtk-4.0 gir1.2-adw-1
```

Launch the app from source without elevated privileges:

```bash
./run.sh
```

## Running Tests

Always run the complete no-write test suite before opening a pull request:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
```

In headless environments, wrap the command with `xvfb-run -a dbus-run-session --`.

## Hardware Safety Rules

This project controls real laptop firmware interfaces (WMI, SMM, USB HID). All contributions must follow these boundaries:

- **No hardware writes in tests or previews:** Unit tests, UI tests, and live previews must never write to sysfs, HID devices, or SMM interfaces.
- **Keep privilege separation intact:** The GTK application runs unprivileged. Any privileged write must go through an audited PolicyKit helper with strict input, model, and device validation.
- **Production manual fan control stays gated:** Do not bypass `fan_deployment_reason()` or commit a `fan-control-verified.json` record. Unit tests and build checks do not constitute hardware safety validation.
- **Fail closed on unknown hardware:** Helpers must refuse writes when DMI model/BIOS, USB paths, or HID descriptors do not match a verified device.

## Adding Support for Another Laptop Model

If you own another Alienware or Dell G-Series laptop, start by opening a **Hardware Support Request** issue with read-only output from:

```bash
cat /sys/class/dmi/id/product_name /sys/class/dmi/id/bios_version
cat /sys/firmware/acpi/platform_profile_choices 2>/dev/null || echo "none"
grep -H . /sys/class/hwmon/hwmon*/name 2>/dev/null
python3 -B tools/check-led-devices.py
```

## Translations

UI strings live in `src/awcc_linux/i18n.py` (currently English and Vietnamese). Keep both languages in sync when adding or modifying user-facing text.

## Pull Request Checklist

- Keep changes focused and small.
- Add regression tests for behavioral or UI changes.
- Verify `git diff --check` is clean and the full no-write test suite passes.
- Preserve GPL-3.0-or-later license headers and existing safety guards.
