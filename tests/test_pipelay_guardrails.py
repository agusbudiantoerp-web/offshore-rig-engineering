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

    def test_non_finite_input_is_rejected(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "ODs": math.nan})
        self.assertTrue(any("finite" in x for x in validate_static_pipelay_inputs(bad)))

    def test_impossible_overbend_geometry_is_rejected(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "LPT": 1000})
        self.assertTrue(any("arcsin argument" in x for x in validate_static_pipelay_inputs(bad)))

    def test_chord_cannot_exceed_diameter(self):
        bad = StaticPipelayInputs(**{**VALID.__dict__, "CL": 300})
        self.assertTrue(any("stinger diameter" in x for x in validate_static_pipelay_inputs(bad)))

    def test_legacy_kN_is_not_mislabeled_as_tonne_force(self):
        result = normalize_legacy_tension_kN(1000)
        self.assertAlmostEqual(result["top_tension_kN"], 1000)
        self.assertAlmostEqual(result["top_tension_tonnef"], 101.9716213, places=5)

    def test_invalid_result_is_rejected(self):
        with self.assertRaises(ValidationError):
            normalize_legacy_tension_kN(float("nan"))


if __name__ == "__main__":
    unittest.main()
