import json
import unittest
from pathlib import Path
import numpy as np
from engineering_validation.pde_hydrodynamic_drag_audit import anisotropic_drag_global

class PdeHydrodynamicDragAuditTests(unittest.TestCase):
    def test_aligned_pipe_reduces_to_local_quadratic_drag(self):
        velocity = np.array([2.0, -1.0, 0.5])
        current = np.array([0.5, 0.0, -0.5])
        coefficients = np.array([1.0, 1.5, 2.0])
        actual = anisotropic_drag_global(np.eye(3), velocity, current, 0.75, 1025.0, coefficients)
        relative = velocity - current
        transverse_speed = np.linalg.norm(relative[1:])
        expected_shape = np.array([
            abs(relative[0]) * relative[0],
            transverse_speed * relative[1],
            transverse_speed * relative[2],
        ])
        expected = 0.5 * 0.75 * 1025.0 * coefficients * expected_shape
        np.testing.assert_allclose(actual, expected)

    def test_rotated_pipe_axial_drag_follows_pipe_axis(self):
        angle = np.pi / 2.0
        rotation = np.array([
            [np.cos(angle), -np.sin(angle), 0.0],
            [np.sin(angle), np.cos(angle), 0.0],
            [0.0, 0.0, 1.0],
        ])
        # Global velocity and current are chosen so the relative flow is
        # purely axial in the rotated pipe-local frame.
        velocity_global = rotation @ np.array([2.0, 0.0, 0.0])
        current_global = rotation @ np.array([0.5, 0.0, 0.0])
        actual = anisotropic_drag_global(
            rotation, velocity_global, current_global, 0.5, 1000.0, [1, 1, 1]
        )
        expected = rotation @ np.array([0.5 * 0.5 * 1000.0 * 1.5**2, 0.0, 0.0])
        np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)

    def test_transverse_drag_uses_combined_transverse_speed(self):
        velocity = np.array([0.0, 3.0, 4.0])
        actual = anisotropic_drag_global(np.eye(3), velocity, [0, 0, 0], 1.0, 1000.0, [1, 1, 1])
        expected = 0.5 * 1000.0 * np.array([0.0, 15.0, 20.0])
        np.testing.assert_allclose(actual, expected)

    def test_drag_is_objective_under_common_global_rotation(self):
        angle = 0.73
        rotation_z = np.array([[np.cos(angle), -np.sin(angle), 0.0],
                               [np.sin(angle), np.cos(angle), 0.0],
                               [0.0, 0.0, 1.0]])
        velocity = np.array([2.0, -0.4, 0.8])
        current = np.array([0.2, 0.1, -0.1])
        coefficients = np.array([0.8, 1.4, 1.7])
        force = anisotropic_drag_global(np.eye(3), velocity, current, 0.6, 1025.0, coefficients)
        rotated_force = anisotropic_drag_global(rotation_z, rotation_z @ velocity, rotation_z @ current, 0.6, 1025.0, coefficients)
        np.testing.assert_allclose(rotated_force, rotation_z @ force, rtol=1e-12, atol=1e-12)

    def test_rejects_non_rotation_matrix(self):
        with self.assertRaisesRegex(ValueError, "orthonormal"):
            anisotropic_drag_global(np.diag([2.0, 1.0, 1.0]), [1, 0, 0], [0, 0, 0], 1, 1025, [1, 1, 1])

    def test_rejects_invalid_coefficients_and_geometry(self):
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            anisotropic_drag_global(np.eye(3), [1, 0, 0], [0, 0, 0], 1, 1025, [1, -1, 1])
        with self.assertRaisesRegex(ValueError, "diameter"):
            anisotropic_drag_global(np.eye(3), [1, 0, 0], [0, 0, 0], 0, 1025, [1, 1, 1])

    def test_rejects_nonfinite_and_overflowing_inputs(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            anisotropic_drag_global(np.eye(3), [np.inf, 0, 0], [0, 0, 0], 1, 1025, [1, 1, 1])
        with self.assertRaises(FloatingPointError):
            anisotropic_drag_global(np.eye(3), [1e200, 0, 0], [0, 0, 0], 1, 1025, [1e200, 1, 1])

    def test_rejects_overflow_in_combined_transverse_speed(self):
        # Each component is finite, but their Euclidean norm exceeds float range.
        with self.assertRaises(FloatingPointError):
            anisotropic_drag_global(
                np.eye(3), [0.0, 1e308, 1e308], [0.0, 0.0, 0.0],
                1.0, 1025.0, [1.0, 1.0, 1.0],
            )

    def test_reviewed_notebook_uses_source_backed_local_frame_drag(self):
        path = Path(__file__).resolve().parents[1] / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        code = "\\n".join("".join(cell.get("source", [])) for cell in notebook["cells"] if cell.get("cell_type") == "code")
        drag = next("".join(cell.get("source", [])) for cell in notebook["cells"] if cell.get("cell_type") == "code" and "def f_t_d(" in "".join(cell.get("source", [])))
        self.assertIn("anisotropic_drag_global", code)
        self.assertIn("current_global = np.array([dv1_curr, dv2_curr, dv3_curr])", drag)
        self.assertIn("Ret_e_t(φ,θ,ψ)", drag)
        self.assertIn("f_t_d(dx,dy,dz,φ,θ,ψ)", code)
        self.assertNotIn("Ret_e_t(φ,θ,ψ)@f_t_d(dx,dy,dz)", code)
        self.assertNotIn("np.sqrt(vr2**2 + vr3**2)", drag)
        self.assertTrue(all(cell.get("execution_count") is None and not cell.get("outputs") for cell in notebook["cells"] if cell.get("cell_type") == "code"))

if __name__ == "__main__":
    unittest.main()
