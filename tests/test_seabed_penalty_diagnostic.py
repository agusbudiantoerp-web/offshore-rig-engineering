import math
import unittest

from engineering_validation.seabed_penalty_diagnostic import (
    seabed_penalty_magnitude,
    seabed_penalty_potential,
)


class SeabedPenaltyDiagnosticTests(unittest.TestCase):
    def test_zero_penetration_and_nonpenetrating_region_have_zero_reaction(self):
        self.assertEqual(seabed_penalty_magnitude(-0.1, 1.0, 100.0), 0.0)
        self.assertEqual(seabed_penalty_magnitude(0.0, 1.0, 100.0), 0.0)

    def test_piecewise_law_is_continuous_at_transition(self):
        d0, scale = 0.8, 1234.0
        transition = d0 / 20.0
        eps = 1e-10
        left = seabed_penalty_magnitude(transition - eps, d0, scale)
        at = seabed_penalty_magnitude(transition, d0, scale)
        right = seabed_penalty_magnitude(transition + eps, d0, scale)
        self.assertAlmostEqual(left, at, delta=1e-5)
        self.assertAlmostEqual(right, at, delta=1e-5)
        self.assertAlmostEqual(at, 0.25 * scale, places=10)

    def test_piecewise_law_has_matching_first_derivative_at_transition(self):
        d0, scale = 0.8, 1234.0
        transition = d0 / 20.0
        eps = 1e-7
        value = seabed_penalty_magnitude(transition, d0, scale)
        left_slope = (value - seabed_penalty_magnitude(transition - eps, d0, scale)) / eps
        right_slope = (seabed_penalty_magnitude(transition + eps, d0, scale) - value) / eps
        self.assertAlmostEqual(left_slope, right_slope, delta=5e-2)
        self.assertAlmostEqual(left_slope, 10.0 * scale / d0, delta=5e-2)

    def test_reaction_magnitude_is_nonnegative_and_monotone_for_penetration(self):
        values = [seabed_penalty_magnitude(k, 0.6, 900.0) for k in (0, .001, .01, .03, .04, .1, .3)]
        self.assertTrue(all(value >= 0.0 for value in values))
        self.assertEqual(values, sorted(values))

    def test_invalid_parameters_are_rejected(self):
        for args in ((0.1, 0.0, 1.0), (0.1, -1.0, 1.0), (0.1, 1.0, -1.0),
                     (math.nan, 1.0, 1.0), (0.1, math.inf, 1.0)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    seabed_penalty_magnitude(*args)

    def test_contact_potential_derivative_matches_penalty_magnitude(self):
        d0, scale = 0.8, 1234.0
        eps = 1e-7
        for penetration in (0.01, d0 / 20.0, 0.08):
            derivative = (
                seabed_penalty_potential(penetration + eps, d0, scale)
                - seabed_penalty_potential(penetration - eps, d0, scale)
            ) / (2.0 * eps)
            force = seabed_penalty_magnitude(penetration, d0, scale)
            with self.subTest(penetration=penetration):
                self.assertAlmostEqual(derivative, force, delta=max(1e-4, force * 1e-5))

    def test_contact_potential_is_nonnegative_and_monotone(self):
        values = [seabed_penalty_potential(k, 0.6, 900.0) for k in (0, .001, .01, .03, .04, .1, .3)]
        self.assertTrue(all(value >= 0.0 for value in values))
        self.assertEqual(values, sorted(values))

    def test_contact_potential_rejects_invalid_parameters(self):
        for args in ((0.1, 0.0, 1.0), (0.1, -1.0, 1.0), (0.1, 1.0, -1.0),
                     (math.nan, 1.0, 1.0), (0.1, math.inf, 1.0)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    seabed_penalty_potential(*args)


if __name__ == "__main__":
    unittest.main()
