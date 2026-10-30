"""Offline AlienFX-v4 packet draft; no transport, CLI or hardware capability.

Cross-checked against pinned AlienFX-Tools and OpenRGB; see LED_PROTOCOL_REVIEW.
This is one packet, NOT a complete/validated device transaction or recovery.
"""

# Candidate chassis map only. Power button and absent touchpad are excluded.
CANDIDATE_ZONES = (1, *range(10, 20))
LOGO_MORPH_COLORS = ((255, 0, 0), (0, 0, 255))
RED_GREEN_MORPH_COLORS = ((255, 0, 0), (0, 255, 0))


def static_color_packet(zone, rgb):
    if type(zone) is not int or zone not in CANDIDATE_ZONES:
        raise ValueError("Only candidate lid/Ring zones; no power or touchpad.")
    if (not isinstance(rgb, (tuple, list)) or len(rgb) != 3
            or any(type(value) is not int or not 0 <= value <= 255 for value in rgb)):
        raise ValueError("RGB must contain exactly three integer bytes.")
    packet = bytearray(34)
    packet[:9] = bytes((0, 3, 0x27, *rgb, 0, 1, zone))
    return bytes(packet)


def volatile_logo_morph_packets(zone=1, colors=LOGO_MORPH_COLORS):
    """Fixed API-v4 morph in volatile slot FFFF; offline bytes only."""
    if zone not in (0, 1):
        raise ValueError("Only verified power (0) and logo (1) zones are allowed.")
    def padded(values):
        return bytes(values) + bytes(34 - len(values))

    actions = []
    for rgb in colors:
        actions.extend((2, 7, 0xCF, 0, 0x64, *rgb))
    return (
        padded((0, 3, 0x21, 0, 4, 0xFF, 0xFF)),
        padded((0, 3, 0x21, 0, 1, 0xFF, 0xFF)),
        padded((0, 3, 0x23, 1, 0, zone, 1)),
        padded((0, 3, 0x24, *actions)),
        padded((0, 3, 0x21, 0, 3, 0xFF, 0xFF)),
    )


def volatile_power_morph_packets():
    return volatile_logo_morph_packets(zone=0)


def volatile_logo_red_green_morph_packets():
    return volatile_logo_morph_packets(zone=1, colors=RED_GREEN_MORPH_COLORS)


def volatile_power_red_green_morph_packets():
    return volatile_logo_morph_packets(zone=0, colors=RED_GREEN_MORPH_COLORS)
