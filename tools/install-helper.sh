#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run this installer as root." >&2
  exit 77
fi

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
LIB_DIR=/usr/lib/alienware-control-center
WRAPPER=/usr/libexec/awcc-profile-helper
POLICY=/usr/share/polkit-1/actions/io.github.awcclinux.ControlCenter.policy

sources=()
for module in __init__ discovery profile_policy profile_control profile_helper profile_recovery backend models; do
  sources+=("$PROJECT_DIR/src/awcc_linux/$module.py")
done
targets=()
for source in "${sources[@]}"; do
  targets+=("$LIB_DIR/awcc_linux/${source##*/}")
done
targets+=("$WRAPPER" "$POLICY")

BACKUP_DIR="$(mktemp -d /var/backups/awcc-helper.XXXXXX)"
if [[ -d "$LIB_DIR" ]]; then
  cp -a -- "$LIB_DIR" "$BACKUP_DIR/library"
fi
if [[ -f "$WRAPPER" ]]; then
  cp -a -- "$WRAPPER" "$BACKUP_DIR/awcc-profile-helper"
fi
if [[ -f "$POLICY" ]]; then
  cp -a -- "$POLICY" "$BACKUP_DIR/policy"
fi
printf '%s\n' "${targets[@]}" > "$BACKUP_DIR/targets.txt"
for i in "${!targets[@]}"; do
  target="${targets[$i]}"
  [[ ! -L "$target" ]] || { echo "Symlink target rejected: $target" >&2; exit 1; }
  if [[ -e "$target" ]]; then
    [[ -f "$target" ]] || { echo "Non-file target rejected: $target" >&2; exit 1; }
    cp -a -- "$target" "$BACKUP_DIR/$i.previous"
  fi
done
echo "Previous helper backup: $BACKUP_DIR"

rollback() {
  local result=0
  for i in "${!targets[@]}"; do
    if [[ -f "$BACKUP_DIR/$i.previous" ]]; then
      cp -a -- "$BACKUP_DIR/$i.previous" "${targets[$i]}" || result=1
    elif [[ -e "${targets[$i]}" || -L "${targets[$i]}" ]]; then
      unlink -- "${targets[$i]}" || result=1
    fi
  done
  if (( result )); then
    echo "Rollback incomplete; restore files from $BACKUP_DIR before using helpers." >&2
  else
    echo "Installation failed; previous files restored from $BACKUP_DIR." >&2
  fi
}
trap 'exit 1' HUP INT TERM
trap 'status=$?; if (( status != 0 )); then rollback; fi' EXIT

# Install a coherent payload while desktop applications are closed. This
# command only installs files; it never invokes the profile setter.
install -d -m 0755 "$LIB_DIR/awcc_linux" /usr/libexec /usr/share/polkit-1/actions
install -m 0644 "${sources[@]}" "$LIB_DIR/awcc_linux/"
install -m 0755 "$PROJECT_DIR/data/awcc-profile-helper" "$WRAPPER"
install -m 0644 \
  "$PROJECT_DIR/data/io.github.awcclinux.ControlCenter.policy" \
  "$POLICY"

PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B "$PROJECT_DIR/tools/check-helper.py"
trap - EXIT HUP INT TERM
echo "Installed the profile helper and PolicyKit action."
