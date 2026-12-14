import math
import unittest
from pathlib import Path

from engineering_validation.catenary_sagbend import catenary_sagbend_state


class CatenarySagbendTests(unittest.TestCase):
    def test_force_and_geometry_identities(self):
        w, dz, theta = 944.0, 110.0, math.radians(35.0)
        state = catenary_sagbend_state(w, dz, theta)
        h = state["horizontal_tension"]
        tension = state["layoff_tension"]
        a = state["touchdown_radius"]
        self.assertAlmostEqual(h, w * a, delta=1e-8)
        self.assertAlmostEqual(tension * math.cos(theta), h, delta=1e-8)
        self.assertAlmostEqual(w * dz, tension * (1.0 - math.cos(theta)), places=9)
        self.assertAlmostEqual(dz, a * (1.0 / math.cos(theta) - 1.0), delta=1e-8)
        self.assertAlmostEqual(state["horizontal_offset"], a * math.asinh(math.tan(theta)), delta=1e-8)
        self.assertAlmostEqual(state["arc_length"], a * math.tan(theta), delta=1e-8)

    def test_equivalent_to_legacy_layoff_formula_under_stated_assumptions(self):
        w, dz, theta = 1200.0, 85.0, math.radians(28.0)
        state = catenary_sagbend_state(w, dz, theta)
        legacy_tension = w * dz / (1.0 - math.cos(theta))
        legacy_horizontal = legacy_tension - w * dz
        self.assertAlmostEqual(state["layoff_tension"], legacy_tension, places=9)
        self.assertAlmostEqual(state["horizontal_tension"], legacy_horizontal, places=9)
        self.assertAlmostEqual(state["touchdown_radius"], legacy_horizontal / w, places=9)

    def test_rejects_invalid_or_nonphysical_inputs(self):
        for values in ((0, 1, .2), (1, 0, .2), (1, 1, 0), (1, 1, math.pi / 2),
                       (1, 1, math.nan), (math.inf, 1, .2)):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    catenary_sagbend_state(*values)

    def test_legacy_solver_retains_the_catenary_formula_under_reviewed_assumptions(self):
        source_path = Path(__file__).parents[1] / "ocean_intella" / "pipelay_profile_optimization" / "static_pipelay.py"
        source = source_path.read_text(encoding="utf-8")
        compact_source = "".join(source.split())
        self.assertIn("TLO=Wsub*(d-hLO)/(1-np.cos(np.deg2rad(thetaLO)))", compact_source)
        self.assertIn("H=TLO-Wsub*(d-hLO)", compact_source)
        self.assertIn("RTD=H/Wsub", compact_source)


if __name__ == "__main__":
    unittest.main()
