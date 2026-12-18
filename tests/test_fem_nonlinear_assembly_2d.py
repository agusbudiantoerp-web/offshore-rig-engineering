import unittest
import numpy as np

from engineering_validation.geometry.fem_nonlinear_assembly_2d import (
    assemble_corotational_frame_2d,
)


class CorotationalGlobalAssembly2DTests(unittest.TestCase):
    def setUp(self):
        self.joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0},
            {"joint_id": "B", "x_m": 3.0, "y_m": 0.0},
            {"joint_id": "C", "x_m": 3.0, "y_m": 2.0},
        ]
        self.members = [
            {"member_id": "AB", "start_joint": "A", "end_joint": "B",
             "elastic_modulus_pa": 200e9, "area_m2": 0.012,
             "second_moment_m4": 8e-5},
            {"member_id": "BC", "start_joint": "B", "end_joint": "C",
             "elastic_modulus_pa": 200e9, "area_m2": 0.012,
             "second_moment_m4": 8e-5},
        ]

    def test_single_member_assembly_matches_element_result(self):
        from engineering_validation.geometry.fem_nonlinear_element_2d import (
            corotational_frame_internal_force_2d,
            corotational_frame_tangent_2d,
        )
        u = np.array([0.0, 0.0, 0.0, 0.003, 0.01, 0.02])
        result = assemble_corotational_frame_2d(
            self.joints[:2], self.members[:1], u
        )
        args = (np.array([[0.0, 0.0], [3.0, 0.0]]), u,
                200e9, 0.012, 8e-5)
        force = corotational_frame_internal_force_2d(*args)["internal_force_N_Nm"]
        tangent = corotational_frame_tangent_2d(*args)["tangent_global_N_per_m"]
        np.testing.assert_allclose(result["internal_force_global_N_Nm"], force)
        np.testing.assert_allclose(result["tangent_global_N_per_m"], tangent)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_shared_joint_assembly_superposes_member_contributions(self):
        u = np.array([0.0, 0.0, 0.0, 0.002, -0.003, 0.01,
                      0.004, 0.006, -0.02])
        result = assemble_corotational_frame_2d(self.joints, self.members, u)
        self.assertEqual(len(result["member_audit"]), 2)
        self.assertTrue(np.all(np.isfinite(result["tangent_global_N_per_m"])))
        np.testing.assert_allclose(
            result["tangent_global_N_per_m"],
            result["tangent_global_N_per_m"].T, rtol=0.0, atol=1e-5
        )
        # Internal member forces have zero resultant force and moment.
        f = result["internal_force_global_N_Nm"]
        self.assertAlmostEqual(f[0] + f[3] + f[6], 0.0, delta=1e-5)
        self.assertAlmostEqual(f[1] + f[4] + f[7], 0.0, delta=1e-5)
        # Moment equilibrium must use the current (deformed) nodal
        # positions because the internal nodal forces are evaluated there.
        xB = np.array([self.joints[1]["x_m"], self.joints[1]["y_m"]]) + u[3:5]
        xC = np.array([self.joints[2]["x_m"], self.joints[2]["y_m"]]) + u[6:8]
        moment = (f[2] + f[5] + f[8]
                  + xB[0]*f[4] - xB[1]*f[3]
                  + xC[0]*f[7] - xC[1]*f[6])
        self.assertAlmostEqual(moment, 0.0, delta=1e-4)

    def test_rigid_body_motion_has_zero_global_internal_force(self):
        angle = 0.23
        rotation = np.array([[np.cos(angle), -np.sin(angle)],
                             [np.sin(angle), np.cos(angle)]])
        translation = np.array([1.2, -0.7])
        u = np.zeros(9)
        for index, joint in enumerate(self.joints):
            old = np.array([joint["x_m"], joint["y_m"]])
            new = rotation @ old + translation
            u[3*index:3*index+2] = new-old
            u[3*index+2] = angle
        result = assemble_corotational_frame_2d(self.joints, self.members, u)
        np.testing.assert_allclose(
            result["internal_force_global_N_Nm"], np.zeros(9),
            atol=2e-4, rtol=0.0
        )

    def test_invalid_connectivity_and_displacement_are_rejected(self):
        with self.assertRaises(ValueError):
            assemble_corotational_frame_2d(self.joints, self.members, np.zeros(8))
        broken = [dict(self.members[0], end_joint="MISSING")]
        with self.assertRaises(ValueError):
            assemble_corotational_frame_2d(self.joints[:2], broken, np.zeros(6))
        duplicate = [self.members[0], dict(self.members[0])]
        with self.assertRaises(ValueError):
            assemble_corotational_frame_2d(self.joints[:2], duplicate, np.zeros(6))


if __name__ == "__main__":
    unittest.main()
