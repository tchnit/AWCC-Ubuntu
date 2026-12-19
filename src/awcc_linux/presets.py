from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Preset:
    key: str
    label: str
    description: str
    profile: str | None


PRESETS = (
    Preset(
        "low-power",
        "Tiết kiệm",
        "Tiết kiệm pin, giảm điện năng và giữ máy mát mẻ.",
        "low-power",
    ),
    Preset(
        "quiet",
        "Yên tĩnh",
        "Ưu tiên máy chạy êm khi làm việc nhẹ.",
        "quiet",
    ),
    Preset(
        "balanced",
        "Balanced",
        "Dùng hằng ngày, cân bằng hiệu năng và tiếng quạt.",
        "balanced",
    ),
    Preset(
        "performance",
        "Performance",
        "Ưu tiên hiệu năng cho công việc nặng.",
        "performance",
    ),
    Preset(
        "auto",
        "Auto",
        "Giữ lựa chọn hiện tại của hệ thống.",
        None,
    ),
)

PRESETS_BY_KEY = {preset.key: preset for preset in PRESETS}
