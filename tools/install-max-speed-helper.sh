#!/usr/bin/env bash
# Installs ONLY the new one-shot helper; never invokes it or touches fan gates.
set -euo pipefail
if [[ ${EUID} -ne 0 ]]; then
  echo "Run as root only after separate installation approval." >&2
  exit 77
fi
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
LIB_DIR=/usr/lib/alienware-control-center/awcc_linux
/usr/bin/python3 -I -B -c '
from pathlib import Path
import stat
directories = ("/usr/libexec", "/usr/lib/alienware-control-center", "/usr/lib/alienware-control-center/awcc_linux", "/usr/share/polkit-1/actions")
files = ("/usr/lib/alienware-control-center/awcc_linux/__init__.py", "/usr/lib/alienware-control-center/awcc_linux/profile_recovery.py")
for name in (*directories, *files):
    meta = Path(name).lstat()
    correct = stat.S_ISDIR(meta.st_mode) if name in directories else stat.S_ISREG(meta.st_mode)
    if not correct or meta.st_uid != 0 or meta.st_mode & 0o022:
        raise SystemExit("Unsafe helper dependency or directory: " + name)
'
cmp "$PROJECT_DIR/src/awcc_linux/profile_recovery.py" "$LIB_DIR/profile_recovery.py"
cmp "$PROJECT_DIR/src/awcc_linux/__init__.py" "$LIB_DIR/__init__.py"
BACKUP_DIR="$(mktemp -d /var/backups/awcc-max-speed.XXXXXX)"
for path in "$LIB_DIR/max_speed.py" /usr/libexec/awcc-max-speed-helper /usr/share/polkit-1/actions/io.github.awcclinux.MaxSpeed.policy; do
  if [[ -f "$path" ]]; then
    cp -a -- "$path" "$BACKUP_DIR/"
  fi
done
echo "Backup: $BACKUP_DIR (empty means this is the first installation)"
install -m 0644 "$PROJECT_DIR/src/awcc_linux/max_speed.py" "$LIB_DIR/max_speed.py"
install -m 0755 "$PROJECT_DIR/data/awcc-max-speed-helper" /usr/libexec/awcc-max-speed-helper
install -m 0644 "$PROJECT_DIR/data/io.github.awcclinux.MaxSpeed.policy" /usr/share/polkit-1/actions/io.github.awcclinux.MaxSpeed.policy
echo "Installed Max Speed one-shot helper. No hardware command, driver, service or production record changed."
