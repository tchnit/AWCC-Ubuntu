from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .presets import PRESETS_BY_KEY


LANGUAGE_OPTIONS = (("vi", "Tiếng Việt"), ("en", "English"))
REFRESH_OPTIONS = (.25, .5, 1, 2, 5)
HISTORY_OPTIONS = (15, 30, 60, 120, 300)
THEME_OPTIONS = (("system", "Theo hệ thống"), ("light", "Sáng"), ("dark", "Tối"))
ACCENT_OPTIONS = (
    ("violet", "Tím", "#6253b3", "#8d8bff"),
    ("blue", "Xanh dương", "#1c71d8", "#62a0ea"),
    ("green", "Xanh lá", "#1b8553", "#57e389"),
    ("orange", "Cam", "#c64600", "#ffad66"),
    ("red", "Đỏ", "#a51d2d", "#f66151"),
)


@dataclass(frozen=True, slots=True)
class AppSettings:
    preferred_preset: str = "auto"
    refresh_seconds: float = 2
    accent_color: str = "violet"
    theme: str = "system"
    animate_fans: bool = True
    history_seconds: int = 60
    sync_profile_lighting: bool = False
    language: str = "vi"

    def normalized(self) -> AppSettings:
        preset = (
            self.preferred_preset
            if isinstance(self.preferred_preset, str) and self.preferred_preset in PRESETS_BY_KEY
            else "auto"
        )
        refresh = self.refresh_seconds if type(self.refresh_seconds) in (int, float) and self.refresh_seconds in REFRESH_OPTIONS else 2
        accent = self.accent_color if self.accent_color in tuple(item[0] for item in ACCENT_OPTIONS) else "violet"
        theme = self.theme if self.theme in tuple(item[0] for item in THEME_OPTIONS) else "system"
        animate = self.animate_fans if type(self.animate_fans) is bool else True
        history = self.history_seconds if type(self.history_seconds) is int and self.history_seconds in HISTORY_OPTIONS else 60
        sync_lighting = self.sync_profile_lighting if type(self.sync_profile_lighting) is bool else False
        language = (
            self.language
            if isinstance(self.language, str) and self.language in tuple(item[0] for item in LANGUAGE_OPTIONS)
            else "vi"
        )
        return AppSettings(preset, refresh, accent, theme, animate, history, sync_lighting, language)


def default_settings_path() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME")
    root = Path(config_home) if config_home else Path.home() / ".config"
    return root / "alienware-control-center" / "settings.json"


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_settings_path()

    def load(self) -> AppSettings:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                return AppSettings()
            settings = AppSettings(**{key: value for key, value in payload.items()
                                      if key in AppSettings.__dataclass_fields__})
        except (OSError, ValueError, TypeError, OverflowError):
            return AppSettings()
        return settings.normalized()

    def save(self, settings: AppSettings) -> None:
        normalized = settings.normalized()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(asdict(normalized), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.chmod(0o600)
        temporary.replace(self.path)
