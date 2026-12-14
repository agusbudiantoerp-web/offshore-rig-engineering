import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / "engineering_validation" / "reviewed_notebooks"


class DeepAuditRegressionTests(unittest.TestCase):
    def test_monopod_reviewed_copy_flags_stability_as_unverified(self):
        path = REVIEWED / "monopod_reviewed.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        code = "\\n".join(
            "".join(cell.get("source", []))
            for cell in notebook["cells"] if cell.get("cell_type") == "code"
        )
        markdown = "\\n".join(
            "".join(cell.get("source", []))
            for cell in notebook["cells"] if cell.get("cell_type") == "markdown"
        )
        self.assertIn("Stability is NOT established", markdown)
        self.assertIn("eigenvalue_roots = solve", code)
        self.assertIn("subs(omega_squad, eigenvalue_roots[0])", code)
        self.assertIn("subs(omega_squad, eigenvalue_roots[1])", code)
        self.assertIn("mode_equations =", code)
        self.assertIn("eigenpair_residuals", code)
        self.assertIn("(K - eigenvalue_roots[i] * M)", code)
        self.assertTrue(all(cell.get("execution_count") is None for cell in notebook["cells"] if cell.get("cell_type") == "code"))
        self.assertTrue(all(not cell.get("outputs") for cell in notebook["cells"] if cell.get("cell_type") == "code"))

    def test_pipelay_guardrail_uses_legacy_pi_for_buoyancy_parity(self):
        source = (ROOT / "engineering_validation" / "pipelay_guardrails.py").read_text(encoding="utf-8")
        self.assertIn("legacy_pi = 3.14", source)


if __name__ == "__main__":
    unittest.main()
