import ast
import json
import unittest
from pathlib import Path

import numpy as np

from engineering_validation.vessel_matrix_diagnostic import symmetric_matrix_diagnostic


NOTEBOOK = Path(__file__).resolve().parents[1] / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"


def _matrix_assignment(notebook_path, attribute):
    payload = json.loads(notebook_path.read_text(encoding="utf-8"))
    source = "\\n".join(
        "".join(cell.get("source", [])) if isinstance(cell.get("source", []), list) else str(cell.get("source", ""))
        for cell in payload.get("cells", []) if cell.get("cell_type") == "code"
    )
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(target, ast.Attribute) and target.attr == attribute for target in node.targets):
            continue
        value = node.value
        if not (isinstance(value, ast.BinOp) and isinstance(value.op, ast.Mult)):
            continue
        array_call = value.right if isinstance(value.right, ast.Call) else value.left
        if not (isinstance(array_call, ast.Call) and isinstance(array_call.func, ast.Attribute) and array_call.func.attr == "array"):
            continue
        scale_node = value.left if array_call is value.right else value.right
        scale = ast.literal_eval(scale_node)
        return scale * np.asarray(ast.literal_eval(array_call.args[0]), dtype=float)
    raise AssertionError(f"Could not locate literal matrix assignment for {attribute}")


class VesselMatrixDiagnosticTests(unittest.TestCase):
    def test_inherited_vessel_mass_and_damping_matrices_are_symmetric_positive_definite(self):
        for name in ("MRB", "MA", "D"):
            with self.subTest(matrix=name):
                result = symmetric_matrix_diagnostic(_matrix_assignment(NOTEBOOK, name))
                self.assertTrue(result["symmetry_within_tolerance"])
                self.assertTrue(result["positive_definite"])

    def test_combined_vessel_mass_matrix_is_symmetric_positive_definite(self):
        mrb = _matrix_assignment(NOTEBOOK, "MRB")
        ma = _matrix_assignment(NOTEBOOK, "MA")
        result = symmetric_matrix_diagnostic(mrb + ma)
        self.assertTrue(result["symmetry_within_tolerance"])
        self.assertTrue(result["positive_definite"])

    def test_inherited_restoring_matrix_is_positive_semidefinite_with_three_zero_modes(self):
        result = symmetric_matrix_diagnostic(_matrix_assignment(NOTEBOOK, "G"))
        self.assertTrue(result["symmetry_within_tolerance"])
        self.assertTrue(result["positive_semidefinite"])
        self.assertEqual(result["numerical_zero_eigenvalue_count"], 3)

    def test_invalid_matrix_inputs_are_rejected(self):
        for matrix in (np.ones((2, 3)), np.array([[1.0, np.nan], [0.0, 1.0]])):
            with self.subTest(matrix=matrix):
                with self.assertRaises(ValueError):
                    symmetric_matrix_diagnostic(matrix)


if __name__ == "__main__":
    unittest.main()
