"""Source-extracted structural tests for the reviewed PDE vessel model.

Only the literal coefficient class and pure Coriolis helper are executed.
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
            if isinstance(node, ast.FunctionDef) and node.name == "coriolis_matrix":
                function_node = node
            elif isinstance(node, ast.ClassDef) and node.name == "MyTime":
                class_node = node
    if function_node is None or class_node is None:
        raise AssertionError("Could not locate reviewed vessel coefficient definitions")
    module = ast.Module(body=[function_node, class_node], type_ignores=[])
    namespace = {"np": np, "datetime": datetime}
    exec(compile(module, str(NOTEBOOK), "exec"), namespace)
    return namespace["MyTime"](), namespace["coriolis_matrix"]


def mss_m2c_reference(M, nu):
    """Independent Python transcription of cybergalactic/MSS LIBRARY/modeling/m2c.m."""
    M = 0.5 * (np.asarray(M, dtype=float) + np.asarray(M, dtype=float).T)
    nu = np.asarray(nu, dtype=float)
    M11, M12, M22 = M[:3, :3], M[:3, 3:], M[3:, 3:]
    p1 = M11 @ nu[:3] + M12 @ nu[3:]
    p2 = M12.T @ nu[:3] + M22 @ nu[3:]

    def S(v):
        return np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])

    return np.block([[np.zeros((3, 3)), -S(p1)], [-S(p1), -S(p2)]])


class PdeVesselMatrixAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vessel, coriolis_matrix = load_vessel_coefficients()
        # Prevent Python's function descriptor from binding the test instance as `self`.
        cls.coriolis_matrix = staticmethod(coriolis_matrix)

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

    def test_reviewed_coriolis_matches_independent_mss_m2c_reference_for_mrb_and_added_mass(self):
        nu = np.array([1.0, 2.0, 3.0, 0.1, 0.2, 0.3])
        for name, mass in (("MRB", self.vessel.MRB), ("MA", self.vessel.MA)):
            with self.subTest(matrix=name):
                actual = self.coriolis_matrix(mass, nu)
                expected = mss_m2c_reference(mass, nu)
                np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=1e-8)

    def test_rigid_body_and_added_mass_coriolis_matrices_are_skew_symmetric(self):
        nu = np.array([1.0, 2.0, 3.0, 0.1, 0.2, 0.3])
        for name, mass in (("MRB", self.vessel.MRB), ("MA", self.vessel.MA)):
            with self.subTest(matrix=name):
                coriolis = self.coriolis_matrix(mass, nu)
                np.testing.assert_allclose(coriolis + coriolis.T, 0.0, rtol=0.0, atol=1e-7)
                self.assertAlmostEqual(float(nu @ coriolis @ nu), 0.0, delta=1e-6)

    def test_coriolis_helper_rejects_invalid_shapes_and_nonfinite_values(self):
        with self.assertRaises(ValueError):
            self.coriolis_matrix(np.eye(3), np.ones(6))
        with self.assertRaises(ValueError):
            self.coriolis_matrix(np.eye(6), np.ones(5))
        invalid = np.eye(6)
        invalid[0, 0] = np.nan
        with self.assertRaises(ValueError):
            self.coriolis_matrix(invalid, np.ones(6))
        with self.assertRaises(ValueError):
            self.coriolis_matrix(np.eye(6), np.array([1, 2, 3, 4, 5, np.inf]))

    def test_reviewed_notebook_uses_mss_momentum_partition_not_sparse_template(self):
        notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        sources = [
            "".join(c.get("source", [])) if isinstance(c.get("source", []), list)
            else str(c.get("source", ""))
            for c in notebook.get("cells", [])
        ]
        function_source = next(s for s in sources if "def coriolis_matrix(M, nu):" in s)
        self.assertIn("p1 = M11 @ nu1 + M12 @ nu2", function_source)
        self.assertIn("p2 = M12.T @ nu1 + M22 @ nu2", function_source)
        self.assertNotIn("L[1, 5]", function_source)


if __name__ == "__main__":
    unittest.main()
