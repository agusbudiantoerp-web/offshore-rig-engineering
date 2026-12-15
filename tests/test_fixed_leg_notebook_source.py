import json
import unittest
from pathlib import Path

import numpy as np

from engineering_validation.fixed_leg_modal_audit import (
    mass_normalize_modes,
    project_generalized_force,
    reconstruct_physical_response,
)


NOTEBOOK = Path(__file__).resolve().parents[1] / (
    "engineering_validation/reviewed_notebooks/fixed_leg_platform_reviewed.ipynb"
)


class FixedLegNotebookSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        cls.cells = [
            "".join(cell.get("source", []))
            for cell in notebook["cells"]
            if cell.get("cell_type") == "code"
        ]

    def test_wave_kinematics_uses_declared_wave_frequency_for_all_load_components(self):
        response_source = next(source for source in self.cells if "p1, err1 = quad" in source)
        self.assertIn("args=(t_, Nl, Dl, float(omega))", response_source)
        self.assertGreaterEqual(response_source.count("float(omega)"), 3)
        self.assertIn("args=(t_, Nc, Dc, float(omega))", response_source)
        self.assertNotIn("q_, 0, -(d-l2),args=(t_, Nl, Dl, float(omega1))", response_source)
        self.assertNotIn("q_, -d, -(d-l2),args=(t_, Nl, Dl,float(omega2))", response_source)

    def test_physical_response_is_reconstructed_from_mode_matrix(self):
        response_source = next(source for source in self.cells if "p1, err1 = quad" in source)
        self.assertIn("physical_response = X * Matrix([y1, y2])", response_source)
        self.assertIn("xi1 = float(physical_response[0])", response_source)
        self.assertIn("xi2 = float(physical_response[1])", response_source)
        self.assertNotIn("np.dot(x1.T", response_source)
        self.assertNotIn("np.dot(x2.T", response_source)

    def test_notebook_modes_are_mass_normalized_and_reconstructed_consistently(self):
        mass = np.diag([4.69e6, 3.13e6])
        stiffness = np.array([[7.35e7, -1.15e8], [-1.15e8, 3.59e8]])
        eigvals, eigvecs = np.linalg.eig(np.linalg.solve(mass, stiffness))
        order = np.argsort(eigvals)
        phi = mass_normalize_modes(mass, eigvecs[:, order])
        np.testing.assert_allclose(phi.T @ mass @ phi, np.eye(2), atol=1e-12)
        np.testing.assert_allclose(phi.T @ stiffness @ phi, np.diag(eigvals[order]), rtol=1e-10, atol=1e-10)
        force = np.array([2.5e4, -1.1e4])
        modal_force = project_generalized_force(phi, force)
        modal_response = np.array([0.012, -0.004])
        physical = reconstruct_physical_response(phi, modal_response)
        np.testing.assert_allclose(modal_force, phi.T @ force)
        np.testing.assert_allclose(physical, phi @ modal_response)


if __name__ == "__main__":
    unittest.main()
