import unittest
import numpy as np

from engineering_validation.fixed_leg_modal_audit import (
    mass_normalize_modes,
    project_generalized_force,
    reconstruct_physical_response,
    classical_damping_matrix,
    modal_damping_projection,
)


class FixedLegModalAuditTests(unittest.TestCase):
    def setUp(self):
        self.mass = np.diag([4.69e6, 3.13e6])
        self.stiffness = np.array([[7.35e7, -1.15e8], [-1.15e8, 3.59e8]])
        eigvals, eigvecs = np.linalg.eig(np.linalg.solve(self.mass, self.stiffness))
        self.modes = eigvecs[:, np.argsort(eigvals)]

    def test_mass_normalization(self):
        phi = mass_normalize_modes(self.mass, self.modes)
        np.testing.assert_allclose(phi.T @ self.mass @ phi, np.eye(2), atol=1e-12)

    def test_force_projection_uses_same_physical_force_vector_for_each_mode(self):
        phi = mass_normalize_modes(self.mass, self.modes)
        force = np.array([120.0, -35.0])
        np.testing.assert_allclose(project_generalized_force(phi, force), phi.T @ force)

    def test_reconstruction_is_mode_matrix_times_modal_coordinates(self):
        phi = mass_normalize_modes(self.mass, self.modes)
        modal = np.array([0.25, -0.08])
        expected = np.array([
            phi[0, 0] * modal[0] + phi[0, 1] * modal[1],
            phi[1, 0] * modal[0] + phi[1, 1] * modal[1],
        ])
        np.testing.assert_allclose(reconstruct_physical_response(phi, modal), expected)

    def test_generalized_eigenpairs_and_mass_orthogonality(self):
        eigvals, eigvecs = np.linalg.eig(np.linalg.solve(self.mass, self.stiffness))
        order = np.argsort(eigvals.real)
        eigvals = eigvals.real[order]
        modes = eigvecs[:, order].real
        phi = mass_normalize_modes(self.mass, modes)
        for i, eigenvalue in enumerate(eigvals):
            residual = self.stiffness @ phi[:, i] - eigenvalue * (self.mass @ phi[:, i])
            scale = np.linalg.norm(self.stiffness @ phi[:, i]) + np.linalg.norm(
                eigenvalue * (self.mass @ phi[:, i])
            )
            self.assertLess(np.linalg.norm(residual) / scale, 1e-12)
        np.testing.assert_allclose(phi.T @ self.mass @ phi, np.eye(2), atol=1e-12)

    def test_modal_force_projection_preserves_virtual_work(self):
        phi = mass_normalize_modes(self.mass, self.modes)
        force = np.array([120.0, -35.0])
        modal_force = project_generalized_force(phi, force)
        modal_coordinates = np.array([0.17, -0.04])
        physical_displacement = reconstruct_physical_response(phi, modal_coordinates)
        physical_work = float(force @ physical_displacement)
        modal_work = float(modal_force @ modal_coordinates)
        self.assertAlmostEqual(physical_work, modal_work, places=12)

    def test_mass_normalization_scales_each_mode_without_changing_its_direction(self):
        scaled_modes = self.modes * np.array([7.0, 0.125])[None, :]
        normalized = mass_normalize_modes(self.mass, self.modes)
        normalized_scaled = mass_normalize_modes(self.mass, scaled_modes)
        np.testing.assert_allclose(
            normalized_scaled,
            normalized * np.array([1.0, 1.0])[None, :],
            atol=1e-12,
        )

    def test_invalid_modal_shapes_are_rejected(self):
        with self.assertRaises(ValueError):
            reconstruct_physical_response(self.modes, np.array([1.0]))

    def test_classical_damping_matrix_projects_to_declared_modal_damping(self):
        phi = mass_normalize_modes(self.mass, self.modes)
        wn = np.sqrt(np.sort(np.linalg.eigvals(np.linalg.solve(self.mass, self.stiffness)).real))
        zeta = np.array([0.05, 0.05])
        c = classical_damping_matrix(self.mass, phi, wn, zeta)
        projected = modal_damping_projection(phi, c)
        np.testing.assert_allclose(projected, np.diag(2 * zeta * wn), rtol=1e-10, atol=1e-12)
        np.testing.assert_allclose(c, c.T, atol=1e-10)

    def test_classical_damping_rejects_nonorthogonal_modes(self):
        bad_modes = self.modes.copy()
        bad_modes[:, 1] = bad_modes[:, 0]
        with self.assertRaises(ValueError):
            classical_damping_matrix(self.mass, bad_modes, np.array([1.0, 2.0]), np.array([0.05, 0.05]))


if __name__ == "__main__":
    unittest.main()
