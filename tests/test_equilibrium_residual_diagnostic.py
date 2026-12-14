import unittest

import numpy as np

from engineering_validation.equilibrium_residual_diagnostic import equilibrium_residual_metrics


class EquilibriumResidualDiagnosticTests(unittest.TestCase):
    def test_without_engineering_scales_or_tolerance_remains_review_required(self):
        result = equilibrium_residual_metrics(np.array([3.0, 4.0]))
        self.assertEqual(result["residual_l2"], 5.0)
        self.assertEqual(result["residual_linf"], 4.0)
        self.assertIsNone(result["normalized_linf"])
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_scaled_residual_can_be_evaluated_against_explicit_tolerance(self):
        result = equilibrium_residual_metrics(
            np.array([0.01, -0.02]),
            characteristic_scales=np.array([1.0, 2.0]),
            acceptance_tol=0.02,
        )
        self.assertAlmostEqual(result["normalized_linf"], 0.01)
        self.assertEqual(result["status"], "PASS")

    def test_scaled_residual_fails_when_explicit_limit_is_exceeded(self):
        result = equilibrium_residual_metrics(
            np.array([0.1, 0.0]),
            characteristic_scales=np.array([1.0, 1.0]),
            acceptance_tol=0.01,
        )
        self.assertEqual(result["status"], "FAIL")

    def test_rejects_invalid_scales_tolerances_and_nonfinite_residuals(self):
        with self.assertRaises(ValueError):
            equilibrium_residual_metrics([1.0], characteristic_scales=[0.0])
        with self.assertRaises(ValueError):
            equilibrium_residual_metrics([1.0], characteristic_scales=[1.0], acceptance_tol=0.0)
        with self.assertRaises(ValueError):
            equilibrium_residual_metrics([np.nan])
        with self.assertRaises(ValueError):
            equilibrium_residual_metrics([1.0], characteristic_scales=[1.0, 2.0])


if __name__ == "__main__":
    unittest.main()
