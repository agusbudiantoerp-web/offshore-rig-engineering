import json
import unittest
from pathlib import Path

import numpy as np

from engineering_validation.pde_vessel_generalized_mass import (
    generalized_mass_matrix,
    generalized_velocity_jacobian,
    vessel_mass_mapping_diagnostic,
)

NOTEBOOK = Path(__file__).resolve().parents[1] / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"


class PdeVesselGeneralizedMassTests(unittest.TestCase):
    def setUp(self):
        self.mass = np.diag([2.0, 3.0, 4.0, 5.0, 6.0, 7.0])

    def test_jacobian_determinant_has_cos_phi_factor(self):
        for phi, theta, psi in [(0.0, 0.2, -0.3), (0.4, -0.7, 1.2), (-0.9, 0.5, 0.1)]:
            jac = generalized_velocity_jacobian(phi, theta, psi)
            self.assertAlmostEqual(abs(float(np.linalg.det(jac))), abs(float(np.cos(phi))), places=12)

    def test_generalized_mass_preserves_kinetic_energy(self):
        rates = np.array([0.4, -0.2, 0.8, 0.1, -0.5, 0.3])
        result = vessel_mass_mapping_diagnostic(self.mass, 0.35, -0.42, 0.71, rates)
        self.assertLess(result["kinetic_energy_absolute_residual"], 1e-12)
        self.assertAlmostEqual(
            result["kinetic_energy_body"], result["kinetic_energy_generalized"], places=12
        )

    def test_generalized_mass_is_symmetric_positive_definite_away_from_euler_singularity(self):
        result = generalized_mass_matrix(self.mass, 0.3, -0.2, 0.8)
        np.testing.assert_allclose(result, result.T, atol=1e-12)
        self.assertGreater(float(np.linalg.eigvalsh(result)[0]), 0.0)

    def test_condition_number_grows_toward_phi_half_pi(self):
        regular = vessel_mass_mapping_diagnostic(self.mass, 0.2, 0.1, -0.3, np.ones(6))
        near = vessel_mass_mapping_diagnostic(self.mass, np.pi / 2 - 1e-5, 0.1, -0.3, np.ones(6))
        self.assertGreater(near["jacobian_condition_number"], regular["jacobian_condition_number"] * 1e4)

    def test_invalid_mass_and_rate_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            generalized_mass_matrix(np.eye(5), 0.0, 0.0, 0.0)
        with self.assertRaises(ValueError):
            vessel_mass_mapping_diagnostic(self.mass, 0.0, 0.0, 0.0, np.ones(5))

    def test_reviewed_notebook_uses_the_audited_generalized_mass_transform(self):
        payload = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        source = "\\n".join(
            "".join(c.get("source", [])) if isinstance(c.get("source", []), list) else str(c.get("source", ""))
            for c in payload.get("cells", []) if c.get("cell_type") == "code"
        )
        self.assertIn("Ret_e_t(φ[j],θ[j],ψ[j]).T @ Πe(φ[j],θ[j],ψ[j])", source)
        self.assertIn("M_generalized = J.T @ T.M @ J", source)


if __name__ == "__main__":
    unittest.main()
