import unittest

from engineering_validation.monopod_frequency_dependent import (
    find_monopod_frequency_dependent_roots,
    monopod_frequency_dependent_characteristic_residual,
)


class MonopodFrequencyDependentTests(unittest.TestCase):
    def test_conditional_frequency_dependent_roots_have_small_residual(self):
        roots = find_monopod_frequency_dependent_roots()
        self.assertEqual(len(roots), 2)
        self.assertAlmostEqual(roots[0], 1.23999624, delta=1e-6)
        self.assertAlmostEqual(roots[1], 2.59155439, delta=1e-6)
        for omega in roots:
            residual = monopod_frequency_dependent_characteristic_residual(
                omega, m=6.15e8, JG=8.8e11, J0=1.66 * 8.8e11,
                hG=30.7, m0=3.56e8, mb=2.59e8, hb=31.7,
            )
            self.assertLess(abs(residual), 1e-10)

    def test_rejects_invalid_frequency_and_matrix_parameters(self):
        kwargs = dict(m=6.15e8, JG=8.8e11, J0=1.66 * 8.8e11,
                      hG=30.7, m0=3.56e8, mb=2.59e8, hb=31.7)
        for omega in (-1.0, 1.0 / 0.137, float("nan")):
            with self.subTest(omega=omega):
                with self.assertRaises(ValueError):
                    monopod_frequency_dependent_characteristic_residual(omega, **kwargs)
        with self.assertRaises(ValueError):
            monopod_frequency_dependent_characteristic_residual(1.0, **{**kwargs, "m": 0.0})

    def test_rejects_insufficient_scan_resolution(self):
        with self.assertRaises(ValueError):
            find_monopod_frequency_dependent_roots(samples=8)


if __name__ == "__main__":
    unittest.main()
