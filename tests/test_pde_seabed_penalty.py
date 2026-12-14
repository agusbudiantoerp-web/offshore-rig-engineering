import math
import unittest

from engineering_validation.pde_seabed_penalty import seabed_penalty_magnitude


class SeabedPenaltyLawTests(unittest.TestCase):
    def test_zero_penetration_and_clearance_have_zero_penalty(self):
        self.assertEqual(seabed_penalty_magnitude(-0.01, 0.762, 1234.0), 0.0)
        self.assertEqual(seabed_penalty_magnitude(0.0, 0.762, 1234.0), 0.0)

    def test_piecewise_branches_are_continuous_at_transition(self):
        diameter = 0.762
        weight = 1234.0
        transition = diameter / 20.0
        left = seabed_penalty_magnitude(transition, diameter, weight)
        right = seabed_penalty_magnitude(
            math.nextafter(transition, math.inf), diameter, weight
        )
        self.assertAlmostEqual(left, 0.25 * weight, places=10)
        self.assertAlmostEqual(right, left, places=9)

    def test_piecewise_branches_have_matching_first_derivative(self):
        diameter = 0.762
        weight = 1234.0
        transition = diameter / 20.0
        step = diameter * 1e-6
        value_left = seabed_penalty_magnitude(
            transition - step, diameter, weight
        )
        value_at = seabed_penalty_magnitude(transition, diameter, weight)
        value_right = seabed_penalty_magnitude(
            transition + step, diameter, weight
        )
        slope_left = (value_at - value_left) / step
        slope_right = (value_right - value_at) / step
        expected_slope = 10.0 * weight / diameter
        self.assertAlmostEqual(slope_left, expected_slope, delta=expected_slope * 2e-6)
        self.assertAlmostEqual(slope_right, expected_slope, delta=expected_slope * 2e-6)

    def test_penalty_is_nonnegative_and_monotone_on_penetration_domain(self):
        diameter = 0.762
        weight = 1234.0
        samples = [
            seabed_penalty_magnitude(diameter * fraction, diameter, weight)
            for fraction in (0.0, 0.01, 0.025, 0.05, 0.1, 0.2)
        ]
        self.assertTrue(all(value >= 0.0 for value in samples))
        self.assertEqual(samples, sorted(samples))

    def test_invalid_inputs_are_rejected(self):
        for args in (
            (0.01, 0.0, 100.0),
            (0.01, -1.0, 100.0),
            (0.01, 0.762, -1.0),
            (math.nan, 0.762, 100.0),
            (0.01, math.inf, 100.0),
            (0.01, 0.762, math.inf),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    seabed_penalty_magnitude(*args)


if __name__ == "__main__":
    unittest.main()
