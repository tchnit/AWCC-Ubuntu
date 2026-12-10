"""Native API-v4 hardware autonomous effects encoder for Alienware x17 R1 chassis.

Generates volatile RAM slot 0xFFFF packets only.
Strictly excludes EEPROM slot 0x0061, persistent save (0x02), startup (0x07),
and default (0x06) opcodes.
"""
from __future__ import annotations

from enum import IntEnum
from typing import Sequence, Tuple


REPORT_SIZE = 34
VOLATILE_SLOT = (0xFF, 0xFF)
VALID_ZONES = (0, 1, *range(10, 20))


class Api4EffectType(IntEnum):
    STATIC = 0
    PULSE = 1
    MORPH = 2
    BREATHE = 3
    SPECTRUM = 4
    RAINBOW = 5


# Opcode lookup table reverse-engineered from Dell LightFX DLL at VA 0x180027598:
# [0xd0, 0xdc, 0xcf, 0xdc, 0x82, 0xac, 0xe8]
OPCODE_MAP = {
    Api4EffectType.STATIC: (0, 0xD0, 0xFA),
    Api4EffectType.PULSE: (1, 0xDC, None),
    Api4EffectType.MORPH: (2, 0xCF, None),
    Api4EffectType.BREATHE: (2, 0xDC, None),
    Api4EffectType.SPECTRUM: (2, 0x82, None),
    Api4EffectType.RAINBOW: (2, 0xAC, None),
}


def pad34(values: Sequence[int]) -> bytes:
    if len(values) > REPORT_SIZE:
        raise ValueError(f"Packet payload exceeds report size {REPORT_SIZE}.")
    return bytes(values) + bytes(REPORT_SIZE - len(values))


def validate_zone(zone: int) -> int:
    if type(zone) is not int or zone not in VALID_ZONES:
        raise ValueError(f"Invalid chassis zone ID {zone!r}; must be 0 (Power), 1 (Logo), or 10..19 (Stadium).")
    return zone


def validate_rgb(rgb: Sequence[int]) -> Tuple[int, int, int]:
    if not isinstance(rgb, (tuple, list)) or len(rgb) != 3:
        raise ValueError(f"Invalid RGB value {rgb!r}; must be a 3-element sequence.")
    if any(type(c) is not int or not 0 <= c <= 255 for c in rgb):
        raise ValueError(f"RGB components must be integers between 0 and 255: {rgb!r}")
    return int(rgb[0]), int(rgb[1]), int(rgb[2])


def encode_action(
    effect_type: Api4EffectType | int,
    rgb: Sequence[int],
    tempo: int = 100,
    phase: int = 7,
) -> bytes:
    """Encode an 8-byte API-v4 action record: [type, phase, opcode, 00, tempo, R, G, B]."""
    try:
        eff = Api4EffectType(effect_type)
    except ValueError:
        raise ValueError(f"Unsupported API-v4 effect type: {effect_type!r}")

    r, g, b = validate_rgb(rgb)
    if not isinstance(tempo, int) or not 1 <= tempo <= 255:
        raise ValueError(f"Tempo must be integer 1..255, got {tempo!r}")
    if not isinstance(phase, int) or not 1 <= phase <= 255:
        raise ValueError(f"Phase length must be integer 1..255, got {phase!r}")

    act_type, opcode, fixed_tempo = OPCODE_MAP[eff]
    actual_tempo = fixed_tempo if fixed_tempo is not None else tempo
    return bytes((act_type, phase, opcode, 0x00, actual_tempo, r, g, b))


def build_volatile_session_packets(
    zone: int | Sequence[int],
    actions: Sequence[bytes],
    loop: bool = True,
) -> Tuple[bytes, ...]:
    """Assemble a volatile API-v4 playback session for the given zone(s).
    
    Session structure:
    1. Remove volatile slot 0xFFFF (kind 4)
    2. New volatile slot 0xFFFF (kind 1)
    For each zone:
      3. Select Zone (cmd 0x23)
      4. Action records (cmd 0x24, 1-3 actions)
    5. Finish & Play slot 0xFFFF (kind 3)
    """
    if isinstance(zone, int):
        zones = (validate_zone(zone),)
    elif isinstance(zone, (tuple, list)):
        zones = tuple(validate_zone(z) for z in zone)
    else:
        raise ValueError(f"Invalid zone specification {zone!r}; must be int or sequence of ints.")

    if not actions or len(actions) > 3:
        raise ValueError("API-v4 action record must contain between 1 and 3 actions per packet.")
    if any(len(act) != 8 for act in actions):
        raise ValueError("Each action record must be exactly 8 bytes.")

    loop_flag = 1 if loop else 0
    all_actions = b"".join(actions)

    reports = [
        pad34((0, 3, 0x21, 0, 4, *VOLATILE_SLOT)),
        pad34((0, 3, 0x21, 0, 1, *VOLATILE_SLOT)),
    ]
    for valid_zone in zones:
        reports.append(pad34((0, 3, 0x23, 1, 0, loop_flag, valid_zone)))
        reports.append(pad34((0, 3, 0x24, *all_actions)))
    reports.append(pad34((0, 3, 0x21, 0, 3, *VOLATILE_SLOT)))
    return tuple(reports)


def build_multi_zone_session_packets(
    zone_actions: Sequence[Tuple[int, Sequence[bytes]]],
    loop: bool = True,
) -> Tuple[bytes, ...]:
    """Assemble a multi-zone volatile API-v4 playback session where each zone has its own actions.

    Session structure:
    1. Remove volatile slot 0xFFFF (kind 4)
    2. New volatile slot 0xFFFF (kind 1)
    For each (zone, actions):
      3. Select Zone (cmd 0x23)
      4. Action records (cmd 0x24, 1-3 actions)
    5. Finish & Play slot 0xFFFF (kind 3)
    """
    if not zone_actions:
        raise ValueError("Multi-zone session requires at least one zone-action pair.")

    loop_flag = 1 if loop else 0
    reports = [
        pad34((0, 3, 0x21, 0, 4, *VOLATILE_SLOT)),
        pad34((0, 3, 0x21, 0, 1, *VOLATILE_SLOT)),
    ]
    for zone, actions in zone_actions:
        valid_zone = validate_zone(zone)
        if not actions or len(actions) > 3:
            raise ValueError("API-v4 action record must contain between 1 and 3 actions per packet.")
        if any(len(act) != 8 for act in actions):
            raise ValueError("Each action record must be exactly 8 bytes.")
        reports.append(pad34((0, 3, 0x23, 1, 0, loop_flag, valid_zone)))
        reports.append(pad34((0, 3, 0x24, *b"".join(actions))))
    reports.append(pad34((0, 3, 0x21, 0, 3, *VOLATILE_SLOT)))
    return tuple(reports)


def wheel_rgb(pos: int) -> Tuple[int, int, int]:
    """256-step HSV-style RGB color wheel (Red -> Green -> Blue -> Red)."""
    p = pos & 255
    if p < 85:
        return (255 - p * 3, p * 3, 0)
    elif p < 170:
        p -= 85
        return (0, 255 - p * 3, p * 3)
    else:
        p -= 170
        return (p * 3, 0, 255 - p * 3)


def build_rainbow_packets(
    zone: int | Sequence[int],
    tempo: int = 100,
    phase: int = 7,
) -> Tuple[bytes, ...]:
    """Autonomous hardware rainbow wave.

    When dispatched to multiple zones (e.g. Stadium 10..19), each zone is given 3 equilateral
    color waypoints distributed 120° apart around the 256-step wheel, staggered across the
    segments. The PIC hardware interpolator continuously morphs each segment through the
    wheel, producing a smooth, perpetual traveling rainbow wave around the chassis at 0% CPU.
    """
    if isinstance(zone, (tuple, list)) and len(zone) > 1:
        actions_per_zone = []
        n = len(zone)
        for idx, z in enumerate(zone):
            pos = (idx * 256 // n) & 255
            wp0 = wheel_rgb(pos)
            wp1 = wheel_rgb((pos + 85) & 255)
            wp2 = wheel_rgb((pos + 170) & 255)
            actions = (
                encode_action(Api4EffectType.MORPH, wp0, tempo=tempo, phase=phase),
                encode_action(Api4EffectType.MORPH, wp1, tempo=tempo, phase=phase),
                encode_action(Api4EffectType.MORPH, wp2, tempo=tempo, phase=phase),
            )
            actions_per_zone.append((z, actions))
        return build_multi_zone_session_packets(actions_per_zone, loop=True)
    target_zone = zone[0] if isinstance(zone, (tuple, list)) else zone
    actions = (
        encode_action(Api4EffectType.MORPH, (255, 0, 0), tempo=tempo, phase=phase),
        encode_action(Api4EffectType.MORPH, (0, 255, 0), tempo=tempo, phase=phase),
        encode_action(Api4EffectType.MORPH, (0, 0, 255), tempo=tempo, phase=phase),
    )
    return build_volatile_session_packets(target_zone, actions, loop=True)


def build_morph_packets(
    zone: int | Sequence[int],
    color_a: Sequence[int],
    color_b: Sequence[int],
    tempo: int = 100,
    phase: int = 7,
) -> Tuple[bytes, ...]:
    """Autonomous hardware fade between Color A and Color B."""
    actions = (
        encode_action(Api4EffectType.MORPH, color_a, tempo=tempo, phase=phase),
        encode_action(Api4EffectType.MORPH, color_b, tempo=tempo, phase=phase),
    )
    return build_volatile_session_packets(zone, actions, loop=True)


def build_breathing_packets(
    zone: int | Sequence[int],
    color: Sequence[int],
    tempo: int = 100,
    phase: int = 7,
) -> Tuple[bytes, ...]:
    """Autonomous hardware breathing pulse."""
    actions = (
        encode_action(Api4EffectType.BREATHE, color, tempo=tempo, phase=phase),
        encode_action(Api4EffectType.BREATHE, (0, 0, 0), tempo=tempo, phase=phase),
    )
    return build_volatile_session_packets(zone, actions, loop=True)


def build_spectrum_packets(
    zone: int | Sequence[int],
    colors: Sequence[Sequence[int]] = ((255, 0, 0), (0, 255, 0), (0, 0, 255)),
    tempo: int = 100,
    phase: int = 7,
) -> Tuple[bytes, ...]:
    """Autonomous hardware 3-color spectrum cycle (Red -> Green -> Blue)."""
    if len(colors) != 3:
        raise ValueError("Spectrum cycle session takes exactly 3 color waypoints.")
    actions = tuple(encode_action(Api4EffectType.MORPH, c, tempo=tempo, phase=phase) for c in colors)
    return build_volatile_session_packets(zone, actions, loop=True)


def build_pulse_packets(
    zone: int | Sequence[int],
    color: Sequence[int],
    tempo: int = 100,
    phase: int = 7,
) -> Tuple[bytes, ...]:
    """Autonomous hardware pulse."""
    actions = (
        encode_action(Api4EffectType.PULSE, color, tempo=tempo, phase=phase),
    )
    return build_volatile_session_packets(zone, actions, loop=True)


def build_zone_actions(
    zone: int | str | Sequence[int],
    effect: str,
    color: Sequence[int] = (255, 255, 255),
    color_b: Sequence[int] = (0, 0, 255),
    tempo: int = 100,
    phase: int = 7,
) -> Tuple[Tuple[int, Tuple[bytes, ...]], ...]:
    """Build per-zone API-v4 action tuples without session header/footer."""
    if zone == "stadium":
        zones = tuple(range(10, 20))
    elif isinstance(zone, int):
        zones = (validate_zone(zone),)
    elif isinstance(zone, (tuple, list)):
        zones = tuple(validate_zone(z) for z in zone)
    else:
        raise ValueError(f"Invalid zone specification {zone!r}.")
    if not zones or len(zones) != len(set(zones)):
        raise ValueError("Zone list must be non-empty and contain unique verified zones.")

    if effect == "breathing":
        act = (
            encode_action(Api4EffectType.BREATHE, color, tempo=tempo, phase=phase),
            encode_action(Api4EffectType.BREATHE, (0, 0, 0), tempo=tempo, phase=phase),
        )
        return tuple((z, act) for z in zones)
    if effect == "morph":
        act = (
            encode_action(Api4EffectType.MORPH, color, tempo=tempo, phase=phase),
            encode_action(Api4EffectType.MORPH, color_b, tempo=tempo, phase=phase),
        )
        return tuple((z, act) for z in zones)
    if effect == "spectrum":
        act = tuple(
            encode_action(Api4EffectType.MORPH, c, tempo=tempo, phase=phase)
            for c in ((255, 0, 0), (0, 255, 0), (0, 0, 255))
        )
        return tuple((z, act) for z in zones)
    if effect == "pulse":
        act = (encode_action(Api4EffectType.PULSE, color, tempo=tempo, phase=phase),)
        return tuple((z, act) for z in zones)
    if effect == "rainbow":
        if len(zones) > 1:
            n = len(zones)
            result = []
            for idx, z in enumerate(zones):
                pos = (idx * 256 // n) & 255
                result.append((z, (
                    encode_action(Api4EffectType.MORPH, wheel_rgb(pos), tempo=tempo, phase=phase),
                    encode_action(Api4EffectType.MORPH, wheel_rgb((pos + 85) & 255), tempo=tempo, phase=phase),
                    encode_action(Api4EffectType.MORPH, wheel_rgb((pos + 170) & 255), tempo=tempo, phase=phase),
                )))
            return tuple(result)
        act = (
            encode_action(Api4EffectType.MORPH, (255, 0, 0), tempo=tempo, phase=phase),
            encode_action(Api4EffectType.MORPH, (0, 255, 0), tempo=tempo, phase=phase),
            encode_action(Api4EffectType.MORPH, (0, 0, 255), tempo=tempo, phase=phase),
        )
        return ((zones[0], act),)
    raise ValueError(f"Unsupported chassis effect: {effect!r}")


def build_composite_session_packets(
    effects: Sequence[dict],
    static_colors: Sequence[Tuple[int, Sequence[int]]] = (),
    loop: bool = True,
) -> Tuple[bytes, ...]:
    """Assemble one volatile 0xFFFF session combining multiple zone effects and static zones."""
    if not effects:
        raise ValueError("Composite session requires at least one effect entry.")

    seen_zones: set[int] = set()
    zone_actions: list[Tuple[int, Tuple[bytes, ...]]] = []
    for entry in effects:
        pairs = build_zone_actions(
            entry["zone"],
            entry["effect"],
            color=entry.get("color", (255, 255, 255)),
            color_b=entry.get("color_b", (0, 0, 255)),
            tempo=entry.get("tempo", 100),
        )
        for z, actions in pairs:
            if z in seen_zones:
                raise ValueError(f"Duplicate zone {z} in composite session.")
            seen_zones.add(z)
            zone_actions.append((z, actions))

    color_groups: dict[Tuple[int, int, int], list[int]] = {}
    for z, rgb in static_colors:
        valid_z = validate_zone(z)
        if valid_z in seen_zones:
            raise ValueError(f"Duplicate zone {valid_z} in static_colors.")
        seen_zones.add(valid_z)
        valid_rgb = validate_rgb(rgb)
        color_groups.setdefault(valid_rgb, []).append(valid_z)

    loop_flag = 1 if loop else 0
    reports = [
        pad34((0, 3, 0x21, 0, 4, *VOLATILE_SLOT)),
        pad34((0, 3, 0x21, 0, 1, *VOLATILE_SLOT)),
    ]
    for (r, g, b), zones in color_groups.items():
        count = len(zones)
        reports.append(pad34((0, 3, 0x27, r, g, b, (count >> 8) & 0xFF, count & 0xFF, *zones)))
    for valid_zone, actions in zone_actions:
        reports.append(pad34((0, 3, 0x23, 1, 0, loop_flag, valid_zone)))
        reports.append(pad34((0, 3, 0x24, *b"".join(actions))))
    reports.append(pad34((0, 3, 0x21, 0, 3, *VOLATILE_SLOT)))
    return tuple(reports)
