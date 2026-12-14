import math
import unittest

from engineering_validation.monopod_soil_stiffness_domain import (
    positive_fit_frequency_limit_rad_s,
    soil_stiffness_factors,
    validate_soil_stiffness_frequency,
)


class MonopodSoilStiffnessDomainTests(unittest.TestCase):
    def test_documented_notebook_frequencies_are_inside_positive_fit_domain(self):
        for omega in (1.24, 2.73):
            factors = validate_soil_stiffness_frequency(omega)
            self.assertGreater(factors[0], 0.0)
            self.assertGreater(factors[1], 0.0)

    def test_rotational_fit_controls_positive_frequency_limit(self):
        limit = positive_fit_frequency_limit_rad_s()
        self.assertAlmostEqual(limit, 1.0 / 0.137)
        with self.assertRaisesRegex(ValueError, "positive-stiffness domain"):
            validate_soil_stiffness_frequency(limit)

    def test_rejects_negative_and_nonfinite_frequency(self):
        for value in (-1.0, math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_soil_stiffness_frequency(value)

    def test_factors_match_inherited_linear_fits(self):
        self.assertEqual(soil_stiffness_factors(0.0), (1.0, 1.0))
        a, b = soil_stiffness_factors(1.24)
        self.assertAlmostEqual(a, 1.0 - 0.0318 * 1.24)
        self.assertAlmostEqual(b, 1.0 - 0.137 * 1.24)


if __name__ == "__main__":
    unittest.main()
