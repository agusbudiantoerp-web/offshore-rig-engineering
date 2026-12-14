import math
import unittest

from engineering_validation.wave_dispersion import solve_wave_number


class WaveDispersionTests(unittest.TestCase):
    def test_finite_depth_root_satisfies_dispersion_relation(self):
        period = 15.4
        depth = 61.0
        gravity = 9.81
        k = solve_wave_number(period, depth, gravity)
        omega = 2.0 * math.pi / period
        self.assertGreater(k, 0.0)
        self.assertAlmostEqual(gravity * k * math.tanh(k * depth), omega**2, places=10)

    def test_deep_water_limit_is_approached(self):
        period = 8.0
        gravity = 9.81
        k = solve_wave_number(period, 1.0e7, gravity)
        omega = 2.0 * math.pi / period
        self.assertAlmostEqual(k, omega**2 / gravity, delta=1e-9)

    def test_rejects_nonphysical_or_nonfinite_inputs(self):
        for args in ((0.0, 61.0), (15.4, 0.0), (-1.0, 61.0),
                     (float("nan"), 61.0), (15.4, float("inf"))):
            with self.subTest(args=args), self.assertRaises(ValueError):
                solve_wave_number(*args)


if __name__ == "__main__":
    unittest.main()
