import json
import unittest
from pathlib import Path

import numpy as np

from engineering_validation.pde_vessel_kinematics import (
    euler_map_derivative_residual,
    euler_rate_to_spatial_omega,
    rotation_kinematic_residual,
    rotation_matrix,
)


NOTEBOOK = Path(__file__).resolve().parents[1] / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"


class PdeVesselKinematicsTests(unittest.TestCase):
    def test_rotation_is_orthogonal_and_proper(self):
        for angles in [(0.0, 0.0, 0.0), (0.3, -0.4, 0.8), (1.1, 0.6, -2.0)]:
            r = rotation_matrix(*angles)
            np.testing.assert_allclose(r.T @ r, np.eye(3), atol=1e-12)
            self.assertAlmostEqual(float(np.linalg.det(r)), 1.0, places=12)

    def test_euler_rate_map_matches_spatial_angular_velocity(self):
        self.assertLess(rotation_kinematic_residual(0.3, -0.4, 0.8, np.array([0.2, -0.5, 0.7])), 1e-9)

    def test_analytic_euler_map_derivative_matches_finite_difference(self):
        self.assertLess(euler_map_derivative_residual(0.3, -0.4, np.array([0.2, -0.5, 0.7])), 1e-9)

    def test_reviewed_notebook_uses_same_rotation_and_rate_map(self):
        payload = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        source = "\n".join(
            "".join(c.get("source", [])) if isinstance(c.get("source", []), list) else str(c.get("source", ""))
            for c in payload.get("cells", []) if c.get("cell_type") == "code"
        )
        self.assertIn("def Ret_e_t(", source)
        self.assertIn("def Πe(", source)
        self.assertIn("def dΠ(", source)
        self.assertIn("def body_frame_nu(", source)
        self.assertIn("Cθ @ Cφ @ Cψ", source)
        self.assertIn("Πe(phi, theta, psi) @ np.array([dphi, dtheta, dpsi])", source)


if __name__ == "__main__":
    unittest.main()
