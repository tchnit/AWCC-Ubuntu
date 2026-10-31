"""Presentation states only: this module never grants hardware capabilities."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ControlStatus:
    kind: str
    label: str
    detail: str
    enabled: bool
    selected: bool = False


def control_status(
    *,
    selected: bool = False,
    busy: bool = False,
    block_reason: str | None = None,
    available: bool = True,
    preview: bool = False,
    detail: str = "",
    selected_label: str = "Đang chọn",
    lang: str = "vi",
) -> ControlStatus:
    is_vi = lang == "vi"
    if busy:
        label = "Đang chuyển profile" if is_vi else "Switching profile"
        busy_detail = (
            "Máy có thể khựng khi đổi profile. Đợi xác minh hoặc phục hồi hoàn tất; không gửi thêm lệnh."
            if is_vi
            else "System may stutter during profile change. Wait for verification or recovery; do not send more commands."
        )
        return ControlStatus("busy", label, busy_detail, False, selected)
    if selected:
        selected_detail = (
            ("Chỉ xem trước; chưa áp dụng tốc độ quạt." if is_vi else "Preview only; fan speed not applied.")
            if preview
            else ("Bấm lại không gửi lệnh phần cứng." if is_vi else "Clicking again does not send hardware commands.")
        )
        return ControlStatus("selected", selected_label, selected_detail, True, True)
    if block_reason:
        blocked_label = "Bị khóa" if is_vi else "Blocked"
        return ControlStatus("blocked", blocked_label, block_reason, False)
    if not available:
        unavail_label = "Chưa sẵn sàng" if is_vi else "Unavailable"
        default_detail = (
            "Không có power-profiles-daemon hoặc privileged helper hợp lệ."
            if is_vi
            else "No valid power-profiles-daemon or privileged helper."
        )
        return ControlStatus("unavailable", unavail_label, detail or default_detail, False)
    if preview:
        preview_label = "Chỉ xem trước" if is_vi else "Preview"
        preview_detail = (
            "Chọn cấu hình; không thay đổi tốc độ quạt."
            if is_vi
            else "Select configuration; fan speed will not change."
        )
        return ControlStatus("preview", preview_label, preview_detail, True)
    ready_label = "Có thể chọn" if is_vi else "Available"
    return ControlStatus("ready", ready_label, detail, True)
