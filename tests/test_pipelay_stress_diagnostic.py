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
        with self.assertRaises(ValueError):
            plane_stress_von_mises(1e308, 0.0)
        with self.assertRaises(ValueError):
            max_bending_surface_von_mises(1e308, 1e308, 0.0)

    def test_large_finite_stress_without_overflow_is_preserved(self):
        value = plane_stress_von_mises(1e150, 0.0)
        self.assertTrue(math.isfinite(value))
        self.assertAlmostEqual(value / 1e150, 1.0)

    def test_canonical_solver_uses_the_zero_shear_plane_stress_interaction(self):
        source = (Path(__file__).parents[1] / "ocean_intella" / "pipelay_profile_optimization" / "static_pipelay.py").read_text(encoding="utf-8")
        self.assertIn("sigmaTDlt**2+(sigmaTDh/1000000)**2-(sigmaTDh/1000000)*sigmaTDlt", source)
        self.assertIn("sigmaTDlb**2+(sigmaTDh/1000000)**2-(sigmaTDh/1000000)*sigmaTDlb", source)


if __name__ == "__main__":
    unittest.main()
