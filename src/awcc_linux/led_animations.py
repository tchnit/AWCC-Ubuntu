"""Pure 2D spatial layout and procedural LED animation engine (no GTK dependency)."""
from __future__ import annotations

import colorsys
import math
from typing import Mapping, Sequence


STADIUM_GEOMETRY: dict[int, tuple[float, float, float]] = {
    # Real 2D spatial & perimeter geometry for x17 R1 rear Stadium Tron Ring.
    # (physical X across laptop, physical Y on rear deck, perimeter theta in [0, 1))
    # Clockwise starting from top center: 10 -> 11 -> 12 -> 13 -> 14 -> 15 -> 16 -> 17 -> 18 -> 19 -> 10
    10: (0.50, 0.05, 0.00),  # Top center
    11: (0.72, 0.05, 0.10),  # Top-right
    12: (0.92, 0.10, 0.20),  # Right curved end cap
    13: (0.72, 0.15, 0.30),  # Bottom-right
    14: (0.50, 0.15, 0.40),  # Bottom center
    15: (0.35, 0.15, 0.50),  # Bottom mid-left
    16: (0.20, 0.15, 0.60),  # Bottom-left
    17: (0.08, 0.10, 0.70),  # Left curved end cap
    18: (0.20, 0.05, 0.80),  # Top-left
    19: (0.35, 0.05, 0.90),  # Top mid-left
}


def hsv_to_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return f"#{round(r * 255):02X}{round(g * 255):02X}{round(b * 255):02X}"


def lfx_wheel(pos: int) -> tuple[int, int, int]:
    """LightFX 256-step RGB color wheel from AlienFX SDK. Returns (r, g, b) in 0..255."""
    pos = int(pos) & 255
    if pos < 85:
        return (pos * 3, 255 - pos * 3, 0)
    if pos < 170:
        p = pos - 85
        return (255 - p * 3, 0, p * 3)
    p = pos - 170
    return (0, p * 3, 255 - p * 3)


def zone_to_region(key: str) -> str:
    if key.startswith("key-"):
        return "keyboard"
    if key.startswith("stadium-"):
        return "stadium"
    if key in ("power", "lid"):
        return key
    return "all"


def build_spatial_coordinates(
    keyboard_rows: Sequence[Sequence[tuple[str, int]]],
) -> tuple[dict[str, tuple[float, float]], dict[str, tuple[float, float, float]]]:
    key_positions: dict[str, tuple[float, float]] = {}
    for r_idx, row in enumerate(keyboard_rows):
        col = 0
        for k_idx, (_key, width) in enumerate(row):
            norm_x = 0.10 + ((col + width / 2.0) / 64.0) * 0.80
            norm_y = 0.35 + (r_idx / 5.0) * 0.40
            key_positions[f"key-{r_idx}-{k_idx}"] = (norm_x, norm_y)
            col += width
    stadium_positions = {
        f"stadium-{zone_id}": coords for zone_id, coords in STADIUM_GEOMETRY.items()
    }
    return key_positions, stadium_positions


def compute_anim_frame(
    zone_keys: Sequence[str],
    key_positions: Mapping[str, tuple[float, float]],
    stadium_positions: Mapping[str, tuple[float, float, float]],
    region_effects: Mapping[str, Mapping[str, float | int]],
    base_colors: Mapping[str, tuple[str, int]],
    *,
    active_region: str = "all",
    effect_idx: int | None = None,
    t: float = 0.0,
    speed: float = 1.0,
    direction_idx: int = 0,
    base_hex: str = "#8D8BFF",
    region: str | None = None,
) -> dict[str, tuple[str, int]]:
    frame: dict[str, tuple[str, int]] = {}
    is_direct_call = effect_idx is not None
    target_region = region if region is not None else ("all" if is_direct_call else active_region)
    all_eff = int(region_effects.get("all", {}).get("effect", 0))

    for z in zone_keys:
        if z == "key-5-4":  # Space key has no LED
            frame[z] = ("#000000", 0)
            continue

        static_color, static_bri = base_colors.get(z, (base_hex, 80))
        z_reg = zone_to_region(z)

        if is_direct_call:
            if target_region != "all" and z_reg != target_region:
                frame[z] = (static_color, static_bri)
                continue
            eff = effect_idx
            spd = speed
            dir_idx = direction_idx
        elif all_eff > 0:
            eff = all_eff
            spd = float(region_effects["all"]["speed"])
            dir_idx = int(region_effects["all"]["direction"])
        else:
            cfg = region_effects.get(z_reg, {"effect": 0, "speed": 1.0, "direction": 0})
            eff = int(cfg.get("effect", 0))
            spd = float(cfg.get("speed", 1.0))
            dir_idx = int(cfg.get("direction", 0))

        if eff == 0:
            frame[z] = (static_color, static_bri)
            continue

        if z in key_positions:
            kx, ky = key_positions[z]
            theta = kx
        elif z in stadium_positions:
            kx, ky, theta = stadium_positions[z]
        elif z == "lid":
            kx, ky, theta = 0.50, 0.20, 0.50
        else:  # power
            kx, ky, theta = 0.50, 0.25, 0.50

        dir_factor = -1.0 if dir_idx in (1, 3) else 1.0
        is_circular = dir_idx in (2, 3)

        if eff == 1:  # Rainbow Wave / Rainbow Cycle
            dir_mult = -1.0 if dir_idx in (1, 3) else 1.0
            j = int(t * spd * 100 * dir_mult) & 255
            if z_reg == "stadium":
                st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                pos = ((st_i * 256 // 10) + j) & 255
            elif is_circular:
                phi = (math.atan2(ky - 0.45, kx - 0.50) / (2 * math.pi) + 0.5)
                pos = (int(phi * 256) + j) & 255
            elif z_reg == "keyboard":
                kx_norm = max(0.0, min(1.0, (kx - 0.10) / 0.80))
                pos = (int(kx_norm * 256) + j) & 255
            elif z_reg == "lid":
                pos = (128 + j) & 255
            else:  # power
                pos = (64 + j) & 255
            r, g, b = lfx_wheel(pos)
            frame[z] = (f"#{r:02X}{g:02X}{b:02X}", static_bri)

        elif eff == 2:  # Breathing
            pulse = 0.5 - 0.5 * math.cos(2 * math.pi * t * 0.5 * spd)
            smooth_pulse = pulse ** 1.8
            bri = max(4, min(100, round(static_bri * (0.04 + 0.96 * smooth_pulse))))
            frame[z] = (static_color, bri)

        elif eff == 3:  # Spectrum Cycle
            dir_mult = -1.0 if dir_idx in (1, 3) else 1.0
            j = int(t * spd * 60 * dir_mult) & 255
            if z_reg == "stadium":
                st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                pos = ((st_i * 256 // 10) + j) & 255
            else:
                pos = j
            r, g, b = lfx_wheel(pos)
            frame[z] = (f"#{r:02X}{g:02X}{b:02X}", static_bri)

        elif eff == 4:  # Knight Rider
            if z_reg == "stadium":
                st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                th = st_i / 10.0
                pos = (t * 0.45 * spd * dir_factor) % 1.0
                d = abs(th - pos)
                dist = min(d, 1.0 - d)
                intensity = math.exp(- (dist / 0.16) ** 2)
                bri = max(4, min(100, round(static_bri * intensity)))
                frame[z] = (base_hex, bri)
            else:
                center = 0.10 + 0.80 * (0.5 - 0.5 * math.cos(2 * math.pi * t * 0.45 * spd))
                dist = abs(kx - center)
                intensity = math.exp(- (dist / 0.20) ** 2)
                bri = max(4, min(100, round(static_bri * intensity)))
                frame[z] = (base_hex, bri)

        elif eff == 5:  # Radial Ripple
            dx = kx - 0.50
            dy = (ky - 0.45) * 1.5
            r = math.sqrt(dx * dx + dy * dy)
            wave = 0.5 + 0.5 * math.sin(r * 10.0 - t * 3.5 * spd * dir_factor)
            h = (r * 0.7 - t * 0.20 * spd * dir_factor) % 1.0
            bri = max(8, min(100, round(static_bri * (0.20 + 0.80 * (wave ** 2)))))
            frame[z] = (hsv_to_hex(h, 0.95, 1.0), bri)

        elif eff == 6:  # Theater Chase
            dir_mult = -1.0 if dir_idx in (1, 3) else 1.0
            j = int(t * spd * 120 * dir_mult) & 255
            step = int(t * spd * 10 * dir_mult)
            if z_reg == "stadium":
                st_i = int(z.split("-")[1]) - 10 if z.startswith("stadium-") else 0
                idx_val = st_i
            elif z_reg == "keyboard":
                idx_val = int(kx * 24)
            else:
                idx_val = 0
            if (idx_val + step) % 3 == 0:
                pos = ((idx_val * 256 // 10) + j) & 255
                r, g, b = lfx_wheel(pos)
                frame[z] = (f"#{r:02X}{g:02X}{b:02X}", static_bri)
            else:
                frame[z] = ("#000000", max(4, round(static_bri * 0.08)))

        elif eff == 7:  # Raindrops
            wave1 = math.sin(kx * 7.0 + ky * 4.0 - t * 2.5 * spd)
            wave2 = math.cos(kx * 11.0 - ky * 5.0 + t * 2.0 * spd)
            wave3 = math.sin(kx * 4.0 + t * 3.0 * spd)
            intensity = max(0.0, (wave1 + wave2 + wave3) / 3.0)
            smooth_int = intensity ** 2.0
            bri = max(6, min(100, round(static_bri * (0.08 + 0.92 * smooth_int))))
            h = (kx * 0.35 + t * 0.12) % 1.0
            frame[z] = (hsv_to_hex(h, 0.80, 1.0), bri)

        elif eff == 8:  # Fire Flame
            if z_reg == "stadium":
                flame_phase = math.sin(theta * 6.28 * 2.0 - t * spd * 3.5) * 0.25
                heat = max(0.0, min(1.0, 0.65 + flame_phase))
                hue = heat * 0.11
                bri = max(8, min(100, round(static_bri * (0.35 + 0.65 * (heat ** 1.6)))))
                frame[z] = (hsv_to_hex(hue, 1.0, 1.0), bri)
            else:
                n1 = math.sin(kx * 9.0 + t * spd * 3.5) * 0.25
                n2 = math.sin(kx * 19.0 - t * spd * 5.0) * 0.15
                n3 = math.sin(ky * 10.0 - t * spd * 3.8) * 0.10
                heat = max(0.0, min(1.0, (1.05 - ky) + n1 + n2 + n3))
                hue = heat * 0.11
                bri = max(8, min(100, round(static_bri * (0.25 + 0.75 * (heat ** 1.6)))))
                frame[z] = (hsv_to_hex(hue, 1.0, 1.0), bri)

        else:
            frame[z] = (static_color, static_bri)

    return frame
