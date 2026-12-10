"""Unit tests for Native API-v4 hardware autonomous effects encoder."""
import unittest

from awcc_linux.led_effects import (
    Api4EffectType,
    OPCODE_MAP,
    pad34,
    validate_zone,
    validate_rgb,
    encode_action,
    build_volatile_session_packets,
    build_multi_zone_session_packets,
    build_rainbow_packets,
    build_morph_packets,
    build_breathing_packets,
    build_spectrum_packets,
    build_pulse_packets,
    build_composite_session_packets,
)


class LedEffectsTests(unittest.TestCase):
    def test_pad34_output_length_and_structure(self):
        self.assertEqual(len(pad34((1, 2, 3))), 34)
        self.assertEqual(pad34((1, 2, 3))[:3], bytes((1, 2, 3)))
        self.assertEqual(pad34((1, 2, 3))[3:], bytes(31))
        with self.assertRaises(ValueError):
            pad34(bytes(35))

    def test_validate_zone_accepts_verified_zones_and_rejects_unreviewed(self):
        for valid in (0, 1, *range(10, 20)):
            self.assertEqual(validate_zone(valid), valid)
        for invalid in (-1, 2, 9, 20, 255, 1.0, "1", None):
            with self.assertRaises(ValueError):
                validate_zone(invalid)

    def test_validate_rgb_bounds_and_types(self):
        self.assertEqual(validate_rgb((0, 128, 255)), (0, 128, 255))
        for invalid in ((-1, 0, 0), (0, 256, 0), (0, 0, "255"), (1, 2), (1, 2, 3, 4), None):
            with self.assertRaises(ValueError):
                validate_rgb(invalid)

    def test_encode_action_opcode_and_tempo_mapping(self):
        # Static uses type 0, opcode 0xD0, fixed tempo 0xFA
        static_act = encode_action(Api4EffectType.STATIC, (255, 0, 0))
        self.assertEqual(static_act, bytes((0, 7, 0xD0, 0, 0xFA, 255, 0, 0)))

        # Morph uses type 2, opcode 0xCF, custom tempo
        morph_act = encode_action(Api4EffectType.MORPH, (0, 255, 0), tempo=80, phase=5)
        self.assertEqual(morph_act, bytes((2, 5, 0xCF, 0, 80, 0, 255, 0)))

        # Breathing uses type 2, opcode 0xDC
        breathe_act = encode_action(Api4EffectType.BREATHE, (0, 0, 255), tempo=120)
        self.assertEqual(breathe_act, bytes((2, 7, 0xDC, 0, 120, 0, 0, 255)))

        # Pulse uses type 1, opcode 0xDC
        pulse_act = encode_action(Api4EffectType.PULSE, (10, 20, 30), tempo=50)
        self.assertEqual(pulse_act, bytes((1, 7, 0xDC, 0, 50, 10, 20, 30)))

        # Spectrum uses type 2, opcode 0x82
        spectrum_act = encode_action(Api4EffectType.SPECTRUM, (1, 2, 3))
        self.assertEqual(spectrum_act, bytes((2, 7, 0x82, 0, 100, 1, 2, 3)))

        # Rainbow uses type 2, opcode 0xAC
        rainbow_act = encode_action(Api4EffectType.RAINBOW, (4, 5, 6))
        self.assertEqual(rainbow_act, bytes((2, 7, 0xAC, 0, 100, 4, 5, 6)))

        # Rejection of invalid tempo/phase/effect
        with self.assertRaises(ValueError):
            encode_action(999, (0, 0, 0))
        with self.assertRaises(ValueError):
            encode_action(Api4EffectType.MORPH, (0, 0, 0), tempo=0)
        with self.assertRaises(ValueError):
            encode_action(Api4EffectType.MORPH, (0, 0, 0), phase=0)

    def test_volatile_session_packets_guarantees(self):
        actions = (encode_action(Api4EffectType.MORPH, (255, 0, 0)),
                   encode_action(Api4EffectType.MORPH, (0, 0, 255)))
        reports = build_volatile_session_packets(1, actions, loop=True)
        self.assertEqual(len(reports), 5)
        for report in reports:
            self.assertEqual(len(report), 34)
            self.assertEqual(report[0], 0)  # report ID 0

        # Slot 0xFFFF checks
        self.assertEqual(reports[0][:7], bytes((0, 3, 0x21, 0, 4, 0xFF, 0xFF)))  # remove
        self.assertEqual(reports[1][:7], bytes((0, 3, 0x21, 0, 1, 0xFF, 0xFF)))  # new
        self.assertEqual(reports[2][:7], bytes((0, 3, 0x23, 1, 0, 1, 1)))        # select zone 1 loop 1
        self.assertEqual(reports[3][:3], bytes((0, 3, 0x24)))                    # action record
        self.assertEqual(reports[3][3:19], actions[0] + actions[1])
        self.assertEqual(reports[4][:7], bytes((0, 3, 0x21, 0, 3, 0xFF, 0xFF)))  # play

        # Ensure no forbidden control opcodes (2=save, 5=play existing, 6=default, 7=startup)
        control_types = tuple(r[4] for r in reports if r[2] == 0x21)
        self.assertEqual(control_types, (4, 1, 3))
        self.assertTrue({2, 5, 6, 7}.isdisjoint(control_types))

    def test_build_morph_packets_for_power_and_logo(self):
        # Zone 0 (Power Button)
        pwr_reports = build_morph_packets(0, (255, 0, 0), (0, 255, 255), tempo=90)
        self.assertEqual(len(pwr_reports), 5)
        self.assertEqual(pwr_reports[2][5], 1)  # loop_flag = 1
        self.assertEqual(pwr_reports[2][6], 0)  # Zone 0
        self.assertEqual(pwr_reports[3][3:11], encode_action(Api4EffectType.MORPH, (255, 0, 0), tempo=90))

        # Zone 1 (Logo)
        logo_reports = build_morph_packets(1, (255, 0, 0), (0, 0, 255), tempo=100)
        self.assertEqual(len(logo_reports), 5)
        self.assertEqual(logo_reports[2][5], 1)  # loop_flag = 1
        self.assertEqual(logo_reports[2][6], 1)  # Zone 1

    def test_build_breathing_packets(self):
        reports = build_breathing_packets(10, (128, 0, 128))  # Stadium zone 10
        self.assertEqual(len(reports), 5)
        self.assertEqual(reports[2][5], 1)   # loop_flag = 1
        self.assertEqual(reports[2][6], 10)  # Zone 10
        self.assertEqual(reports[3][3:11], encode_action(Api4EffectType.BREATHE, (128, 0, 128)))
        self.assertEqual(reports[3][11:19], encode_action(Api4EffectType.BREATHE, (0, 0, 0)))

    def test_build_spectrum_packets(self):
        reports = build_spectrum_packets(1)
        self.assertEqual(len(reports), 5)
        self.assertEqual(len(reports[3][3:27]), 24)  # 3 actions = 24 bytes
        with self.assertRaises(ValueError):
            build_spectrum_packets(1, colors=((255, 0, 0), (0, 255, 0)))  # Requires 3 colors

    def test_build_pulse_packets(self):
        reports = build_pulse_packets(1, (0, 255, 0), tempo=60)
        self.assertEqual(len(reports), 5)
        self.assertEqual(reports[3][3:11], encode_action(Api4EffectType.PULSE, (0, 255, 0), tempo=60))

    def test_build_rainbow_packets_single_zone(self):
        reports = build_rainbow_packets(1, tempo=90)
        self.assertEqual(len(reports), 5)
        self.assertEqual(reports[2][5], 1)  # loop_flag = 1
        self.assertEqual(reports[2][6], 1)  # Zone 1
        self.assertEqual(reports[3][3:11], encode_action(Api4EffectType.MORPH, (255, 0, 0), tempo=90))
        self.assertEqual(len(reports[3][3:27]), 24)  # 3 actions = 24 bytes

    def test_build_rainbow_packets_multi_zone_stadium_staggered(self):
        stadium_zones = tuple(range(10, 20))
        reports = build_rainbow_packets(stadium_zones, tempo=100)
        # 2 header reports (remove + new) + 10 * 2 reports (zone select + action) + 1 play report = 23 reports
        self.assertEqual(len(reports), 23)
        self.assertEqual(reports[0][:7], bytes((0, 3, 0x21, 0, 4, 0xFF, 0xFF)))  # remove
        self.assertEqual(reports[1][:7], bytes((0, 3, 0x21, 0, 1, 0xFF, 0xFF)))  # new
        self.assertEqual(reports[-1][:7], bytes((0, 3, 0x21, 0, 3, 0xFF, 0xFF)))  # play

        # Check each zone has 3 waypoints and unique initial color from the wheel
        initial_colors = []
        for i, z in enumerate(stadium_zones):
            z_select = reports[2 + i * 2]
            z_action = reports[2 + i * 2 + 1]
            self.assertEqual(z_select[:7], bytes((0, 3, 0x23, 1, 0, 1, z)))
            self.assertEqual(z_action[5], 0xCF)  # Morph opcode
            self.assertEqual(len(z_action[3:27]), 24)  # 3 actions per zone = 24 bytes
            rgb = (z_action[8], z_action[9], z_action[10])
            initial_colors.append(rgb)

        # All 10 segments have different colors around the rainbow wheel
        self.assertEqual(len(set(initial_colors)), 10)

    def test_build_volatile_session_packets_multi_zone_uniform(self):
        stadium_zones = tuple(range(10, 20))
        reports = build_breathing_packets(stadium_zones, (0, 255, 255), tempo=80)
        self.assertEqual(len(reports), 23)
        for i, z in enumerate(stadium_zones):
            z_select = reports[2 + i * 2]
            z_action = reports[2 + i * 2 + 1]
            self.assertEqual(z_select[5], 1)  # loop_flag = 1
            self.assertEqual(z_select[6], z)  # zone = z
            self.assertEqual(z_action[5], 0xDC)  # Breathe opcode

    def test_build_composite_session_combines_multiple_effects_and_static_colors(self):
        reports = build_composite_session_packets(
            effects=[
                {"zone": 1, "effect": "morph", "color": (255, 0, 0), "color_b": (0, 255, 255), "tempo": 80},
                {"zone": "stadium", "effect": "rainbow", "tempo": 60},
            ],
            static_colors=[(0, (10, 20, 30))],
        )
        # remove + new + 1 static (zone 0) + 2*(1 logo + 10 stadium) + play = 26 reports
        self.assertEqual(len(reports), 26)
        self.assertEqual(reports[0][:7], bytes((0, 3, 0x21, 0, 4, 0xFF, 0xFF)))
        self.assertEqual(reports[1][:7], bytes((0, 3, 0x21, 0, 1, 0xFF, 0xFF)))
        self.assertEqual(reports[2][:9], bytes((0, 3, 0x27, 10, 20, 30, 0, 1, 0)))
        self.assertEqual(reports[3][:7], bytes((0, 3, 0x23, 1, 0, 1, 1)))
        self.assertEqual(reports[4][5], 0xCF)
        self.assertEqual(reports[5][:7], bytes((0, 3, 0x23, 1, 0, 1, 10)))
        self.assertEqual(reports[-1][:7], bytes((0, 3, 0x21, 0, 3, 0xFF, 0xFF)))

        # Duplicate / overlapping zones must be rejected
        with self.assertRaises(ValueError):
            build_composite_session_packets(
                effects=[{"zone": 1, "effect": "pulse", "color": (255, 0, 0)}],
                static_colors=[(1, (0, 255, 0))],
            )



if __name__ == "__main__":
    unittest.main()
