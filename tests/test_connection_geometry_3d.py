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


    def test_perpendicular_tubular_members_have_analytical_saddle_intersection(self):
        from engineering_validation.connection_geometry_3d import build_tubular_joint_intersections
        result = build_tubular_joint_intersections(
            (0.0, 0.0, 0.0),
            [
                {"member_id": "LEG-1", "kind": "LEG",
                 "start_xyz_m": (0, 0, -5), "end_xyz_m": (0, 0, 0),
                 "diameter_m": 2.0},
                {"member_id": "BRACE-1", "kind": "DIAGONAL",
                 "start_xyz_m": (0, 0, 0), "end_xyz_m": (5, 0, 0),
                 "diameter_m": 1.0},
            ],
            circumferential_samples=180,
        )
        self.assertEqual(result["chord_member_id"], "LEG-1")
        self.assertEqual(len(result["intersection_curves"]), 1)
        curve = result["intersection_curves"][0]
        self.assertEqual(curve["branch_member_id"], "BRACE-1")
        self.assertGreaterEqual(curve["point_count"], 24)
        # Every returned point lies on both ideal cylinder surfaces.
        for x, y, z in curve["points_xyz_m"]:
            self.assertAlmostEqual((x*x + y*y) ** 0.5, 1.0, places=7)
            self.assertAlmostEqual((y*y + z*z) ** 0.5, 0.5, places=7)
            self.assertLessEqual(x, 5.0 + 1e-8)
            self.assertGreaterEqual(-z, -1e-8)
            self.assertLessEqual(-z, 5.0 + 1e-8)

    def test_rejects_member_not_connected_to_selected_joint(self):
        from engineering_validation.connection_geometry_3d import build_tubular_joint_intersections
        with self.assertRaises(ValueError):
            build_tubular_joint_intersections(
                (0, 0, 0),
                [
                    {"member_id": "LEG", "kind": "LEG",
                     "start_xyz_m": (0, 0, -5), "end_xyz_m": (0, 0, 0),
                     "diameter_m": 2.0},
                    {"member_id": "BRACE", "kind": "DIAGONAL",
                     "start_xyz_m": (1, 0, 0), "end_xyz_m": (5, 0, 0),
                     "diameter_m": 1.0},
                ],
            )


class TubularJointMeshTests(unittest.TestCase):
    def _three_member_joint(self):
        return [
            {"member_id": "LEG-01", "kind": "LEG",
             "start_xyz_m": (0, 0, -4), "end_xyz_m": (0, 0, 0),
             "diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"member_id": "BRACE-01", "kind": "DIAGONAL",
             "start_xyz_m": (0, 0, 0), "end_xyz_m": (4, 0, 0),
             "diameter_m": 0.8, "wall_thickness_m": 0.04},
            {"member_id": "HORZ-01", "kind": "HORIZONTAL",
             "start_xyz_m": (0, 0, 0), "end_xyz_m": (0, 4, 0),
             "diameter_m": 0.6, "wall_thickness_m": 0.03},
        ]

    def test_three_member_leg_brace_horizontal_joint_trims_all_connected_tubes(self):
        from engineering_validation.benchmarks.tubular_joint_mesh import build_tubular_joint_detail
        detail = build_tubular_joint_detail((0, 0, 0), self._three_member_joint())
        self.assertEqual(detail["chord_member_id"], "LEG-01")
        self.assertEqual(len(detail["member_meshes"]), 3)
        self.assertEqual(len(detail["joint_curves"]), 2)
        self.assertEqual(detail["design_status"], "REVIEW REQUIRED")
        self.assertTrue(all(m["removed_triangle_count"] > 0 for m in detail["member_meshes"]))

    def test_brace_only_joint_has_trimmed_mesh_and_bevel_weld_guides(self):
        from engineering_validation.benchmarks.tubular_joint_mesh import build_tubular_joint_detail
        members = self._three_member_joint()[:2]
        detail = build_tubular_joint_detail((0, 0, 0), members, bevel_angle_deg=37.5)
        curve = detail["joint_curves"][0]
        self.assertEqual(curve["nominal_bevel_angle_deg"], 37.5)
        self.assertGreater(curve["nominal_bevel_width_m"], 0)
        self.assertEqual(len(curve["bevel_band_faces"]), 2 * curve["point_count"])
        self.assertEqual(curve["saddle_weld_path_xyz_m"], curve["points_xyz_m"])
        self.assertTrue(all(m["removed_triangle_count"] > 0 for m in detail["member_meshes"]))

    def test_invalid_bevel_angle_is_rejected(self):
        from engineering_validation.benchmarks.tubular_joint_mesh import build_tubular_joint_detail
        with self.assertRaises(ValueError):
            build_tubular_joint_detail((0, 0, 0), self._three_member_joint(), bevel_angle_deg=90)

    def test_trimmed_mesh_rejects_nonpositive_wall_thickness(self):
        from engineering_validation.benchmarks.tubular_joint_mesh import trimmed_tubular_member_mesh
        with self.assertRaises(ValueError):
            trimmed_tubular_member_mesh((0, 0, 0), (0, 0, 2), 1.0, 0.0, [])


if __name__ == "__main__":
    unittest.main()
