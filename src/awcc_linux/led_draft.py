"""One local, versioned lighting draft. Never contains hardware addresses."""
from __future__ import annotations

import json
import fcntl
import os
from pathlib import Path
import re
import tempfile

from .settings import default_settings_path

LAYOUT = "x17r1-us85-preview-v2"
MAX_BYTES = 65536

# Photo-verified on this 0d62:babc keyboard. Space has no independent LED.
BABC_KEY_IDS = (
    tuple(range(16)),
    (*range(20, 33), 34, 19),
    (40, *range(42, 54), 55, 16),
    (60, *range(62, 73), 74, 18),
    (80, *range(83, 93), 94, 114, 17),
    (100, 101, 103, 104, None, 111, 109, 112, 133, 134, 135),
)

HW_ZONE_KEYS = ("lid", "power", "stadium")
APPLIED_REGIONS = ("keyboard", "power", "lid", "stadium")
CHASSIS_EFFECT_TYPES = ("morph", "breathing", "spectrum", "pulse", "rainbow")
CHASSIS_ZONE_KEYS = {
    "power": 0,
    "lid": 1,
    "stadium": "stadium",
}


def default_hw_zone_configs() -> dict[str, dict]:
    """Return a fresh copy of per-zone hardware effect UI defaults."""
    return {
        zone: {"effect": 0, "tempo": 0, "color_b": "#00E5D0"}
        for zone in HW_ZONE_KEYS
    }


def _validate_zone_color(value, error_msg: str) -> tuple[str, int]:
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or not isinstance(value[0], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value[0])
            or type(value[1]) is not int or not 0 <= value[1] <= 100):
        raise ValueError(error_msg)
    return value[0].upper(), value[1]


def _atomic_write_json(path: Path, payload: dict, prefix: str, size_error: str) -> None:
    data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError(size_error)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=prefix, dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class DraftRecord:
    def __init__(self, name: str, colors: dict, effect: int = 0, speed: float = 1.0, direction: int = 0):
        self.name = name
        self.colors = colors
        self.effect = effect
        self.speed = speed
        self.direction = direction

    def __iter__(self):
        return iter((self.name, self.colors))

    def __getitem__(self, index):
        return (self.name, self.colors)[index]

    def __len__(self):
        return 2

    def __eq__(self, other):
        if isinstance(other, tuple) and len(other) == 2:
            return (self.name, self.colors) == other
        if isinstance(other, DraftRecord):
            return (self.name, self.colors, self.effect, self.speed, self.direction) == (
                other.name, other.colors, other.effect, other.speed, other.direction)
        return False

    def __repr__(self):
        return f"DraftRecord(name={self.name!r}, colors={self.colors!r}, effect={self.effect}, speed={self.speed}, direction={self.direction})"


def validate_draft(payload, zone_ids):
    if (not isinstance(payload, dict) or type(payload.get("version")) is not int
            or payload["version"] != 1 or payload.get("layout") != LAYOUT):
        raise ValueError("Định dạng hoặc bố cục bản nháp không tương thích.")
    name = payload.get("name")
    if (not isinstance(name, str) or not 1 <= len(name.strip()) <= 48
            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
        raise ValueError("Tên bản nháp phải có 1–48 ký tự, không chứa ký tự điều khiển.")
    zones = payload.get("zones")
    if not isinstance(zones, dict) or set(zones) != set(zone_ids):
        raise ValueError("Danh sách vùng của bản nháp không khớp preview hiện tại.")
    colors = {}
    for key, value in zones.items():
        colors[key] = _validate_zone_color(value, "Bản nháp có màu hoặc độ sáng không hợp lệ.")

    effect = payload.get("effect", 0)
    if type(effect) is not int or not 0 <= effect <= 8:
        raise ValueError("Chế độ hiệu ứng trong bản nháp không hợp lệ.")

    speed = payload.get("speed", 1.0)
    if not isinstance(speed, (int, float)) or isinstance(speed, bool) or not 0.5 <= speed <= 3.0:
        raise ValueError("Tốc độ hiệu ứng trong bản nháp không hợp lệ.")

    direction = payload.get("direction", 0)
    if type(direction) is not int or not 0 <= direction <= 3:
        raise ValueError("Hướng hiệu ứng trong bản nháp không hợp lệ.")

    return DraftRecord(name.strip(), colors, effect, float(speed), direction)


class LedDraftStore:
    def __init__(self, path: Path | None = None):
        self.path = path if path is not None else default_settings_path().with_name("led-draft.json")

    def load(self, zone_ids):
        with self.path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Bản nháp vượt giới hạn 64 KiB.")
        try:
            return validate_draft(json.loads(data), zone_ids)
        except RecursionError as exc:
            raise ValueError("Cấu trúc bản nháp lồng quá sâu.") from exc

    def save(self, name, colors, effect=0, speed=1.0, direction=0):
        payload = dict(version=1, layout=LAYOUT, name=name, zones=colors,
                       effect=effect, speed=speed, direction=direction)
        record = validate_draft(payload, colors)
        payload.update(name=record.name, zones=record.colors,
                       effect=record.effect, speed=record.speed, direction=record.direction)
        _atomic_write_json(self.path, payload, ".led-draft-", "Bản nháp vượt giới hạn 64 KiB.")


def _validate_rgb_triple(value, field_name: str) -> list[int]:
    if (not isinstance(value, (list, tuple)) or len(value) != 3
            or any(type(channel) is not int or not 0 <= channel <= 255 for channel in value)):
        raise ValueError(f"Màu RGB không hợp lệ trong {field_name}.")
    return list(value)


def _validate_hw_zone_configs(raw) -> dict[str, dict]:
    configs = default_hw_zone_configs()
    if raw is None:
        return configs
    if not isinstance(raw, dict):
        raise ValueError("Cấu hình hiệu ứng vùng không hợp lệ.")
    for key, cfg in raw.items():
        if key not in HW_ZONE_KEYS or not isinstance(cfg, dict):
            raise ValueError("Vùng hiệu ứng không hợp lệ trong cấu hình đã lưu.")
        effect = cfg.get("effect", 0)
        tempo = cfg.get("tempo", 0)
        color_b = cfg.get("color_b", "#00E5D0")
        if type(effect) is not int or not 0 <= effect <= 4:
            raise ValueError("Chỉ số hiệu ứng vùng không hợp lệ.")
        if type(tempo) is not int or not 0 <= tempo <= 2:
            raise ValueError("Tốc độ hiệu ứng vùng không hợp lệ.")
        if not isinstance(color_b, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color_b):
            raise ValueError("Màu B không hợp lệ trong cấu hình vùng.")
        configs[key] = {"effect": effect, "tempo": tempo, "color_b": color_b.upper()}
    return configs


def _validate_chassis_effects(raw) -> dict[str, dict]:
    effects: dict[str, dict] = {}
    if raw is None:
        return effects
    if not isinstance(raw, dict):
        raise ValueError("Danh sách hiệu ứng khung máy không hợp lệ.")
    valid_zones = {0, 1, "stadium", *range(10, 20)}
    for region_key, spec in raw.items():
        if region_key not in HW_ZONE_KEYS or not isinstance(spec, dict):
            raise ValueError("Khóa vùng hiệu ứng khung máy không hợp lệ.")
        zone = spec.get("zone", CHASSIS_ZONE_KEYS[region_key])
        if (zone not in valid_zones) or isinstance(zone, bool):
            raise ValueError("Mã vùng hiệu ứng phần cứng không hợp lệ.")
        effect = spec.get("effect")
        if effect not in CHASSIS_EFFECT_TYPES:
            raise ValueError("Loại hiệu ứng phần cứng không hợp lệ.")
        tempo = spec.get("tempo", 100)
        if type(tempo) is not int or not 1 <= tempo <= 255:
            raise ValueError("Nhịp hiệu ứng phần cứng không hợp lệ.")
        color = _validate_rgb_triple(spec.get("color"), f"chassis_effects.{region_key}.color")
        color_b = _validate_rgb_triple(spec.get("color_b", [0, 0, 255]), f"chassis_effects.{region_key}.color_b")
        effects[region_key] = {
            "zone": zone,
            "effect": effect,
            "color": color,
            "color_b": color_b,
            "tempo": tempo,
        }
    return effects


def validate_applied_state(payload, zone_ids=None) -> dict:
    """Validate and normalize persisted last-applied LED hardware state."""
    if (not isinstance(payload, dict) or type(payload.get("version")) is not int
            or payload["version"] not in (1, 2) or payload.get("layout") != LAYOUT):
        raise ValueError("Định dạng trạng thái LED đã lưu không tương thích.")
    restore_on_boot = payload.get("restore_on_boot", True)
    if type(restore_on_boot) is not bool:
        raise ValueError("Cờ khôi phục khi khởi động không hợp lệ.")
    regions = payload.get("applied_regions") if payload["version"] == 2 else []
    if (type(regions) is not list or any(type(region) is not str or region not in APPLIED_REGIONS for region in regions)
            or len(set(regions)) != len(regions)):
        raise ValueError("Danh sách vùng LED đã áp dụng không hợp lệ.")
    zones = payload.get("zones")
    if not isinstance(zones, dict) or not zones:
        raise ValueError("Danh sách màu vùng LED đã lưu không hợp lệ.")
    if zone_ids is not None and set(zones) != set(zone_ids):
        raise ValueError("Danh sách vùng LED đã lưu không khớp preview hiện tại.")
    normalized_zones: dict[str, tuple[str, int]] = {}
    for key, value in zones.items():
        if not isinstance(key, str) or not key:
            raise ValueError("Tên vùng LED đã lưu không hợp lệ.")
        normalized_zones[key] = _validate_zone_color(value, "Màu hoặc độ sáng LED đã lưu không hợp lệ.")
    return {
        "restore_on_boot": restore_on_boot,
        "applied_regions": regions,
        "zones": normalized_zones,
        "hw_zone_configs": _validate_hw_zone_configs(payload.get("hw_zone_configs")),
        "chassis_effects": _validate_chassis_effects(payload.get("chassis_effects")),
    }


def frames_from_saved_zones(zones: dict[str, tuple[str, int]]) -> tuple[list[list[int]], list[list[int]]]:
    """Build BABC keyboard and chassis RGB frame payloads from saved zone hex/brightness."""
    def rgb(key: str) -> list[int]:
        if key not in zones:
            raise ValueError(f"Thiếu vùng LED '{key}' trong trạng thái đã lưu.")
        value, brightness = _validate_zone_color(zones[key], f"Màu vùng '{key}' không hợp lệ.")
        return [round(int(value[index:index + 2], 16) * brightness / 100) for index in (1, 3, 5)]

    kb_colors = [
        [led_id, *rgb(f"key-{row}-{index}")]
        for row, ids in enumerate(BABC_KEY_IDS)
        for index, led_id in enumerate(ids)
        if led_id is not None
    ]
    ch_colors = [[0, *rgb("power")], [1, *rgb("lid")]]
    ch_colors.extend([zone, *rgb(f"stadium-{zone}")] for zone in range(10, 20))
    return kb_colors, ch_colors


class LedAppliedStore:
    """Persistent store for last-applied volatile LED hardware state (replayed on login)."""

    def __init__(self, path: Path | None = None):
        self.path = path if path is not None else default_settings_path().with_name("led-applied.json")
        self.pending_path = self.path.with_name(self.path.name + ".pending")
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self._lock_fd = None
        self.was_pending = False

    def acquire_lock(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            raise
        self._lock_fd = fd

    def release_write(self):
        if self._lock_fd is not None:
            os.close(self._lock_fd)
            self._lock_fd = None

    def begin_write(self):
        self.acquire_lock()
        try:
            self.was_pending = self.restore_blocked()
            existing = self.load()
            if existing is not None:
                self.save(existing["zones"], existing["hw_zone_configs"], existing["chassis_effects"],
                          restore_on_boot=existing["restore_on_boot"], applied_regions=existing["applied_regions"])
            _atomic_write_json(self.pending_path, {"pending": True}, ".led-pending-", "Trạng thái LED quá lớn.")
        except BaseException:
            self.release_write()
            raise

    def finish_write(self):
        self.pending_path.unlink(missing_ok=True)

    def restore_blocked(self):
        return self.pending_path.exists()

    def load(self, zone_ids=None) -> dict | None:
        try:
            with self.path.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return None
        if len(data) > MAX_BYTES:
            raise ValueError("Trạng thái LED đã lưu vượt giới hạn 64 KiB.")
        try:
            return validate_applied_state(json.loads(data), zone_ids)
        except RecursionError as exc:
            raise ValueError("Cấu trúc trạng thái LED đã lưu lồng quá sâu.") from exc

    def save(
        self,
        zones: dict,
        hw_zone_configs: dict | None = None,
        chassis_effects: dict | None = None,
        restore_on_boot: bool = True,
        applied_regions: list[str] | None = None,
    ) -> None:
        payload = {
            "version": 2,
            "layout": LAYOUT,
            "restore_on_boot": bool(restore_on_boot),
            "applied_regions": list(APPLIED_REGIONS) if applied_regions is None else applied_regions,
            "zones": zones,
            "hw_zone_configs": hw_zone_configs if hw_zone_configs is not None else default_hw_zone_configs(),
            "chassis_effects": chassis_effects if chassis_effects is not None else {},
        }
        normalized = validate_applied_state(payload)
        payload["restore_on_boot"] = normalized["restore_on_boot"]
        payload["zones"] = {k: [c, b] for k, (c, b) in normalized["zones"].items()}
        payload["hw_zone_configs"] = normalized["hw_zone_configs"]
        payload["chassis_effects"] = normalized["chassis_effects"]
        _atomic_write_json(self.path, payload, ".led-applied-", "Trạng thái LED đã lưu vượt giới hạn 64 KiB.")

    def set_restore_on_boot(
        self,
        enabled: bool,
        fallback_zones: dict | None = None,
        fallback_hw_configs: dict | None = None,
        fallback_effects: dict | None = None,
    ) -> None:
        acquired = self._lock_fd is None
        if acquired:
            self.acquire_lock()
        try:
            existing = self.load()
            if existing is not None:
                self.save(
                    existing["zones"],
                    existing["hw_zone_configs"],
                    existing["chassis_effects"],
                    restore_on_boot=enabled,
                    applied_regions=existing["applied_regions"],
                )
            elif fallback_zones:
                self.save(fallback_zones, fallback_hw_configs, fallback_effects,
                          restore_on_boot=enabled, applied_regions=[])
        finally:
            if acquired:
                self.release_write()
