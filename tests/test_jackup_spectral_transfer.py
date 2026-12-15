import math
import unittest

from engineering_validation.jackup_spectral_transfer import (
    morison_inertia_transfer_per_elevation,
    sdof_displacement_transfer_from_elevation,
)


class JackupSpectralTransferTests(unittest.TestCase):
    def test_full_depth_morison_transfer_matches_analytical_integral(self):
        omega, k, rho, diameter, cm, legs = 1.7, 0.12, 1.99, 12.0, 2.0, 3
        actual = morison_inertia_transfer_per_elevation(
            omega, k, rho, diameter, cm, leg_count=legs
        )
        expected = legs * rho * cm * math.pi * diameter**2 / 4 * omega**2 / k
        self.assertAlmostEqual(actual, expected, places=12)

    def test_deep_water_limit_uses_omega_squared_over_k_equal_to_g(self):
        omega, gravity = 0.8, 32.2
        k = omega**2 / gravity
        transfer = morison_inertia_transfer_per_elevation(
            omega, k, 1.99, 12.0, 2.0, leg_count=3
        )
        expected = 3 * 1.99 * 2.0 * math.pi * 12.0**2 / 4 * gravity
        self.assertAlmostEqual(transfer, expected, places=10)

    def test_sdof_transfer_has_expected_complex_dynamic_stiffness(self):
        actual = sdof_displacement_transfer_from_elevation(1200, 2, 10, 100, 4)
        self.assertEqual(actual, 1200 / complex(60, 8))

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            morison_inertia_transfer_per_elevation(0, 1, 1, 1, 2)
        with self.assertRaises(ValueError):
            sdof_displacement_transfer_from_elevation(1, 1, 1, 1, -1)


if __name__ == "__main__":
    unittest.main()
