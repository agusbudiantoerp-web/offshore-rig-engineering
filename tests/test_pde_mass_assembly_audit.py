import ast
import json
import unittest
from pathlib import Path

import numpy as np

from engineering_validation.pde_mass_assembly_audit import (
    inherited_diagonal_cross_shape_mass,
    mass_assembly_difference,
    two_node_consistent_mass,
)


NOTEBOOK = Path(__file__).resolve().parents[1] / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"


class PdeMassAssemblyAuditTests(unittest.TestCase):
    def test_two_node_consistent_mass_reference(self):
        expected = np.array([[2.0, 1.0], [1.0, 2.0]]) * (250.0 * 12.0 / 6.0)
        np.testing.assert_allclose(two_node_consistent_mass(250.0, 12.0), expected)

    def test_inherited_cross_shape_integral_is_diagonal_only_and_half_consistent_diagonal(self):
        result = mass_assembly_difference(250.0, 12.0)
        self.assertAlmostEqual(result["inherited_to_consistent_diagonal_ratio"], 0.5)
        self.assertAlmostEqual(result["inherited_diagonal_only"][0, 0], 500.0)
        self.assertAlmostEqual(result["missing_inter_node_coupling"][0, 1], 500.0)
        self.assertAlmostEqual(result["missing_inter_node_coupling"][1, 0], 500.0)

    def test_reviewed_notebook_retains_unresolved_n1_n2_diagonal_mass_path(self):
        payload = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        source = "\\n".join(
            "".join(cell.get("source", [])) if isinstance(cell.get("source", []), list) else str(cell.get("source", ""))
            for cell in payload.get("cells", []) if cell.get("cell_type") == "code"
        )
        tree = ast.parse(source)
        fun1 = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "fun1")
        text = ast.get_source_segment(source, fun1)
        self.assertIn("(1-x_int)*1/2*(1+x_int)", text)
        self.assertIn("np.moveaxis(res, 0, -1)", text)


if __name__ == "__main__":
    unittest.main()
