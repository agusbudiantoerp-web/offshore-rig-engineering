import unittest
import numpy as np

from engineering_validation.geometry.fem_geometric_stiffness import (
    beam_column_geometric_stiffness_2d,
)


class BeamColumnGeometricStiffnessTests(unittest.TestCase):
    def test_matrix_matches_independent_closed_form_coefficients(self):
        length = 4.0
        axial = -120000.0  # compression is negative
        expected = axial / (30.0 * length) * np.array([
            [36.0, 3.0*length, -36.0, 3.0*length],
            [3.0*length, 4.0*length**2, -3.0*length, -length**2],
            [-36.0, -3.0*length, 36.0, -3.0*length],
            [3.0*length, -length**2, -3.0*length, 4.0*length**2],
        ])
        actual = beam_column_geometric_stiffness_2d(length, axial)
        np.testing.assert_allclose(actual, expected, rtol=0.0, atol=1e-12)

    def test_matrix_is_symmetric_and_scales_linearly_with_axial_force(self):
        base = beam_column_geometric_stiffness_2d(3.0, 50000.0)
        doubled = beam_column_geometric_stiffness_2d(3.0, 100000.0)
        np.testing.assert_allclose(base, base.T, atol=1e-12)
        np.testing.assert_allclose(doubled, 2.0*base, rtol=1e-13, atol=1e-12)

    def test_tension_and_compression_have_opposite_signs(self):
        tension = beam_column_geometric_stiffness_2d(2.0, 100000.0)
        compression = beam_column_geometric_stiffness_2d(2.0, -100000.0)
        np.testing.assert_allclose(compression, -tension, atol=1e-12)
        self.assertGreater(np.linalg.norm(tension), 0.0)

    def test_zero_axial_force_returns_zero_matrix(self):
        result = beam_column_geometric_stiffness_2d(2.0, 0.0)
        np.testing.assert_array_equal(result, np.zeros((4, 4)))

    def test_invalid_length_and_nonfinite_force_are_rejected(self):
        for length in (0.0, -1.0, float("nan"), float("inf")):
            with self.subTest(length=length):
                with self.assertRaises(ValueError):
                    beam_column_geometric_stiffness_2d(length, 1.0)
        for axial in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(axial=axial):
                with self.assertRaises(ValueError):
                    beam_column_geometric_stiffness_2d(1.0, axial)


if __name__ == "__main__":
    unittest.main()
