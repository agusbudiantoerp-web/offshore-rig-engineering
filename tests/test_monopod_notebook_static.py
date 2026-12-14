import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "engineering_validation" / "reviewed_notebooks" / "monopod_reviewed.ipynb"


class MonopodReviewedNotebookStaticTests(unittest.TestCase):
    def test_no_stale_solutions_variable_or_unsupported_direction_assertion(self):
        notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        code = "\n".join(
            "".join(cell.get("source", []))
            for cell in notebook.get("cells", [])
            if cell.get("cell_type") == "code"
        )
        self.assertNotIn("solutions[", code)
        self.assertNotIn("xi21_>0", code)
        self.assertIn("eigenvalue_roots[0]", code)
        self.assertIn("eigenvalue_roots[1]", code)

    def test_reviewed_monopod_notebook_has_no_stale_execution_outputs(self):
        notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        for cell in notebook.get("cells", []):
            if cell.get("cell_type") == "code":
                self.assertIsNone(cell.get("execution_count"))
                self.assertEqual(cell.get("outputs", []), [])


if __name__ == "__main__":
    unittest.main()
