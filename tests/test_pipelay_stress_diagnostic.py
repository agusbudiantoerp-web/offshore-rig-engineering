import math
from pathlib import Path
import unittest

from engineering_validation.pipelay_stress_diagnostic import (
    max_bending_surface_von_mises,
    plane_stress_von_mises,
)


class PipelayStressDiagnosticTests(unittest.TestCase):
    def test_plane_stress_invariants(self):
        self.assertAlmostEqual(plane_stress_von_mises(100.0, 0.0), 100.0)
        self.assertAlmostEqual(plane_stress_von_mises(100.0, 100.0), 100.0)
        self.assertAlmostEqual(plane_stress_von_mises(0.0, 0.0, 50.0), math.sqrt(3.0) * 50.0)

    def test_bending_surface_envelope_checks_both_extreme_fibres(self):
        axial, bending, hoop = 80.0, 120.0, -40.0
        expected = max(
            plane_stress_von_mises(axial + bending, hoop),
            plane_stress_von_mises(axial - bending, hoop),
        )
        self.assertAlmostEqual(
            max_bending_surface_von_mises(axial, bending, hoop), expected
        )

    def test_rejects_nonfinite_stress_components(self):
        with self.assertRaises(ValueError):
            plane_stress_von_mises(float("nan"), 0.0)
        with self.assertRaises(ValueError):
            max_bending_surface_von_mises(0.0, 0.0, float("inf"))

    def test_rejects_equivalent_stress_overflow(self):
        # The input components are finite, but the equivalent stress exceeds
        # the largest representable finite float.
        with self.assertRaises(ValueError):
            plane_stress_von_mises(1.7e308, -1.7e308)
        with self.assertRaises(ValueError):
            max_bending_surface_von_mises(1e308, 1e308, 0.0)


    def test_overflow_guards_cover_surface_sum_and_equivalent_multiplier(self):
        with self.assertRaisesRegex(ValueError, "Combined axial surface stress"):
            max_bending_surface_von_mises(1e308, 1e308, 0.0)
        with self.assertRaisesRegex(ValueError, "Equivalent stress"):
            plane_stress_von_mises(1.7e308, -1.7e308)

    def test_large_finite_stress_without_overflow_is_preserved(self):
        value = plane_stress_von_mises(1e150, 0.0)
        self.assertTrue(math.isfinite(value))
        self.assertAlmostEqual(value / 1e150, 1.0)
        # A component at 1e308 is still representable when the invariant
        # multiplier is exactly one; this must not be rejected.
        self.assertEqual(plane_stress_von_mises(1e308, 0.0), 1e308)

    def test_stress_invariant_is_homogeneous_and_sign_symmetric(self):
        cases = ((120.0, -30.0, 7.0), (-45.0, 90.0, -12.0), (0.0, 0.0, 25.0))
        for axial, hoop, shear in cases:
            base = plane_stress_von_mises(axial, hoop, shear)
            scaled = plane_stress_von_mises(3.5 * axial, 3.5 * hoop, 3.5 * shear)
            reversed_sign = plane_stress_von_mises(-axial, -hoop, -shear)
            reversed_shear = plane_stress_von_mises(axial, hoop, -shear)
            self.assertAlmostEqual(scaled, 3.5 * base)
            self.assertAlmostEqual(reversed_sign, base)
            self.assertAlmostEqual(reversed_shear, base)

    def test_bending_envelope_is_invariant_to_bending_sign(self):
        a = max_bending_surface_von_mises(80.0, 120.0, -40.0, 15.0)
        b = max_bending_surface_von_mises(80.0, -120.0, -40.0, 15.0)
        self.assertAlmostEqual(a, b)

    def test_canonical_solver_uses_the_zero_shear_plane_stress_interaction(self):
        source = (Path(__file__).parents[1] / "ocean_intella" / "pipelay_profile_optimization" / "static_pipelay.py").read_text(encoding="utf-8")
        self.assertIn("sigmaTDlt**2+(sigmaTDh/1000000)**2-(sigmaTDh/1000000)*sigmaTDlt", source)
        self.assertIn("sigmaTDlb**2+(sigmaTDh/1000000)**2-(sigmaTDh/1000000)*sigmaTDlb", source)


if __name__ == "__main__":
    unittest.main()
