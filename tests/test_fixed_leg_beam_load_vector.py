import unittest
import numpy as np
from numpy.polynomial.legendre import leggauss

from engineering_validation.benchmarks.fixed_leg_beam_load_vector import (
    consistent_beam_load_vector_3d,
    local_beam_frame_3d,
)
from engineering_validation.benchmarks.fixed_leg_member_loads import member_morison_wrench


def quadrature_on_member(start, end, count=8):
    nodes, weights = leggauss(count)
    a = np.asarray(start, dtype=float)
    b = np.asarray(end, dtype=float)
    length = np.linalg.norm(b - a)
    xi = 0.5 * (nodes + 1.0)
    positions = a[None, :] + xi[:, None] * (b - a)[None, :]
    return positions, 0.5 * length * weights


class FixedLegBeamLoadVectorTests(unittest.TestCase):
    def test_uniform_axial_load_has_linear_end_forces(self):
        a = np.array([0., 0., 0.])
        b = np.array([4., 0., 0.])
        p, w = quadrature_on_member(a, b)
        q = np.tile([10., 0., 0.], (len(w), 1))
        result = consistent_beam_load_vector_3d(a, b, p, q, w)
        expected = np.zeros(12)
        expected[[0, 6]] = [20., 20.]
        np.testing.assert_allclose(result["local_load_vector"], expected, atol=1e-12)

    def test_uniform_local_y_load_has_hermite_end_shears_and_moments(self):
        a = np.array([0., 0., 0.])
        b = np.array([4., 0., 0.])
        p, w = quadrature_on_member(a, b)
        q = np.tile([0., 10., 0.], (len(w), 1))
        result = consistent_beam_load_vector_3d(a, b, p, q, w)
        expected = np.zeros(12)
        expected[[1, 5, 7, 11]] = [20., 40. / 3.0, 20., -40. / 3.0]
        np.testing.assert_allclose(result["local_load_vector"], expected, atol=1e-11)

    def test_uniform_local_z_load_uses_declared_ry_sign_convention(self):
        a = np.array([0., 0., 0.])
        b = np.array([4., 0., 0.])
        p, w = quadrature_on_member(a, b)
        q = np.tile([0., 0., 10.], (len(w), 1))
        result = consistent_beam_load_vector_3d(a, b, p, q, w)
        expected = np.zeros(12)
        expected[[2, 4, 8, 10]] = [20., -40. / 3.0, 20., 40. / 3.0]
        np.testing.assert_allclose(result["local_load_vector"], expected, atol=1e-11)

    def test_inclined_member_global_force_and_moment_equilibrium(self):
        a = np.array([2.0, -1.0, -8.0])
        b = np.array([5.0, 3.0, -2.0])
        frame = local_beam_frame_3d(a, b)
        rotation = frame["rotation_global_to_local"]
        p, w = quadrature_on_member(a, b, count=12)
        q_local = np.tile([0.0, 120.0, -75.0], (len(w), 1))
        q_global = q_local @ rotation
        result = consistent_beam_load_vector_3d(a, b, p, q_global, w)
        np.testing.assert_allclose(result["force_equilibrium_residual_N"], 0.0, atol=1e-10)
        np.testing.assert_allclose(result["moment_equilibrium_residual_Nm"], 0.0, atol=1e-9)

    def test_frame_is_orthonormal_and_right_handed_for_vertical_member(self):
        frame = local_beam_frame_3d(
            np.array([0., 0., -10.]), np.array([0., 0., 0.])
        )
        r = frame["rotation_global_to_local"]
        np.testing.assert_allclose(r @ r.T, np.eye(3), atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(r), 1.0, places=12)

    def test_rejects_quadrature_points_off_member_or_outside(self):
        a = np.array([0., 0., 0.])
        b = np.array([2., 0., 0.])
        with self.assertRaises(ValueError):
            consistent_beam_load_vector_3d(
                a, b, np.array([[1., 0.1, 0.]]), np.array([[0., 1., 0.]]),
                np.array([2.])
            )
        with self.assertRaises(ValueError):
            consistent_beam_load_vector_3d(
                a, b, np.array([[3., 0., 0.]]), np.array([[0., 1., 0.]]),
                np.array([2.])
            )

    def test_morison_quadrature_projects_to_consistent_beam_vector(self):
        start = np.array([0.0, 0.0, -20.0])
        end = np.array([0.0, 0.0, 0.0])
        wrench = member_morison_wrench(
            start, end, diameter=1.2, cd=1.0, cm=2.0, rho=1025.0,
            water_depth=20.0, time=0.0, wave_amplitude=2.0,
            omega=0.7, wave_number=0.04, quadrature_points=16,
        )
        self.assertEqual(wrench["sample_positions_global"].shape, (16, 3))
        self.assertEqual(wrench["distributed_forces_global"].shape, (16, 3))
        self.assertEqual(wrench["integration_weights_m"].shape, (16,))
        projected = consistent_beam_load_vector_3d(
            start, end, wrench["sample_positions_global"],
            wrench["distributed_forces_global"], wrench["integration_weights_m"],
        )
        np.testing.assert_allclose(
            projected["integrated_force_global_N"], wrench["force"],
            rtol=1e-12, atol=1e-8,
        )
        np.testing.assert_allclose(
            projected["force_equilibrium_residual_N"], 0.0, atol=1e-8,
        )
        np.testing.assert_allclose(
            projected["moment_equilibrium_residual_Nm"], 0.0, atol=1e-7,
        )

    def test_rejects_degenerate_member_and_invalid_weights(self):
        with self.assertRaises(ValueError):
            local_beam_frame_3d(np.zeros(3), np.zeros(3))
        a = np.array([0., 0., 0.])
        b = np.array([2., 0., 0.])
        with self.assertRaises(ValueError):
            consistent_beam_load_vector_3d(
                a, b, np.array([[1., 0., 0.]]), np.array([[0., 1., 0.]]),
                np.array([0.])
            )


if __name__ == "__main__":
    unittest.main()
