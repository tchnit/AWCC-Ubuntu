"""One local, versioned lighting draft. Never contains hardware addresses."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile

from .settings import default_settings_path

LAYOUT = "x17r1-us85-preview-v2"
MAX_BYTES = 65536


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
        if (not isinstance(value, (list, tuple)) or len(value) != 2
                or not isinstance(value[0], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value[0])
                or type(value[1]) is not int or not 0 <= value[1] <= 100):
            raise ValueError("Bản nháp có màu hoặc độ sáng không hợp lệ.")
        colors[key] = (value[0].upper(), value[1])

    effect = payload.get("effect", 0)
    if type(effect) is not int or not 0 <= effect <= 5:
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
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        if len(data) > MAX_BYTES:
            raise ValueError("Bản nháp vượt giới hạn 64 KiB.")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".led-draft-", dir=self.path.parent)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
