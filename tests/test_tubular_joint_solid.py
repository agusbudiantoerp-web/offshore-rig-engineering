import unittest

from engineering_validation.benchmarks.tubular_joint_solid import (
    build_watertight_tubular_joint,
    evaluate_bevel_reference,
)


class TubularJointSolidTests(unittest.TestCase):
    def setUp(self):
        self.members = [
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

    def test_two_member_joint_produces_watertight_positive_volume_solids(self):
        result = build_watertight_tubular_joint(
            (0, 0, 0), self.members[:2], bevel_angle_deg=35.0,
            circumferential_sections=48,
        )
        self.assertEqual(result["design_status"], "REVIEW REQUIRED")
        self.assertEqual(len(result["member_solids"]), 2)
        for solid in result["member_solids"]:
            self.assertTrue(solid["is_watertight"])
            self.assertTrue(solid["is_winding_consistent"])
            self.assertGreater(solid["volume_m3"], 0.0)

    def test_three_member_joint_has_independent_saddle_and_bevel_checks(self):
        result = build_watertight_tubular_joint(
            (0, 0, 0), self.members, bevel_angle_deg=37.5,
            circumferential_sections=48,
        )
        self.assertEqual(result["chord_member_id"], "LEG-01")
        self.assertEqual(len(result["member_solids"]), 3)
        self.assertEqual(len(result["independent_saddle_checks"]), 2)
        self.assertEqual(len(result["independent_bevel_checks"]), 2)
        for check in result["independent_saddle_checks"]:
            self.assertEqual(check["validation_status"], "PASS")
            self.assertLessEqual(
                check["max_chord_surface_residual_m"], check["tolerance_m"]
            )
        for check in result["independent_bevel_checks"]:
            self.assertEqual(check["validation_status"], "PASS")
            self.assertLess(check["absolute_residual_m"], 1e-10)
        self.assertTrue(all(item["is_watertight"] for item in result["member_solids"]))
        self.assertEqual(result["design_status"], "REVIEW REQUIRED")

    def test_saddle_bevel_has_closed_cutter_root_face_gap_and_cad_reference(self):
        result = build_watertight_tubular_joint(
            (0, 0, 0), self.members[:2], bevel_angle_deg=45.0,
            circumferential_sections=48, root_face_m=0.003, root_gap_m=0.002,
        )
        bevel = result["independent_bevel_checks"][0]
        self.assertTrue(bevel["bevel_cutter_is_watertight"])
        self.assertAlmostEqual(bevel["root_face_m"], 0.003)
        self.assertAlmostEqual(bevel["root_gap_m"], 0.002)
        self.assertGreater(bevel["bevel_run_m"], 0.0)
        self.assertGreater(bevel["bevel_surface_point_count"], 100)
        self.assertIn("difference()", result["openscad_reference_scad"])
        self.assertIn("polyhedron(", result["openscad_reference_scad"])
        self.assertIn("BRACE_01_reference", result["openscad_reference_scad"])
        self.assertEqual(result["design_status"], "REVIEW REQUIRED")

    def test_multiple_brace_angles_keep_geometry_checks_and_cad_reference(self):
        angled = [
            {"member_id": "LEG-01", "kind": "LEG",
             "start_xyz_m": (0, 0, -5), "end_xyz_m": (0, 0, 0),
             "diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"member_id": "BRACE-ANGLE", "kind": "DIAGONAL",
             "start_xyz_m": (0, 0, 0), "end_xyz_m": (4, 0, 3),
             "diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        for angle in (30.0, 45.0, 60.0):
            result = build_watertight_tubular_joint(
                (0, 0, 0), angled, bevel_angle_deg=angle,
                circumferential_sections=48, root_face_m=0.002, root_gap_m=0.001,
            )
            self.assertTrue(all(item["is_watertight"] for item in result["member_solids"]))
            self.assertTrue(result["independent_bevel_checks"][0]["bevel_cutter_is_watertight"])
            self.assertEqual(result["design_status"], "REVIEW REQUIRED")
            self.assertIn("BRACE_ANGLE_reference", result["openscad_reference_scad"])

    def test_bevel_reference_rejects_invalid_angle_and_wall(self):
        with self.assertRaises(ValueError):
            evaluate_bevel_reference(0.04, 90.0)
        with self.assertRaises(ValueError):
            evaluate_bevel_reference(0.0, 35.0)

    def test_parallel_member_axes_rejected_for_isolated_saddle_reference(self):
        members = [
            {"member_id": "LEG", "kind": "LEG",
             "start_xyz_m": (0, 0, -4), "end_xyz_m": (0, 0, 0),
             "diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"member_id": "PARALLEL", "kind": "DIAGONAL",
             "start_xyz_m": (0, 0, 0), "end_xyz_m": (0, 0, 4),
             "diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        with self.assertRaises(ValueError):
            build_watertight_tubular_joint((0, 0, 0), members, circumferential_sections=48)


if __name__ == "__main__":
    unittest.main()
