"""Algebraic regression checks for PDE pipelay rigid-body kinematics.

These tests execute only the three pure kinematic helper definitions extracted
from the reviewed notebook. They do not execute notebook cells or the solver.
"""
import ast
import json
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"


def load_kinematic_helpers():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    wanted = {"Ret_e_t", "Πe", "dΠ"}
    found = {}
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
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in wanted:
                found[node.name] = node
    if set(found) != wanted:
        raise AssertionError(f"Missing kinematic helper(s): {sorted(wanted - set(found))}")
    module = ast.Module(body=[found[name] for name in ("Ret_e_t", "Πe", "dΠ")], type_ignores=[])
    namespace = {"np": np}
    exec(compile(module, str(NOTEBOOK), "exec"), namespace)
    return namespace


class PdeKinematicIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_kinematic_helpers()

    def test_rotation_matrix_is_proper_orthogonal_for_representative_angles(self):
        rotation = self.helpers["Ret_e_t"]
        for phi, theta, psi in (
            (0.0, 0.0, 0.0),
            (0.31, -0.47, 0.82),
            (-1.1, 0.63, -0.24),
            (1.2, 1.0, 2.4),
        ):
            with self.subTest(phi=phi, theta=theta, psi=psi):
                matrix = rotation(phi, theta, psi)
                np.testing.assert_allclose(matrix.T @ matrix, np.eye(3), rtol=0.0, atol=2e-14)
                self.assertAlmostEqual(float(np.linalg.det(matrix)), 1.0, places=13)

    def test_dPi_matches_directional_time_derivative_of_Pi(self):
        pi = self.helpers["Πe"]
        dpi = self.helpers["dΠ"]
        cases = (
            (0.31, -0.47, 0.82, 0.2, -0.1, 0.7),
            (-1.1, 0.63, -0.24, 0.5, 0.3, -0.8),
            (1.2, 1.0, 2.4, -0.4, 0.6, 0.2),
        )
        eps = 1e-6
        for phi, theta, psi, dphi, dtheta, dpsi in cases:
            with self.subTest(phi=phi, theta=theta, psi=psi):
                finite_difference = (
                    pi(phi + eps*dphi, theta + eps*dtheta, psi + eps*dpsi)
                    - pi(phi - eps*dphi, theta - eps*dtheta, psi - eps*dpsi)
                ) / (2.0*eps)
                np.testing.assert_allclose(
                    dpi(phi, theta, psi, dphi, dtheta, dpsi),
                    finite_difference,
                    rtol=2e-8,
                    atol=2e-9,
                )


if __name__ == "__main__":
    unittest.main()
