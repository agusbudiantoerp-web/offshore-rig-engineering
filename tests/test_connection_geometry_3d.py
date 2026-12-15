import unittest

from engineering_validation.connection_geometry_3d import build_connection_geometry


class ConnectionGeometry3DTests(unittest.TestCase):
    def test_bolted_geometry_positions_bolts_and_plate_dimensions(self):
        g = build_connection_geometry("BOLTED", 240, 180, 16, 2, 2, 70, 80, 30, 20)
        self.assertEqual(len(g["bolt_centres_xy_mm"]), 4)
        self.assertEqual(g["plate"]["thickness_mm"], 16)
        self.assertEqual(g["bolt_centres_xy_mm"][0], (-40.0, -35.0))

    def test_welded_geometry_has_four_parametric_weld_paths(self):
        g = build_connection_geometry("WELDED_FIXED", 240, 180, 16, weld_leg_mm=8)
        self.assertEqual(len(g["weld_paths_xy_mm"]), 4)
        self.assertEqual(g["weld_leg_mm"], 8)

    def test_rejects_bolt_layout_outside_plate(self):
        with self.assertRaises(ValueError):
            build_connection_geometry("BOLTED", 100, 100, 12, 3, 3, 80, 80, 20, 20)

    def test_rejects_unknown_connection_type(self):
        with self.assertRaises(ValueError):
            build_connection_geometry("RIVETED", 200, 150, 12)

    def test_rejects_non_finite_geometry(self):
        with self.assertRaises(ValueError):
            build_connection_geometry("BOLTED", float("nan"), 150, 12)


if __name__ == "__main__":
    unittest.main()
