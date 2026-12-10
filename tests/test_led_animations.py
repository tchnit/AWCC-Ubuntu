import unittest

from awcc_linux.led_animations import (
    build_spatial_coordinates,
    compute_anim_frame,
    hsv_to_hex,
    lfx_wheel,
    zone_to_region,
)


class LedAnimationsTests(unittest.TestCase):
    def test_lfx_wheel_and_hsv_to_hex_ranges(self):
        self.assertEqual(lfx_wheel(0), (0, 255, 0))
        self.assertEqual(lfx_wheel(85), (255, 0, 0))
        self.assertEqual(lfx_wheel(170), (0, 0, 255))
        self.assertEqual(hsv_to_hex(0.0, 1.0, 1.0), "#FF0000")

    def test_space_key_is_always_dark_and_untargeted_regions_stay_static(self):
        rows = ((("Esc", 4), ("A", 4)), (("Space", 24),))
        key_pos, st_pos = build_spatial_coordinates(rows)
        zones = ["key-0-0", "key-5-4", "power", "lid", "stadium-10", "stadium-11"]
        base = {z: ("#112233", 80) for z in zones}
        frame = compute_anim_frame(
            zones,
            key_pos,
            st_pos,
            {"stadium": {"effect": 1, "speed": 1.0, "direction": 0}},
            base,
            active_region="stadium",
            t=0.5,
        )
        self.assertEqual(frame["key-5-4"], ("#000000", 0))
        self.assertEqual(frame["power"], ("#112233", 80))
        self.assertEqual(frame["lid"], ("#112233", 80))
        self.assertEqual(frame["key-0-0"], ("#112233", 80))
        self.assertNotEqual(frame["stadium-10"][0], frame["stadium-11"][0])
        self.assertEqual(zone_to_region("stadium-10"), "stadium")


if __name__ == "__main__":
    unittest.main()
