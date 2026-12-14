import math
import unittest

from engineering_validation.monopod_eigen_audit import (
    generalized_eigenvalues_2dof,
    normalized_characteristic_residual,
    inherited_monopod_matrices,
)


class MonopodEigenAuditTests(unittest.TestCase):
    def setUp(self):
        self.k11 = 3.4442126208e9
        self.k12 = -6.407919815644943e10
        self.k21 = -6.3697185216e10
        self.k22 = 2.986663191e12
        self.m11 = 6.15e8
        self.m22 = 8.8e11

    def test_independent_quadratic_roots_match_inherited_monopod_values(self):
        roots = generalized_eigenvalues_2dof(
            self.k11, self.k12, self.k21, self.k22, self.m11, self.m22
        )
        self.assertAlmostEqual(roots[0], 1.53758996, delta=2e-7)
        self.assertAlmostEqual(roots[1], 7.45669121, delta=2e-7)
        self.assertAlmostEqual(math.sqrt(roots[0]), 1.2400, delta=2e-4)
        self.assertAlmostEqual(math.sqrt(roots[1]), 2.7307, delta=2e-4)


    def test_reconstructs_matrix_from_notebook_primitive_parameters(self):
        mass, stiffness = inherited_monopod_matrices(
            soil_sliding_base_n_per_m=2.16e9,
            soil_rocking_base_nm=3.63e12,
            sliding_frequency_coefficient=0.0318,
            rocking_frequency_coefficient=0.137,
            evaluation_frequency_rad_s=1.24,
            structural_virtual_mass_kg=6.15e8,
            structural_actual_mass_kg=3.56e8,
            buoyant_mass_kg=2.59e8,
            virtual_inertia_kg_m2=8.8e11,
            actual_inertia_ratio=1.66,
            actual_mass_height_m=30.7,
            buoyant_mass_height_m=31.7,
            gravity_m_s2=9.81,
        )
        self.assertAlmostEqual(mass[0][0], self.m11, delta=1e-6)
        self.assertAlmostEqual(mass[1][1], self.m22, delta=1e-6)
        for actual, expected in zip(
            (stiffness[0][0], stiffness[0][1],
             stiffness[1][0], stiffness[1][1]),
            (self.k11, self.k12, self.k21, self.k22),
        ):
            self.assertAlmostEqual(actual, expected, delta=abs(expected)*1e-10)

    def test_roots_satisfy_characteristic_equation(self):
        roots = generalized_eigenvalues_2dof(
            self.k11, self.k12, self.k21, self.k22, self.m11, self.m22
        )
        for root in roots:
            residual = normalized_characteristic_residual(
                root, self.k11, self.k12, self.k21, self.k22,
                self.m11, self.m22,
            )
            self.assertLess(residual, 1e-12)

    def test_rejects_nonfinite_terms_and_nonpositive_mass(self):
        with self.assertRaises(ValueError):
            generalized_eigenvalues_2dof(
                math.nan, self.k12, self.k21, self.k22, self.m11, self.m22
            )
        with self.assertRaises(ValueError):
            generalized_eigenvalues_2dof(
                self.k11, self.k12, self.k21, self.k22, 0.0, self.m22
            )

    def test_rejects_complex_roots(self):
        with self.assertRaisesRegex(ValueError, "complex"):
            generalized_eigenvalues_2dof(1.0, 2.0, -2.0, 1.0, 1.0, 1.0)


if __name__ == "__main__":
    unittest.main()
