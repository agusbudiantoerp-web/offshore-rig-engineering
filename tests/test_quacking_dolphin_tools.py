"""Offline contract tests for the Quacking Dolphin engineering tools."""
import json
import sys
from pathlib import Path
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "ocean_intella" / "quacking_dolphin"))

from logic import (  # noqa: E402
    GROQ_MODEL,
    StaticAnInput,
    preflight_static_pipelay_inputs,
)

VALID = {
    "ODs": 323.9, "ts": 14.2, "Es": 207, "SMYS": 358, "rho_s": 7850,
    "tFBE": 0.5, "rhoFBE": 1300, "tconc": 50, "rho_conc": 2250,
    "d": 50, "rho_sea": 1025, "mu_roller": 0.1, "thetaPT": 3,
    "LFL": 116, "RB": 150, "ELPT": 8, "LPT": 10, "ELWL": 6,
    "LMP": 5, "RS": 135, "CL": 60,
}


class QuackingDolphinToolContractTests(unittest.TestCase):
    def test_model_and_tool_contract_are_explicit(self):
        self.assertEqual(GROQ_MODEL, "openai/gpt-oss-120b")
        self.assertEqual(set(StaticAnInput.model_fields), set(VALID))
        self.assertEqual(preflight_static_pipelay_inputs.name, "preflight_static_pipelay_inputs")

    def test_preflight_accepts_documented_valid_example_without_running_solver(self):
        result = json.loads(preflight_static_pipelay_inputs.invoke(VALID))
        self.assertEqual(result["preflight"], "INPUT_CHECKS_PASSED_ONLY")
        self.assertEqual(result["checked_parameter_count"], 21)
        self.assertFalse(result["solver_executed"])

    def test_preflight_rejects_invalid_geometry_without_running_solver(self):
        invalid = {**VALID, "ts": 170}
        result = json.loads(preflight_static_pipelay_inputs.invoke(invalid))
        self.assertEqual(result["preflight"], "REJECTED")
        self.assertFalse(result["solver_executed"])
        self.assertTrue(any("half of ODs" in issue for issue in result["issues"]))

    def test_schema_rejects_unknown_fields(self):
        with self.assertRaises(Exception):
            StaticAnInput.model_validate({**VALID, "invented_parameter": 1})

    def test_schema_rejects_non_finite_values(self):
        with self.assertRaises(Exception):
            StaticAnInput.model_validate({**VALID, "ODs": float("nan")})


if __name__ == "__main__":
    unittest.main()
