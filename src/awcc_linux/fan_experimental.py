"""Sampled research allow-list, NOT a production safety certification."""
from __future__ import annotations

import hashlib
from pathlib import Path

from .fan_policy import CHANNELS, valid_raw
from .helper_integrity import HELPER_LIBRARY, HELPER_MODULES

# Same actuation/recovery core as the 2026-10-27/28 sampled trials. Dispatch
# and opt-in authorization are new and still require separate hardware validation.
MEASURED_PAYLOAD = "8ae1db3a53557535f3eb7bd4461c716846abf091bbd5d1b6fc5925cec7c8b820"
MEASURED_CORE = "46ef39ffeaa78588557217fd8548a1409aca66ce5df540462deedc8b540b8615"
MEASURED_MODULES = (*HELPER_MODULES, "fan_policy.py", "fan_session.py", "fan_hardware.py")
SAMPLED_LEVELS = (*range(0, 251, 10), 255)


def allowed_raw(channel) -> tuple[int, ...]:
    if type(channel) is not int or channel not in CHANNELS:
        return ()
    return SAMPLED_LEVELS if channel in (1, 2) else SAMPLED_LEVELS[1:]


def valid_experimental_raw(channel, raw) -> bool:
    return valid_raw(raw) and raw in allowed_raw(channel)


def measured_core_digest(directory: Path = HELPER_LIBRARY) -> str:
    digest = hashlib.sha256()
    for name in MEASURED_MODULES:
        digest.update(name.encode() + b"\0" + (directory / name).read_bytes())
    return digest.hexdigest()
