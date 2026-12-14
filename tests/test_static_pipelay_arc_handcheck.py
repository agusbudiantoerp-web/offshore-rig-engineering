import ast
import math
from pathlib import Path
import unittest

from engineering_validation.benchmarks.static_pipelay_arc_handcheck import (
    frictionless_arc_tension_by_quadrature,
)


class StaticPipelayArcHandcheckTests(unittest.TestCase):
    @staticmethod
    def _load_legacy_t2():
        source = Path("ocean_intella/pipelay_profile_optimization/static_pipelay.py").read_text()
        tree = ast.parse(source)
        outer = next(n for n in ast.walk(tree)
                     if isinstance(n, ast.FunctionDef) and n.name == "static_pipe_lay")
        nested = next(n for n in outer.body
                      if isinstance(n, ast.FunctionDef) and n.name == "T2")
        module = ast.Module(body=[nested], type_ignores=[])
        namespace = {"np": __import__("numpy")}
        exec(compile(module, "legacy_T2_isolated", "exec"), namespace)
        return namespace["T2"]

    def test_zero_friction_limit_matches_independent_load_integral(self):
        legacy_t2 = self._load_legacy_t2()
        cases = [
            (125000.0, 135.0, 944.0, 12.0, 38.0),
            (81000.0, 150.0, 2369.0, 3.0, 17.0),
            (45000.0, 92.0, 1100.0, 42.0, 8.0),
        ]
        for tension, radius, weight, phi1, phi2 in cases:
            with self.subTest(phi1=phi1, phi2=phi2):
                actual = legacy_t2(tension, phi1, phi2, 0.0, weight, radius)
                expected = frictionless_arc_tension_by_quadrature(
                    tension, radius, weight, phi1, phi2
                )
                self.assertAlmostEqual(actual, expected, places=7)

    def test_quadrature_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            frictionless_arc_tension_by_quadrature(
                1000.0, 0.0, 20.0, 0.0, 30.0
            )
        with self.assertRaises(ValueError):
            frictionless_arc_tension_by_quadrature(
                math.nan, 10.0, 20.0, 0.0, 30.0
            )


if __name__ == "__main__":
    unittest.main()
