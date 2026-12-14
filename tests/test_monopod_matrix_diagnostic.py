import math
import unittest

from engineering_validation.monopod_matrix_diagnostic import (
    relative_off_diagonal_mismatch,
)


class MonopodMatrixDiagnosticTests(unittest.TestCase):
    def test_identical_off_diagonal_terms_are_symmetric(self):
        self.assertEqual(relative_off_diagonal_mismatch(-12.0, -12.0), 0.0)

    def test_reports_relative_mismatch_without_enforcing_a_threshold(self):
        value = relative_off_diagonal_mismatch(
            -64079198156.44943, -63697185216.0
        )
        self.assertAlmostEqual(value, 0.0059615749172882496, places=14)
        # Diagnostic only: no engineering acceptance threshold is imposed.

    def test_rejects_non_finite_matrix_terms(self):
        for values in ((float("nan"), 1.0), (1.0, float("inf"))):
            with self.subTest(values=values):
                with self.assertRaisesRegex(ValueError, "finite"):
                    relative_off_diagonal_mismatch(*values)

    def test_two_zero_terms_have_zero_relative_mismatch(self):
        self.assertEqual(relative_off_diagonal_mismatch(0.0, 0.0), 0.0)


if __name__ == "__main__":
    unittest.main()
