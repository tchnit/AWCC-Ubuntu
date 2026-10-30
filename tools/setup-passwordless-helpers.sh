#!/usr/bin/env bash
# Grant passwordless authorization for active local desktop session to control AWCC LEDs & profiles.
# Strictly preserves the closed production fan-control safety gate.
set -euo pipefail

[[ ${EUID} -eq 0 ]] || { echo "Lệnh này yêu cầu quyền root (vui lòng chạy: sudo $0)." >&2; exit 77; }

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
LIB_DIR="/usr/lib/alienware-control-center/awcc_linux"
ACTIONS_DIR="/usr/share/polkit-1/actions"

# Validate directories
for d in "/usr/libexec" "/usr/lib/alienware-control-center" "$LIB_DIR" "$ACTIONS_DIR"; do
    if [[ ! -d "$d" ]]; then
        echo "Lỗi: Thư mục hệ thống không tồn tại: $d" >&2
        exit 1
    fi
done

BACKUP_DIR="$(mktemp -d /var/backups/awcc-passwordless-setup.XXXXXX)"
echo "Sao lưu cấu hình hiện tại vào: $BACKUP_DIR"

policies=(
    "io.github.awcclinux.LedControl.policy"
    "io.github.awcclinux.KeyboardLedTrial.policy"
    "io.github.awcclinux.ControlCenter.policy"
)

for p in "${policies[@]}"; do
    if [[ -f "$ACTIONS_DIR/$p" ]]; then
        cp -a "$ACTIONS_DIR/$p" "$BACKUP_DIR/$p"
    fi
done

# Install policy files
for p in "${policies[@]}"; do
    install -m 0644 "$PROJECT_DIR/data/$p" "$ACTIONS_DIR/$p"
done

# Synchronize latest helper scripts into root library to guarantee 0 hash mismatch
install -m 0644 "$PROJECT_DIR/src/awcc_linux/led_helper.py" "$LIB_DIR/led_helper.py"
install -m 0644 "$PROJECT_DIR/src/awcc_linux/led_effects.py" "$LIB_DIR/led_effects.py"
install -m 0755 "$PROJECT_DIR/data/awcc-led-helper" "/usr/libexec/awcc-led-helper"

echo "----------------------------------------------------------------"
echo "THÀNH CÔNG: Đã cấu hình xác thực tự động (passwordless) cho phiên làm việc hiện tại."
echo "- Điều khiển đèn LED Bàn phím & Khung máy: Không còn hỏi mật khẩu."
echo "- Chuyển đổi Profile nhiệt/năng lượng: Không còn hỏi mật khẩu."
echo "- Cổng an toàn quạt sản xuất (FanControl) giữ nguyên khóa bảo vệ."
echo "Sao lưu hoàn tác lưu tại: $BACKUP_DIR"
echo "----------------------------------------------------------------"
