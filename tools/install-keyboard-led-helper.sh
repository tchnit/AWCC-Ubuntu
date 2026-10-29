#!/usr/bin/env bash
# Separate opt-in installation only; never invokes a keyboard LED command.
set -euo pipefail
[[ ${EUID} -eq 0 ]] || { echo "Root required after explicit installation approval." >&2; exit 77; }
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
LIB_DIR=/usr/lib/alienware-control-center/awcc_linux
/usr/bin/python3 -I -B -c '
from pathlib import Path
import stat
for name in ("/usr/libexec", "/usr/lib/alienware-control-center", "/usr/lib/alienware-control-center/awcc_linux", "/usr/share/polkit-1/actions"):
    meta = Path(name).lstat()
    if not stat.S_ISDIR(meta.st_mode) or meta.st_uid != 0 or meta.st_mode & 0o022:
        raise SystemExit("Unsafe installation directory: " + name)
p = Path("/usr/lib/alienware-control-center/awcc_linux/__init__.py")
m = p.lstat()
if not stat.S_ISREG(m.st_mode) or m.st_uid != 0 or m.st_mode & 0o022:
    raise SystemExit("Unsafe installed package initializer")
'
targets=("$LIB_DIR/keyboard_led_helper.py" /usr/libexec/awcc-keyboard-led-helper /usr/share/polkit-1/actions/io.github.awcclinux.KeyboardLedTrial.policy)
sources=("$PROJECT_DIR/src/awcc_linux/keyboard_led_helper.py" "$PROJECT_DIR/data/awcc-keyboard-led-helper" "$PROJECT_DIR/data/io.github.awcclinux.KeyboardLedTrial.policy")
modes=(0644 0755 0644)
BACKUP_DIR="$(mktemp -d /var/backups/awcc-keyboard-led-helper.XXXXXX)"
for i in "${!targets[@]}"; do
  target="${targets[$i]}"
  [[ ! -L "$target" ]] || { echo "Symlink target rejected: $target" >&2; exit 1; }
  if [[ -e "$target" ]]; then
    [[ -f "$target" ]] || exit 1
    cp -a -- "$target" "$BACKUP_DIR/$i.previous"
  else
    touch "$BACKUP_DIR/$i.absent"
  fi
done
rollback() {
  for i in "${!targets[@]}"; do
    if [[ -f "$BACKUP_DIR/$i.previous" ]]; then
      cp -a -- "$BACKUP_DIR/$i.previous" "${targets[$i]}"
    else
      [[ ! -e "${targets[$i]}" ]] || unlink -- "${targets[$i]}"
    fi
  done
}
trap rollback ERR
for i in "${!targets[@]}"; do
  install -m "${modes[$i]}" "${sources[$i]}" "${targets[$i]}"
done
trap - ERR
echo "Backup: $BACKUP_DIR"
echo "Installed the fixed BABC photo-trial helper only; no keyboard write, driver, udev or password-free rule change."
