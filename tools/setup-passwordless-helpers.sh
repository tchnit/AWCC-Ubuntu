#!/usr/bin/env bash
# Grant passwordless authorization for active local desktop session to control AWCC LEDs & profiles.
# Strictly preserves the closed production fan-control safety gate.
set -euo pipefail

[[ ${EUID} -eq 0 ]] || { echo "Lệnh này yêu cầu quyền root (vui lòng chạy: sudo $0)." >&2; exit 77; }

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

bash "$PROJECT_DIR/tools/install-helper.sh"
bash "$PROJECT_DIR/tools/install-led-helper.sh"
bash "$PROJECT_DIR/tools/install-keyboard-led-helper.sh"

echo "----------------------------------------------------------------"
echo "THÀNH CÔNG: Đã cài đặt và đồng bộ toàn bộ helper + PolicyKit."
echo "- Điều khiển đèn LED Bàn phím & Khung máy: Không còn hỏi mật khẩu."
echo "- Chuyển đổi Profile nhiệt/năng lượng: Không còn hỏi mật khẩu."
echo "- Cổng an toàn quạt sản xuất (FanControl) giữ nguyên khóa bảo vệ."
echo "----------------------------------------------------------------"
