import math
import unittest

from engineering_validation import (
    StaticPipelayInputs,
    ValidationError,
    normalize_legacy_tension_kN,
    validate_static_pipelay_inputs,
)


VALID = StaticPipelayInputs(
    ODs=323.9, ts=14.2, Es=207, SMYS=358, rho_s=7850,
    tFBE=0.5, rhoFBE=1300, tconc=50, rho_conc=2250,
    d=50, rho_sea=1025, mu_roller=0.1, thetaPT=3,
    LFL=116, RB=150, ELPT=8, LPT=10, ELWL=6,
    LMP=5, RS=135, CL=60,
)


class PipelayGuardrailTests(unittest.TestCase):
    def test_documented_example_inputs_pass_preflight(self):
        self.assertEqual(validate_static_pipelay_inputs(VALID), [])

    def test_wall_thickness_must_be_less_than_half_od(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "ts": 170})
        self.assertTrue(any("half of ODs" in x for x in validate_static_pipelay_inputs(bad)))

    def test_non_positive_layoff_horizontal_tension_is_rejected(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "d": 0.1})
        self.assertTrue(any("horizontal tension H" in x for x in validate_static_pipelay_inputs(bad)))

    def test_water_depth_must_be_positive(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "d": 0})
        self.assertTrue(any("d must be greater than zero" in x for x in validate_static_pipelay_inputs(bad)))

    def test_non_finite_input_is_rejected(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "ODs": math.nan})
        self.assertTrue(any("finite" in x for x in validate_static_pipelay_inputs(bad)))

    def test_impossible_overbend_geometry_is_rejected(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "LPT": 1000})
        self.assertTrue(any("arcsin argument" in x for x in validate_static_pipelay_inputs(bad)))

    def test_chord_cannot_exceed_diameter(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "CL": 300})
        self.assertTrue(any("stinger diameter" in x for x in validate_static_pipelay_inputs(bad)))

    def test_non_positive_finite_friction_denominator_is_rejected(self):
        # High friction makes at least one actual roller-arc denominator
        # non-positive for this otherwise valid geometry. This tests the
        # numerical singularity guard only; it does not validate the friction law.
        bad = StaticPipelayInputs(**{**VALID.__dict__, "mu_roller": 10.0})
        self.assertTrue(any("denominator" in x for x in validate_static_pipelay_inputs(bad)))

    def test_legacy_kN_is_not_mislabeled_as_tonne_force(self):
        result = normalize_legacy_tension_kN(1000)
        self.assertAlmostEqual(result["top_tension_kN"], 1000)
        self.assertAlmostEqual(result["top_tension_tonnef"], 101.9716213, places=5)

    def test_invalid_result_is_rejected(self):
        with self.assertRaises(ValidationError):
            normalize_legacy_tension_kN(float("nan"))

    def test_adapter_calls_solver_only_after_validation(self):
        from engineering_validation.static_pipelay_adapter import run_validated_static_pipelay
        seen = {}
        def fake_solver(*args):
            seen["args"] = args
            return 9806.65, 0.42, 0.71
        result = run_validated_static_pipelay(VALID, solver=fake_solver)
        self.assertEqual(len(seen["args"]), 21)
        self.assertAlmostEqual(result["top_tension_tonnef"], 1000.0)
        self.assertEqual(result["assessment_status"], "PRELIMINARY_ONLY_NOT_FOR_DESIGN_OR_OPERATIONS")

    def test_adapter_rejects_invalid_inputs_before_solver(self):
        from engineering_validation.static_pipelay_adapter import run_validated_static_pipelay
        called = []
        bad = StaticPipelayInputs(**{**VALID.__dict__, "ts": 0})
        with self.assertRaises(ValidationError):
            run_validated_static_pipelay(bad, solver=lambda *args: called.append(True))
        self.assertEqual(called, [])

    def test_adapter_rejects_non_finite_solver_results(self):
        from engineering_validation.static_pipelay_adapter import run_validated_static_pipelay
        with self.assertRaises(ValidationError):
            run_validated_static_pipelay(VALID, solver=lambda *args: (float("inf"), 0.4, 0.7))


    def test_extreme_finite_geometry_is_rejected_as_numeric_domain_error(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "ODs": 1.0e308, "ts": 1.0e307})
        issues = validate_static_pipelay_inputs(bad)
        self.assertTrue(issues)
        self.assertTrue(any("numeric range" in issue or "numeric" in issue for issue in issues))

    def test_integer_too_large_for_float_is_rejected_cleanly(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "ODs": 10**1000})
        issues = validate_static_pipelay_inputs(bad)
        self.assertTrue(issues)
        self.assertTrue(any("finite number" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
