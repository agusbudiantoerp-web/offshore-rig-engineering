import unittest

from engineering_validation.connection_geometry_3d import (
    build_connection_geometry, place_connection_geometry_3d,
)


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

    def test_weld_path_length_matches_calculation_input(self):
        g = build_connection_geometry(
            "WELDED_FIXED", 240, 180, 16,
            weld_leg_mm=8, effective_weld_length_mm=600,
        )
        actual = sum(
            ((segment[1][0] - segment[0][0]) ** 2
             + (segment[1][1] - segment[0][1]) ** 2) ** 0.5
            for segment in g["weld_paths_xy_mm"]
        )
        self.assertAlmostEqual(actual, 600.0)
        self.assertEqual(g["effective_weld_length_mm"], 600.0)

    def test_rejects_weld_length_longer_than_available_path(self):
        with self.assertRaises(ValueError):
            build_connection_geometry(
                "WELDED_FIXED", 240, 180, 16,
                effective_weld_length_mm=900,
            )

    def test_places_connection_geometry_at_joint_aligned_to_member_axis(self):
        geometry = build_connection_geometry("BOLTED", 200, 160, 12, 2, 2, 60, 70, 30, 20)
        placed = place_connection_geometry_3d(
            geometry, origin_m=(10.0, 20.0, -5.0), member_axis=(0.0, 0.0, 1.0)
        )
        self.assertEqual(len(placed["plate_vertices_m"]), 8)
        self.assertEqual(len(placed["bolt_centres_m"]), 4)
        self.assertAlmostEqual(placed["plate_vertices_m"][0][2], -5.006)
        self.assertAlmostEqual(placed["local_frame"]["normal_global"][2], 1.0)

    def test_rejects_zero_primary_member_axis(self):
        geometry = build_connection_geometry("WELDED_FIXED", 200, 160, 12)
        with self.assertRaises(ValueError):
            place_connection_geometry_3d(geometry, (0, 0, 0), (0, 0, 0))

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
