import math
import unittest

from engineering_validation.roller_denominator_diagnostic import (
    diagnose_roller_denominator,
)


class RollerDenominatorDiagnosticTests(unittest.TestCase):
    def test_zero_friction_returns_unit_denominator(self):
        result = diagnose_roller_denominator(35.0, -10.0, 0.0)
        self.assertEqual(result.denominator, 1.0)
        self.assertEqual(result.reciprocal_amplification, 1.0)

    def test_zero_angle_difference_returns_unit_denominator(self):
        result = diagnose_roller_denominator(12.5, 12.5, 0.8)
        self.assertEqual(result.denominator, 1.0)
        self.assertEqual(result.reciprocal_amplification, 1.0)

    def test_reports_denominator_and_reciprocal_amplification(self):
        result = diagnose_roller_denominator(60.0, 0.0, 0.5)
        self.assertAlmostEqual(result.denominator, 0.75)
        self.assertAlmostEqual(result.reciprocal_amplification, 4.0 / 3.0)

    def test_reversed_angle_order_is_reported_not_normalized(self):
        forward = diagnose_roller_denominator(60.0, 0.0, 0.5)
        reverse = diagnose_roller_denominator(0.0, 60.0, 0.5)
        self.assertAlmostEqual(forward.denominator, 0.75)
        self.assertAlmostEqual(reverse.denominator, 1.25)
        self.assertEqual(forward.angle_difference_deg, -reverse.angle_difference_deg)

    def test_nonpositive_denominator_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "finite and positive"):
            diagnose_roller_denominator(180.0, 0.0, 2.0)

    def test_negative_friction_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            diagnose_roller_denominator(30.0, 0.0, -0.1)

    def test_nonfinite_inputs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "must be finite"):
            diagnose_roller_denominator(math.nan, 0.0, 0.1)

    def test_positive_small_denominator_is_reported_without_threshold(self):
        result = diagnose_roller_denominator(180.0, 0.0, 0.999999)
        self.assertGreater(result.denominator, 0.0)
        self.assertGreater(result.reciprocal_amplification, 100000.0)


if __name__ == "__main__":
    unittest.main()
