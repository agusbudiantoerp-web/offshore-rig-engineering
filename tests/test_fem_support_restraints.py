import unittest

from engineering_validation.geometry.fem_support_restraints import (
    SUPPORT_PRESETS,
    build_support_restraints,
    assess_rigid_body_stability,
)


class FemSupportRestraintTests(unittest.TestCase):
    def test_unassigned_joints_remain_free_without_inference(self):
        joints = [{"joint_id": "A", "x_m": 0, "y_m": 0, "z_m": 0},
                  {"joint_id": "B", "x_m": 0, "y_m": 0, "z_m": 5}]
        rows = build_support_restraints(joints)
        self.assertEqual([row["joint_id"] for row in rows], ["A", "B"])
        for row in rows:
            self.assertFalse(any(row[dof] for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ")))

    def test_support_presets_map_to_fem_dof_order(self):
        for support_type, expected in (
            ("FREE", (False, False, False, False, False, False)),
            ("PINNED", (True, True, True, False, False, False)),
            ("FIXED", (True, True, True, True, True, True)),
            ("ROLLER_Z", (False, False, True, False, False, False)),
        ):
            with self.subTest(support_type=support_type):
                row = build_support_restraints([{"joint_id": "A"}], {"A": support_type})[0]
                self.assertEqual(tuple(row[dof] for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ")), expected)
                self.assertEqual(SUPPORT_PRESETS[support_type], expected)

    def test_support_assignments_are_case_insensitive(self):
        row = build_support_restraints([{"joint_id": "A"}], {"A": "pinned"})[0]
        self.assertTrue(row["UX"] and row["UY"] and row["UZ"])
        self.assertFalse(row["RX"] or row["RY"] or row["RZ"])

    def test_unknown_joint_and_support_type_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown joints"):
            build_support_restraints([{"joint_id": "A"}], {"B": "FIXED"})
        with self.assertRaisesRegex(ValueError, "Unsupported support type"):
            build_support_restraints([{"joint_id": "A"}], {"A": "SPRING"})

    def test_all_free_supports_leave_six_rigid_body_modes(self):
        joints = [{"joint_id": "A", "x_m": 0., "y_m": 0., "z_m": 0.},
                  {"joint_id": "B", "x_m": 2., "y_m": 0., "z_m": 0.}]
        result = assess_rigid_body_stability(joints, {})
        self.assertEqual(result["rigid_body_constraint_rank"], 0)
        self.assertEqual(result["rigid_body_modes_remaining"], 6)
        self.assertFalse(result["kinematically_restrained"])

    def test_fixed_support_suppresses_six_rigid_body_modes(self):
        joints = [{"joint_id": "A", "x_m": 0., "y_m": 0., "z_m": 0.},
                  {"joint_id": "B", "x_m": 2., "y_m": 0., "z_m": 0.}]
        result = assess_rigid_body_stability(joints, {"A": SUPPORT_PRESETS["FIXED"]})
        self.assertEqual(result["rigid_body_constraint_rank"], 6)
        self.assertTrue(result["kinematically_restrained"])

    def test_single_pin_leaves_three_rigid_body_modes(self):
        joints = [{"joint_id": "A", "x_m": 0., "y_m": 0., "z_m": 0.}]
        restraints = {"A": (True, True, True, False, False, False)}
        result = assess_rigid_body_stability(joints, restraints)
        self.assertEqual(result["rigid_body_constraint_rank"], 3)
        self.assertEqual(result["rigid_body_modes_remaining"], 3)
        self.assertFalse(result["kinematically_restrained"])

    def test_support_assignment_survives_coordinate_edit_with_same_joint_id(self):
        edited_joints = [
            {"joint_id": "BASE_A", "x_m": 1.25, "y_m": -0.5, "z_m": 0.0},
            {"joint_id": "TOP_A", "x_m": 1.25, "y_m": -0.5, "z_m": 8.0},
        ]
        rows = build_support_restraints(edited_joints, {"BASE_A": "FIXED"})
        self.assertEqual(rows[0]["joint_id"], "BASE_A")
        self.assertTrue(all(rows[0][dof] for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ")))
        self.assertFalse(any(rows[1][dof] for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ")))

    def test_duplicate_or_missing_joint_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            build_support_restraints([{"joint_id": "A"}, {"joint_id": "A"}])
        with self.assertRaisesRegex(ValueError, "unique"):
            build_support_restraints([{}])


if __name__ == "__main__":
    unittest.main()
