#!/usr/bin/env bash
# Install only the unprivileged GTK application for the current desktop user.
# This deliberately does not install/update the privileged profile helper,
# PolicyKit files, kernel modules, drivers, services, or fan configuration.
set -euo pipefail

if [[ ${EUID} -eq 0 ]]; then
  echo "Run this installer as the desktop user, not root." >&2
  exit 77
fi

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
DATA_HOME="${XDG_DATA_HOME:-${HOME}/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"
APPLICATIONS_DIR="${DATA_HOME}/applications"
AUTOSTART_DIR="${CONFIG_HOME}/autostart"
ICONS_DIR="${DATA_HOME}/icons/hicolor/scalable/apps"
INSTALL_ROOT="${DATA_HOME}/alienware-control-center"
VENV_DIR="${INSTALL_ROOT}/venv"
BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/awcc-wheel.XXXXXX")"
STAGE_DIR="${BUILD_DIR}/source"
WHEEL_DIR="${BUILD_DIR}/wheels"
DESKTOP_FILE="${APPLICATIONS_DIR}/io.github.awcclinux.ControlCenter.desktop"
AUTOSTART_FILE="${AUTOSTART_DIR}/io.github.awcclinux.ControlCenter-restore-led.desktop"
LAUNCHER="${VENV_DIR}/bin/alienware-control-center"

cleanup() {
  rm -rf -- "${BUILD_DIR}"
}
trap cleanup EXIT

"${PYTHON_BIN}" -c '
import gi
import cairo
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
'
# Ubuntu marks its interpreter as externally managed. A dedicated user-data
# venv preserves the distro interpreter and inherits only GTK/libadwaita GI
# bindings from the system packages. Stage only current package sources into a
# clean temp directory so stale workspace build/ or *.egg-info artifacts cannot
# leak into the wheel and the source tree is not mutated. The wheel is built
# and installed locally; --no-index guarantees no package-index access.
install -d -m 0755 "${STAGE_DIR}/src" "${WHEEL_DIR}"
cp "${PROJECT_DIR}/pyproject.toml" "${PROJECT_DIR}/README.md" "${STAGE_DIR}/"
if [[ -f "${PROJECT_DIR}/LICENSE" ]]; then
  cp "${PROJECT_DIR}/LICENSE" "${STAGE_DIR}/"
fi
cp -R "${PROJECT_DIR}/src/awcc_linux" "${STAGE_DIR}/src/awcc_linux"
find "${STAGE_DIR}/src" -type d -name '__pycache__' -prune -exec rm -rf -- {} +
find "${STAGE_DIR}/src" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete

"${PYTHON_BIN}" -m pip wheel \
  --no-deps --no-build-isolation --wheel-dir "${WHEEL_DIR}" "${STAGE_DIR}"
"${PYTHON_BIN}" -m venv --system-site-packages "${VENV_DIR}"
"${VENV_DIR}/bin/pip" install \
  --no-index --no-deps --force-reinstall "${WHEEL_DIR}"/*.whl

install -d -m 0755 "${APPLICATIONS_DIR}" "${AUTOSTART_DIR}" "${ICONS_DIR}" "${INSTALL_ROOT}"
install -m 0644 \
  "${PROJECT_DIR}/src/awcc_linux/icons/hicolor/scalable/apps/io.github.awcclinux.ControlCenter.svg" \
  "${ICONS_DIR}/io.github.awcclinux.ControlCenter.svg"
install -m 0644 \
  "${PROJECT_DIR}/src/awcc_linux/icons/hicolor/scalable/apps/alienware-emblem-symbolic.svg" \
  "${ICONS_DIR}/alienware-emblem-symbolic.svg"
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f "${DATA_HOME}/icons/hicolor" || true
fi
while IFS= read -r line; do
  if [[ "${line}" == Exec=* ]]; then
    printf 'Exec="%s"\n' "${LAUNCHER}"
  else
    printf '%s\n' "${line}"
  fi
done < "${PROJECT_DIR}/data/io.github.awcclinux.ControlCenter.desktop" > "${DESKTOP_FILE}"
chmod 0644 "${DESKTOP_FILE}"

cat > "${AUTOSTART_FILE}" <<EOF
[Desktop Entry]
Type=Application
Name=Alienware Control Center LED Restore
Comment=Replay saved volatile AlienFX colors and effects on login
Exec="${LAUNCHER}" --restore-led
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=2
EOF
chmod 0644 "${AUTOSTART_FILE}"

echo "Installed Alienware Control Center for ${USER}."
echo "Desktop entry: ${DESKTOP_FILE}"
echo "Autostart LED restore: ${AUTOSTART_FILE}"
echo "Launcher: ${LAUNCHER}"
echo "The privileged helper is intentionally unchanged."
