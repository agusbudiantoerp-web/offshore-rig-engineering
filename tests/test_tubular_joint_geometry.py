import math
import unittest

from engineering_validation.geometry.tubular_joint_geometry import (
    build_tubular_joint_geometry,
    member_local_frame,
)


class TubularJointGeometryTests(unittest.TestCase):
    def setUp(self):
        self.joints = [
            {"joint_id": "J0", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "JX", "x_m": 5.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "JY", "x_m": 0.0, "y_m": 5.0, "z_m": 0.0},
        ]
        self.profiles = [
            {"profile_id": "P1", "section_shape": "PIPE",
             "outer_diameter_m": 2.0, "wall_thickness_m": 0.1},
        ]
        self.members = [
            {"member_id": "MX", "start_joint": "J0", "end_joint": "JX", "profile_id": "P1"},
            {"member_id": "MY", "start_joint": "J0", "end_joint": "JY", "profile_id": "P1"},
        ]

    def test_local_frame_is_orthonormal_and_outward_from_selected_joint(self):
        frame = member_local_frame(self.joints, self.members[0], at_joint="J0", profiles=self.profiles)
        self.assertEqual(frame["axis"], (1.0, 0.0, 0.0))
        for vector in (frame["axis"], frame["local_y"], frame["local_z"]):
            self.assertAlmostEqual(sum(v*v for v in vector), 1.0, places=10)
        self.assertAlmostEqual(sum(a*b for a,b in zip(frame["axis"], frame["local_y"])), 0.0, places=10)
        self.assertAlmostEqual(sum(a*b for a,b in zip(frame["axis"], frame["local_z"])), 0.0, places=10)
        self.assertAlmostEqual(sum(a*b for a,b in zip(frame["local_y"], frame["local_z"])), 0.0, places=10)
        self.assertAlmostEqual(frame["outer_radius_m"], 1.0)
        self.assertAlmostEqual(frame["inner_radius_m"], 0.9)

    def test_named_global_local_y_reference_matches_canonical_model_convention(self):
        member = dict(self.members[0], local_y_reference="GLOBAL_Z", section_roll_deg=0.0)
        frame = member_local_frame(self.joints, member, at_joint="J0", profiles=self.profiles)
        self.assertEqual(frame["local_y"], (0.0, 0.0, 1.0))
        self.assertEqual(frame["local_z"], (0.0, -1.0, 0.0))
        vertical_joints = [
            {"joint_id": "V0", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "V1", "x_m": 0.0, "y_m": 0.0, "z_m": 5.0},
        ]
        vertical = {"member_id": "V", "start_joint": "V0", "end_joint": "V1",
                    "profile_id": "P1", "local_y_reference": "GLOBAL_Z"}
        vertical_frame = member_local_frame(vertical_joints, vertical, at_joint="V0", profiles=self.profiles)
        self.assertEqual(vertical_frame["local_y"], (0.0, 1.0, 0.0))

    def test_perpendicular_equal_cylinders_have_expected_analytic_intersection_point(self):
        result = build_tubular_joint_geometry(
            self.joints, self.members, self.profiles, "J0", samples=720
        )
        pair = result["member_pairs"][0]
        points = pair["curves"]["OUTER_A__OUTER_B"]
        self.assertTrue(pair["intersection_found"])
        self.assertGreater(len(points), 100)
        target = min(points, key=lambda p: math.dist(p["xyz_m"], (1.0, 1.0, 0.0)))
        # For equal unit-radius cylinders on perpendicular axes through the
        # origin, (1, 1, 0) lies on both outer surfaces.
        for actual, expected in zip(target["xyz_m"], (1.0, 1.0, 0.0)):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertLess(pair["max_outer_outer_residual_m"], 1e-8)

    def test_inner_and_outer_surface_pairs_are_returned(self):
        result = build_tubular_joint_geometry(
            self.joints, self.members, self.profiles, "J0", samples=360
        )
        curves = result["member_pairs"][0]["curves"]
        self.assertEqual(set(curves), {
            "OUTER_A__OUTER_B", "OUTER_A__INNER_B",
            "INNER_A__OUTER_B", "INNER_A__INNER_B",
        })
        self.assertFalse(result["boolean_trimmed_solids_generated"])
        self.assertFalse(result["fabrication_cut_geometry_verified"])

    def test_eccentric_joint_offsets_shift_member_origin_and_intersection(self):
        baseline = build_tubular_joint_geometry(
            self.joints, self.members, self.profiles, "J0", samples=720
        )
        offset = build_tubular_joint_geometry(
            self.joints, self.members, self.profiles, "J0", samples=720,
            joint_end_offsets_m={"MY": (0.0, 0.0, 0.25)},
        )
        self.assertFalse(baseline["eccentric_or_offset_joint"])
        self.assertTrue(offset["eccentric_or_offset_joint"])
        frame = next(row for row in offset["frames"] if row["member_id"] == "MY")
        self.assertEqual(frame["origin_m"], (0.0, 0.0, 0.25))
        self.assertEqual(frame["joint_end_offset_m"], (0.0, 0.0, 0.25))
        self.assertNotEqual(
            baseline["member_pairs"][0]["curves"]["OUTER_A__OUTER_B"],
            offset["member_pairs"][0]["curves"]["OUTER_A__OUTER_B"],
        )
        self.assertTrue(offset["member_pairs"][0]["intersection_found"])
        self.assertLess(offset["member_pairs"][0]["max_outer_outer_residual_m"], 1e-8)
        self.assertEqual(offset["geometry_validation_status"], "OFFSET SADDLE SOLID REVIEW")

    def test_offset_joint_boolean_solid_is_generated_but_remains_review_required(self):
        result = build_tubular_joint_geometry(
            self.joints, self.members, self.profiles, "J0",
            build_solids=True, joint_end_offsets_m={"MY": (0.0, 0.0, 0.25)},
        )
        self.assertTrue(result["eccentric_or_offset_joint"])
        self.assertTrue(result["boolean_trimmed_solids_generated"])
        self.assertFalse(result["bevel_preparation_applied"])
        self.assertEqual(
            result["solid_geometry"]["joint_end_offsets_m"]["MY"],
            [0.0, 0.0, 0.25],
        )
        self.assertEqual(result["solid_geometry"]["independent_bevel_checks"], [])
        self.assertIn("OFFSET SADDLE SOLID", result["geometry_validation_status"])
        self.assertIn(
            result["solid_geometry"]["independent_saddle_checks"][0]["validation_status"],
            {"PASS", "REVIEW REQUIRED"},
        )

    def test_offset_verification_matrix_covers_xyz_and_combined_axes(self):
        cases = {
            "X": (0.05, 0.0, 0.0),
            "Y": (0.0, 0.05, 0.0),
            "Z": (0.0, 0.0, 0.05),
            "XYZ": (0.03, -0.04, 0.05),
        }
        for label, vector in cases.items():
            with self.subTest(offset_case=label):
                result = build_tubular_joint_geometry(
                    self.joints, self.members, self.profiles, "J0",
                    samples=720, joint_end_offsets_m={"MY": vector},
                )
                frame = next(row for row in result["frames"] if row["member_id"] == "MY")
                self.assertEqual(frame["joint_end_offset_m"], vector)
                self.assertEqual(frame["origin_m"], vector)
                self.assertTrue(result["eccentric_or_offset_joint"])
                pair = result["member_pairs"][0]
                self.assertTrue(pair["intersection_found"])
                self.assertLess(pair["max_outer_outer_residual_m"], 1e-8)

    def test_offset_intersection_remains_well_conditioned_across_brace_inclinations(self):
        for angle_deg in (30.0, 45.0, 60.0, 120.0, 135.0, 150.0):
            with self.subTest(brace_angle_deg=angle_deg):
                angle = math.radians(angle_deg)
                joints = [
                    {"joint_id": "J0", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
                    {"joint_id": "JLEG", "x_m": 0.0, "y_m": 0.0, "z_m": 5.0},
                    {"joint_id": "JBRACE", "x_m": 5.0 * math.sin(angle),
                     "y_m": 0.0, "z_m": 5.0 * math.cos(angle)},
                ]
                members = [
                    {"member_id": "LEG-01", "member_type": "LEG",
                     "start_joint": "J0", "end_joint": "JLEG", "profile_id": "P1"},
                    {"member_id": "BRACE-01", "member_type": "BRACE",
                     "start_joint": "J0", "end_joint": "JBRACE", "profile_id": "P1"},
                ]
                result = build_tubular_joint_geometry(
                    joints, members, self.profiles, "J0", samples=720,
                    joint_end_offsets_m={"BRACE-01": (0.0, 0.025, 0.0)},
                )
                pair = result["member_pairs"][0]
                self.assertTrue(pair["intersection_found"])
                self.assertGreater(pair["outer_outer_point_count"], 0)
                self.assertLess(pair["max_outer_outer_residual_m"], 1e-8)
                self.assertTrue(result["eccentric_or_offset_joint"])

    def test_three_member_offset_joint_requires_and_honours_explicit_chord(self):
        joints = self.joints + [
            {"joint_id": "JZ", "x_m": 0.0, "y_m": 0.0, "z_m": 5.0},
            {"joint_id": "JB", "x_m": 3.5355339059, "y_m": 0.0, "z_m": 3.5355339059},
            {"joint_id": "JH", "x_m": 0.0, "y_m": 4.0, "z_m": 0.0},
        ]
        members = [
            {"member_id": "LEG-01", "member_type": "LEG",
             "start_joint": "J0", "end_joint": "JZ", "profile_id": "P1"},
            {"member_id": "BRACE-01", "member_type": "BRACE",
             "start_joint": "J0", "end_joint": "JB", "profile_id": "P1"},
            {"member_id": "HORZ-01", "member_type": "HORIZONTAL",
             "start_joint": "J0", "end_joint": "JH", "profile_id": "P1"},
        ]
        offsets = {
            "BRACE-01": (0.04, 0.02, 0.0),
            "HORZ-01": (0.0, 0.0, 0.03),
        }
        with self.assertRaisesRegex(ValueError, "select chord_member_id explicitly"):
            build_tubular_joint_geometry(
                joints, members, self.profiles, "J0",
                joint_end_offsets_m=offsets,
            )
        result = build_tubular_joint_geometry(
            joints, members, self.profiles, "J0",
            chord_member_id="LEG-01", joint_end_offsets_m=offsets,
        )
        self.assertEqual(result["chord_member_id"], "LEG-01")
        self.assertEqual(len(result["member_pairs"]), 3)
        self.assertEqual(
            {frame["member_id"] for frame in result["frames"]},
            {"LEG-01", "BRACE-01", "HORZ-01"},
        )
        for member_id, vector in offsets.items():
            frame = next(row for row in result["frames"] if row["member_id"] == member_id)
            self.assertEqual(frame["joint_end_offset_m"], vector)
            self.assertEqual(frame["origin_m"], vector)
        self.assertTrue(all(pair["intersection_found"] for pair in result["member_pairs"]))
        self.assertTrue(all(
            pair["max_outer_outer_residual_m"] < 1e-8
            for pair in result["member_pairs"]
        ))

    def test_invalid_or_nonincident_joint_offsets_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "finite 3-vector"):
            build_tubular_joint_geometry(
                self.joints, self.members, self.profiles, "J0",
                joint_end_offsets_m={"MY": (0.0, float("nan"), 0.0)},
            )
        with self.assertRaisesRegex(ValueError, "non-incident members"):
            build_tubular_joint_geometry(
                self.joints, self.members, self.profiles, "J0",
                joint_end_offsets_m={"OTHER": (0.0, 0.0, 0.1)},
            )

    def test_non_pipe_and_parallel_axes_are_rejected(self):
        bad_profiles = [{"profile_id": "P1", "section_shape": "BOX",
                         "section_width_m": 1.0, "section_depth_m": 1.0,
                         "wall_thickness_m": 0.1}]
        with self.assertRaisesRegex(ValueError, "must have PIPE"):
            build_tubular_joint_geometry(self.joints, self.members, bad_profiles, "J0")
        parallel_joints = [
            {"joint_id":"J0","x_m":0,"y_m":0,"z_m":0},
            {"joint_id":"J1","x_m":5,"y_m":0,"z_m":0},
            {"joint_id":"J2","x_m":10,"y_m":0,"z_m":0},
        ]
        parallel_members = [
            {"member_id":"A","start_joint":"J0","end_joint":"J1","profile_id":"P1"},
            {"member_id":"B","start_joint":"J0","end_joint":"J2","profile_id":"P1"},
        ]
        with self.assertRaisesRegex(ValueError, "Near-parallel"):
            build_tubular_joint_geometry(parallel_joints, parallel_members, self.profiles, "J0")

    def test_invalid_wall_and_sample_count_are_rejected(self):
        bad = [dict(self.profiles[0], wall_thickness_m=1.0)]
        with self.assertRaisesRegex(ValueError, "OD > 2t"):
            build_tubular_joint_geometry(self.joints, self.members, bad, "J0")
        with self.assertRaisesRegex(ValueError, "samples"):
            build_tubular_joint_geometry(self.joints, self.members, self.profiles, "J0", samples=12)


if __name__ == "__main__":
    unittest.main()
