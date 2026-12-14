"""Static matrix-structure audit for the PDE notebook's vessel model.

Only the MyTime coefficient literals and coriolis_matrix helper are executed.
No notebook cell, static solve, or dynamic solve is run.
"""
import ast
import json
import unittest
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"


def load_vessel_coefficients():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    wanted_function = "coriolis_matrix"
    wanted_class = "MyTime"
    function_node = None
    class_node = None
    for cell in notebook.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        raw = cell.get("source", [])
        source = "".join(raw) if isinstance(raw, list) else str(raw)
        source = "\n".join(
            line for line in source.splitlines()
            if not line.lstrip().startswith(("%", "!"))
        )
        tree = ast.parse(source)
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == wanted_function:
                function_node = node
            elif isinstance(node, ast.ClassDef) and node.name == wanted_class:
                class_node = node
    if function_node is None or class_node is None:
        raise AssertionError("Could not locate inherited vessel coefficient definitions")
    module = ast.Module(body=[function_node, class_node], type_ignores=[])
    namespace = {"np": np, "datetime": datetime}
    exec(compile(module, str(NOTEBOOK), "exec"), namespace)
    return namespace["MyTime"](), namespace[wanted_function]


class PdeVesselMatrixAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vessel, cls.coriolis_matrix = load_vessel_coefficients()

    def test_vessel_mass_damping_and_restoring_coefficients_have_expected_matrix_structure(self):
        for name, matrix in (
            ("MRB", self.vessel.MRB),
            ("MA", self.vessel.MA),
            ("M", self.vessel.M),
            ("D", self.vessel.D),
            ("G", self.vessel.G),
        ):
            with self.subTest(matrix=name):
                np.testing.assert_allclose(matrix, matrix.T, rtol=0.0, atol=1e-12)
                eigenvalues = np.linalg.eigvalsh(matrix)
                if name == "G":
                    self.assertGreaterEqual(float(eigenvalues.min()), -1e-8)
                else:
                    self.assertGreater(float(eigenvalues.min()), 0.0)

    def test_inherited_coriolis_operator_is_not_skew_symmetric_and_does_nonzero_work(self):
        # This deliberately records an unresolved property of the inherited
        # operator. It is not an endorsement of the current implementation.
        nu = np.array([1.0, 2.0, 3.0, 0.1, 0.2, 0.3])
        coriolis = (
            self.coriolis_matrix.__func__(self.vessel.MRB, nu)
            + self.coriolis_matrix.__func__(self.vessel.MA, nu)
        )
        skew_defect = np.linalg.norm(coriolis + coriolis.T)
        power = float(nu @ coriolis @ nu)
        self.assertGreater(skew_defect, 1e6)
        self.assertGreater(abs(power), 1e6)


if __name__ == "__main__":
    unittest.main()
