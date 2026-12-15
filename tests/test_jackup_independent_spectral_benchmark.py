import unittest
import numpy as np

from engineering_validation.benchmarks.jackup_independent_spectral_benchmark import (
    full_depth_morison_force_per_elevation,
    integrate_spectral_variance,
    independent_jackup_benchmark,
    finite_depth_wave_number,
    independent_jackup_finite_depth_benchmark,
    pm_elevation_spectrum,
    sdof_x_over_eta,
)


class IndependentJackupBenchmarkTests(unittest.TestCase):
    def test_pm_spectrum_is_positive_and_finite(self):
        s = pm_elevation_spectrum(np.array([0.2, 0.5, 1.0]), gravity=32.2, hs_parameter_m=15)
        self.assertTrue(np.isfinite(s).all())
        self.assertTrue((s > 0).all())

    def test_full_depth_transfer_uses_finite_depth_dispersion_identity(self):
        # Deep-water dispersion is used explicitly here: k=omega^2/g.
        omega, gravity, rho, diameter, cm = 0.8, 32.2, 1.99, 12.0, 2.0
        k = omega**2 / gravity
        actual = full_depth_morison_force_per_elevation(
            omega, wave_number=k, rho_mass=rho, diameter=diameter, cm=cm, leg_count=3
        )
        expected = 3 * rho * cm * np.pi * diameter**2 / 4 * gravity
        self.assertAlmostEqual(actual, expected, places=10)

    def test_sdof_transfer_matches_complex_dynamic_stiffness(self):
        actual = sdof_x_over_eta(2.0, 1200.0, mass=10, stiffness=100, damping=4)
        self.assertAlmostEqual(abs(actual - 1200 / complex(60, 8)), 0.0, places=12)

    def test_spectral_integral_refines_for_constant_spectrum(self):
        w = np.linspace(0.1, 2.1, 101)
        result = integrate_spectral_variance(w, np.ones_like(w))
        self.assertAlmostEqual(result, 2.0, places=12)

    def test_independent_and_inherited_paths_are_both_reported(self):
        result = independent_jackup_benchmark(points=4001)
        self.assertGreater(result["variance_x_ft2"], 0)
        self.assertGreater(result["inherited_integral_numeric"], 0)
        self.assertGreater(result["three_sigma_x_ft"], 0)

    def test_invalid_inputs_fail_closed(self):
        with self.assertRaises(ValueError):
            full_depth_morison_force_per_elevation(1, wave_number=0, rho_mass=1, diameter=1, cm=2)
        with self.assertRaises(ValueError):
            integrate_spectral_variance(np.array([0, 1]), np.array([1, 1]))

    def test_finite_depth_dispersion_satisfies_governing_equation(self):
        omega = np.array([0.16, 0.4, 0.8, 1.6])
        depth, gravity = 80.0, 32.2
        k = finite_depth_wave_number(omega, water_depth=depth, gravity=gravity)
        np.testing.assert_allclose(gravity * k * np.tanh(k * depth), omega**2, rtol=3e-10, atol=1e-12)

    def test_finite_depth_benchmark_requires_explicit_depth(self):
        with self.assertRaises(ValueError):
            independent_jackup_finite_depth_benchmark(water_depth_ft=0)
        result = independent_jackup_finite_depth_benchmark(water_depth_ft=265, points=4001)
        self.assertGreater(result["sigma_x_ft"], 0)
        self.assertLess(result["dispersion_max_abs_residual"], 1e-10)


if __name__ == "__main__":
    unittest.main()
