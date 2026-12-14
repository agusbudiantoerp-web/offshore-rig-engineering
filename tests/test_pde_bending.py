import json
import unittest
from pathlib import Path

import numpy as np

from engineering_validation.pde_bending import bending_moment_resultant


class PdeBendingPostprocessTests(unittest.TestCase):
    def test_bending_resultant_uses_magnitude_and_combines_orthogonal_components(self):
        self.assertAlmostEqual(bending_moment_resultant(np.array([-3.0, -4.0])), 5.0)
        self.assertAlmostEqual(bending_moment_resultant(np.array([3.0, 4.0])), 5.0)

    def test_bending_resultant_rejects_invalid_components(self):
        for values in ([1.0], [1.0, 2.0, 3.0], [1.0, float("nan")]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    bending_moment_resultant(values)

    def test_reviewed_pde_notebook_uses_resultant_bending_postprocessing(self):
        notebook = Path(__file__).resolve().parents[1] / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"
        payload = json.loads(notebook.read_text(encoding="utf-8"))
        code = "\\n".join(
            "".join(cell.get("source", [])) if isinstance(cell.get("source", []), list) else str(cell.get("source", ""))
            for cell in payload.get("cells", []) if cell.get("cell_type") == "code"
        )
        self.assertIn("ben=bending_moment_resultant(ben0[1:])", code)
        self.assertIn("strain=ben*d0/(2*E*I)", code)
        self.assertNotIn("ben=np.max(ben0[1:])", code)


if __name__ == "__main__":
    unittest.main()
