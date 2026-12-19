import unittest
import numpy as np

from engineering_validation.geometry.fem_nonlinear_element_2d import (
    corotational_frame_internal_force_2d,
    corotational_frame_tangent_2d,
)


class CorotationalFrameElement2DTests(unittest.TestCase):
    def setUp(self):
        self.coordinates = np.array([[0.0, 0.0], [3.0, 0.0]])
        self.E = 200.0e9
        self.area = 0.012
        self.inertia = 8.0e-5

    def force(self, displacement):
        return corotational_frame_internal_force_2d(
            self.coordinates, displacement, self.E, self.area, self.inertia
        )

    def tangent(self, displacement, step=1.0e-7):
        return corotational_frame_tangent_2d(
            self.coordinates, displacement, self.E, self.area, self.inertia,
            relative_step=step,
        )

    def test_rigid_translation_and_rotation_produce_zero_internal_force(self):
        angle = 0.37
        rotation = np.array([
            [np.cos(angle), -np.sin(angle)],
            [np.sin(angle), np.cos(angle)],
        ])
        translation = np.array([2.4, -1.7])
        moved = (rotation @ self.coordinates.T).T + translation
        displacement = np.zeros(6)
        displacement[:2] = moved[0] - self.coordinates[0]
        displacement[2] = angle
        displacement[3:5] = moved[1] - self.coordinates[1]
        displacement[5] = angle
        result = self.force(displacement)
        np.testing.assert_allclose(
            result["internal_force_N_Nm"], np.zeros(6), atol=2e-5, rtol=0.0
        )
        np.testing.assert_allclose(
            result["basic_deformations_m_rad"], np.zeros(3), atol=1e-12
        )

    def test_axial_force_is_recovered_from_current_element_extension(self):
        displacement = np.array([0.0, 0.0, 0.0, 0.003, 0.0, 0.0])
        result = self.force(displacement)
        expected = self.E * self.area / 3.0 * 0.003
        self.assertAlmostEqual(result["axial_force_N"], expected, delta=1e-5)
        self.assertEqual(
            result["axial_force_convention"],
            "TENSION_POSITIVE_COMPRESSION_NEGATIVE",
        )

    def test_internal_force_is_self_equilibrated(self):
        displacement = np.array([0.0, 0.0, 0.0, 0.012, 0.018, 0.025])
        force = self.force(displacement)["internal_force_N_Nm"]
        np.testing.assert_allclose(force[0] + force[3], 0.0, atol=1e-7)
        np.testing.assert_allclose(force[1] + force[4], 0.0, atol=1e-7)
        moment = (
            self.coordinates[0, 0] * force[1]
            - self.coordinates[0, 1] * force[0] + force[2]
            + (self.coordinates[1, 0] + displacement[3]) * force[4]
            - (self.coordinates[1, 1] + displacement[4]) * force[3]
            + force[5]
        )
        self.assertAlmostEqual(moment, 0.0, delta=1e-6)

    def test_tangent_is_symmetric_and_matches_independent_directional_difference(self):
        displacement = np.array([0.002, -0.004, 0.018, 0.021, 0.032, -0.011])
        tangent = self.tangent(displacement)["tangent_global_N_per_m"]
        np.testing.assert_allclose(tangent, tangent.T, rtol=0.0, atol=1e-7)

        direction = np.array([0.31, -0.22, 0.17, -0.13, 0.29, -0.19])
        direction[[0, 1, 3, 4]] *= 3.0
        h = 3.0e-6
        plus = displacement + h * direction
        minus = displacement - h * direction
        fp = self.force(plus)["internal_force_N_Nm"]
        fm = self.force(minus)["internal_force_N_Nm"]
        independent = (fp - fm) / (2.0*h)
        predicted = tangent @ direction
        relative_error = np.linalg.norm(predicted - independent) / max(
            1.0, np.linalg.norm(independent)
        )
        self.assertLess(relative_error, 2.0e-5)

    def test_zero_state_tangent_matches_linear_2d_frame_matrix(self):
        # Independent textbook Euler-Bernoulli 2D frame stiffness, local/global
        # axes coincide for this horizontal member.
        L = 3.0
        EA_L = self.E * self.area / L
        EI = self.E * self.inertia
        k = np.zeros((6, 6))
        k[0, 0] = k[3, 3] = EA_L
        k[0, 3] = k[3, 0] = -EA_L
        b = EI / L**3 * np.array([
            [12.0, 6.0*L, -12.0, 6.0*L],
            [6.0*L, 4.0*L**2, -6.0*L, 2.0*L**2],
            [-12.0, -6.0*L, 12.0, -6.0*L],
            [6.0*L, 2.0*L**2, -6.0*L, 4.0*L**2],
        ])
        k[np.ix_([1, 2, 4, 5], [1, 2, 4, 5])] = b
        actual = self.tangent(np.zeros(6), step=1.0e-7)[
            "tangent_global_N_per_m"
        ]
        relative_error = np.linalg.norm(actual-k) / np.linalg.norm(k)
        self.assertLess(relative_error, 1.0e-7)
        np.testing.assert_allclose(actual, k, rtol=1.0e-7, atol=1.0e-3)

    def test_zero_state_tangent_has_three_rigid_body_modes(self):
        tangent = self.tangent(np.zeros(6))["tangent_global_N_per_m"]
        eigenvalues = np.linalg.eigvalsh(tangent)
        self.assertEqual(np.count_nonzero(np.abs(eigenvalues) < 1e-3), 3)
        self.assertGreater(eigenvalues[-1], 0.0)

    def test_zero_state_rigid_modes_are_stable_across_tangent_steps(self):
        for step in (1.0e-7, 3.0e-7, 1.0e-6):
            with self.subTest(relative_step=step):
                tangent = self.tangent(np.zeros(6), step=step)["tangent_global_N_per_m"]
                eigenvalues = np.linalg.eigvalsh(tangent)
                self.assertEqual(np.count_nonzero(np.abs(eigenvalues) < 1e-3), 3)
                self.assertGreater(eigenvalues[-1], 0.0)

    def test_invalid_and_collapsed_geometry_is_rejected(self):
        with self.assertRaises(ValueError):
            self.force(np.zeros(5))
        with self.assertRaises(ValueError):
            corotational_frame_internal_force_2d(
                [[0.0, 0.0], [0.0, 0.0]], np.zeros(6),
                self.E, self.area, self.inertia,
            )
        with self.assertRaises(ValueError):
            self.force(np.array([0.0, 0.0, 0.0, -3.0, 0.0, 0.0]))
        with self.assertRaises(ValueError):
            corotational_frame_tangent_2d(
                self.coordinates, np.zeros(6), self.E, self.area,
                self.inertia, relative_step=0.1,
            )

    def test_audit_status_is_never_a_safety_approval(self):
        force = self.force(np.zeros(6))
        tangent = self.tangent(np.zeros(6))
        self.assertEqual(force["engineering_status"], "REVIEW REQUIRED")
        self.assertEqual(tangent["engineering_status"], "REVIEW REQUIRED")


    def test_rotated_element_force_and_tangent_are_covariant(self):
        angle = 0.61
        rotation = np.array([
            [np.cos(angle), -np.sin(angle)],
            [np.sin(angle), np.cos(angle)],
        ])
        coordinates = (rotation @ self.coordinates.T).T
        displacement = np.array([0.002, -0.004, 0.018, 0.021, 0.032, -0.011])
        rotated_displacement = displacement.copy()
        for start in (0, 3):
            rotated_displacement[start:start+2] = rotation @ displacement[start:start+2]

        transform = np.zeros((6, 6))
        for start in (0, 3):
            transform[start:start+2, start:start+2] = rotation
        transform[2, 2] = transform[5, 5] = 1.0

        base_force = self.force(displacement)["internal_force_N_Nm"]
        rotated_force = corotational_frame_internal_force_2d(
            coordinates, rotated_displacement, self.E, self.area, self.inertia
        )["internal_force_N_Nm"]
        np.testing.assert_allclose(
            rotated_force, transform @ base_force, rtol=2e-8, atol=2e-4
        )

        base_tangent = self.tangent(displacement)["tangent_global_N_per_m"]
        rotated_tangent = corotational_frame_tangent_2d(
            coordinates, rotated_displacement, self.E, self.area, self.inertia
        )["tangent_global_N_per_m"]
        expected = transform @ base_tangent @ transform.T
        relative_error = np.linalg.norm(rotated_tangent-expected) / np.linalg.norm(expected)
        self.assertLess(relative_error, 2e-6)

    def test_directional_tangent_error_is_bounded_over_independent_step_sizes(self):
        displacement = np.array([0.002, -0.004, 0.018, 0.021, 0.032, -0.011])
        direction = np.array([0.31, -0.22, 0.17, -0.13, 0.29, -0.19])
        direction[[0, 1, 3, 4]] *= 3.0
        tangent = self.tangent(displacement, step=1.0e-7)["tangent_global_N_per_m"]
        predicted = tangent @ direction
        errors = []
        for h in (1.0e-4, 3.0e-5, 1.0e-5):
            fp = self.force(displacement+h*direction)["internal_force_N_Nm"]
            fm = self.force(displacement-h*direction)["internal_force_N_Nm"]
            reference = (fp-fm)/(2.0*h)
            errors.append(np.linalg.norm(predicted-reference) / max(1.0, np.linalg.norm(reference)))
        self.assertLess(max(errors), 2.0e-5)


    def test_analytical_tangent_is_raw_symmetric_without_post_symmetrization(self):
        # Check the actual returned matrix; the implementation must not hide
        # an inconsistent Hessian by averaging K with K.T.
        cases = [
            (0.0, np.array([0.001, -0.002, 0.013, 0.018, 0.021, -0.009])),
            (0.71, np.array([-0.002, 0.004, -0.021, 0.014, -0.017, 0.016])),
            (-1.13, np.array([0.003, 0.006, 0.034, -0.012, 0.028, -0.025])),
        ]
        for angle, displacement in cases:
            with self.subTest(angle=angle):
                rotation = np.array([
                    [np.cos(angle), -np.sin(angle)],
                    [np.sin(angle), np.cos(angle)],
                ])
                coordinates = (rotation @ self.coordinates.T).T
                result = corotational_frame_tangent_2d(
                    coordinates, displacement, self.E, self.area, self.inertia
                )
                K = result["tangent_global_N_per_m"]
                asymmetry = np.linalg.norm(K-K.T) / max(1.0, np.linalg.norm(K))
                self.assertLess(asymmetry, 2.0e-14)
                self.assertFalse(result["symmetrized_roundoff"])

    def test_tangent_matches_independent_force_jacobian_for_tension_compression_and_large_rotation(self):
        # Local displacement patterns are rotated with the initial member.
        # Positive/negative axial extensions cover tension and compression;
        # the final case includes substantial transverse displacement and
        # end rotations while remaining away from chord collapse.
        cases = [
            (0.0, 0.018, 0.10, -0.06),
            (0.83, -0.024, -0.14, 0.09),
            (-1.07, 0.009, 0.42, -0.31),
            (2.21, -0.012, -0.36, 0.27),
        ]
        for angle, axial, transverse, end_rotation in cases:
            with self.subTest(angle=angle, axial=axial, transverse=transverse):
                rotation = np.array([
                    [np.cos(angle), -np.sin(angle)],
                    [np.sin(angle), np.cos(angle)],
                ])
                coordinates = (rotation @ self.coordinates.T).T
                local_u = np.array([
                    0.0, 0.0, 0.0,
                    axial, transverse, end_rotation,
                ])
                displacement = np.zeros(6)
                displacement[3:5] = rotation @ local_u[3:5]
                displacement[5] = local_u[5]
                K = corotational_frame_tangent_2d(
                    coordinates, displacement, self.E, self.area, self.inertia
                )["tangent_global_N_per_m"]
                independent = np.zeros((6, 6))
                for j in range(6):
                    h = 2.0e-6 if j % 3 == 2 else 6.0e-6
                    plus, minus = displacement.copy(), displacement.copy()
                    plus[j] += h
                    minus[j] -= h
                    fp = corotational_frame_internal_force_2d(
                        coordinates, plus, self.E, self.area, self.inertia
                    )["internal_force_N_Nm"]
                    fm = corotational_frame_internal_force_2d(
                        coordinates, minus, self.E, self.area, self.inertia
                    )["internal_force_N_Nm"]
                    independent[:, j] = (fp-fm)/(2.0*h)
                error = np.linalg.norm(K-independent)/np.linalg.norm(independent)
                self.assertLess(error, 5.0e-7)
                axial_force = corotational_frame_internal_force_2d(
                    coordinates, displacement, self.E, self.area, self.inertia
                )["axial_force_N"]
                expected_axial_force = (
                    self.E * self.area / 3.0
                    * (np.linalg.norm(
                        coordinates[1] + displacement[3:5]
                        - coordinates[0] - displacement[0:2]
                    ) - 3.0)
                )
                self.assertAlmostEqual(
                    axial_force, expected_axial_force, delta=2.0e-5
                )

    def test_basic_deformation_jacobian_matches_independent_difference(self):
        displacement = np.array([0.004, -0.007, 0.031, 0.026, 0.041, -0.019])
        result = self.force(displacement)
        B = result["deformation_jacobian"]
        independent = np.zeros((3, 6))
        h = 2.0e-7
        for j in range(6):
            plus = displacement.copy()
            minus = displacement.copy()
            plus[j] += h
            minus[j] -= h
            qp = self.force(plus)["basic_deformations_m_rad"]
            qm = self.force(minus)["basic_deformations_m_rad"]
            independent[:, j] = (qp - qm) / (2.0*h)
        np.testing.assert_allclose(B, independent, rtol=2.0e-7, atol=2.0e-8)

    def test_analytical_tangent_matches_independent_full_force_jacobian(self):
        angle = 0.43
        rotation = np.array([
            [np.cos(angle), -np.sin(angle)],
            [np.sin(angle), np.cos(angle)],
        ])
        coordinates = (rotation @ self.coordinates.T).T + np.array([17.0, -9.0])
        displacement = np.array([0.003, -0.006, 0.027, 0.024, 0.038, -0.016])
        actual = corotational_frame_tangent_2d(
            coordinates, displacement, self.E, self.area, self.inertia
        )
        self.assertEqual(
            actual["method"],
            "ANALYTICAL_CONSISTENT_TANGENT_FROM_BASIC_ENERGY",
        )
        self.assertFalse(actual["symmetrized_roundoff"])
        independent = np.zeros((6, 6))
        for j in range(6):
            h = 2.0e-6 if j % 3 == 2 else 2.0e-6 * 3.0
            plus = displacement.copy()
            minus = displacement.copy()
            plus[j] += h
            minus[j] -= h
            fp = corotational_frame_internal_force_2d(
                coordinates, plus, self.E, self.area, self.inertia
            )["internal_force_N_Nm"]
            fm = corotational_frame_internal_force_2d(
                coordinates, minus, self.E, self.area, self.inertia
            )["internal_force_N_Nm"]
            independent[:, j] = (fp - fm) / (2.0*h)
        relative_error = np.linalg.norm(
            actual["tangent_global_N_per_m"] - independent
        ) / np.linalg.norm(independent)
        self.assertLess(relative_error, 2.0e-7)
        np.testing.assert_allclose(
            actual["tangent_global_N_per_m"],
            actual["tangent_global_N_per_m"].T,
            rtol=0.0, atol=1.0e-8,
        )


if __name__ == "__main__":
    unittest.main()
