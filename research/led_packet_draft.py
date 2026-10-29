"""Offline AlienFX-v4 packet draft; no transport, CLI or hardware capability.

Cross-checked against pinned AlienFX-Tools and OpenRGB; see LED_PROTOCOL_REVIEW.
This is one packet, NOT a complete/validated device transaction or recovery.
"""

# Candidate chassis map only. Power button and absent touchpad are excluded.
CANDIDATE_ZONES = (1, *range(10, 20))


def static_color_packet(zone, rgb):
    if type(zone) is not int or zone not in CANDIDATE_ZONES:
        raise ValueError("Only candidate lid/Ring zones; no power or touchpad.")
    if (not isinstance(rgb, (tuple, list)) or len(rgb) != 3
            or any(type(value) is not int or not 0 <= value <= 255 for value in rgb)):
        raise ValueError("RGB must contain exactly three integer bytes.")
    packet = bytearray(34)
    packet[:9] = bytes((0, 3, 0x27, *rgb, 0, 1, zone))
    return bytes(packet)
