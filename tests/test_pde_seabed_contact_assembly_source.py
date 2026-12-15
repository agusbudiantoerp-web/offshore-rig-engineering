"""Source guards for the PDE seabed-contact assembly disposition.

These tests intentionally preserve the current exclusion as an explicit,
documented blocker. They do not assert that excluding contact is physically
acceptable and do not activate any contact force.
"""
import json
import unittest
from pathlib import Path


NOTEBOOK = (
    Path(__file__).resolve().parents[1]
    / "engineering_validation"
    / "reviewed_notebooks"
    / "pde_pipe_v33c_reviewed.ipynb"
)


def _code_cells():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    return [
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    ]


class PdeSeabedContactAssemblySourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = _code_cells()
        cls.source = "\n".join(cls.cells)
        cls.static = next(
            cell for cell in cls.cells if "def static_solution(Q, T):" in cell
        )
        cls.dynamic = next(
            cell for cell in cls.cells if "def dynamic_func(t, Q, T):" in cell
        )

    def test_contact_shape_function_helpers_exist_but_are_not_distributed(self):
        self.assertIn("def fun7_1(", self.source)
        self.assertIn("def fun7_2(", self.source)
        self.assertNotIn("fun7_1(", self.static)
        self.assertNotIn("fun7_1(", self.dynamic)

    def test_static_residual_excludes_contact_force(self):
        self.assertIn("f7.append(res_f7)", self.static)
        self.assertRegex(
            self.static,
            r"f_sum\s*=\s*\(f2\s*-\s*f5\s*# \+ f7",
        )

    def test_dynamic_residual_excludes_contact_force(self):
        self.assertIn("f7.append(res_f7)", self.dynamic)
        self.assertRegex(
            self.dynamic,
            r"f_sum\s*=\s*-\(f2 \+ f3 \+ f4 - f5 \+ f6\s*# \+ f7",
        )

    def test_contact_vector_is_only_evaluated_at_lower_node(self):
        self.assertIn("elif j==0:", self.static)
        self.assertIn("elif j==0:", self.dynamic)
        self.assertIn("fun7_2(x_int, x[j],y[j],z[j])", self.static)
        self.assertIn("fun7_2(x_int, x[j],y[j],z[j])", self.dynamic)
        self.assertIn("f7.append(np.zeros(6))", self.static)
        self.assertIn("f7.append(np.zeros(6))", self.dynamic)


    def test_static_vessel_boundary_omits_restoring_force_while_computing_it(self):
        """Record the unresolved static/dynamic vessel-boundary force mismatch."""
        self.assertIn("g_eta = T.G@eta", self.static)
        boundary = self.static.split("F_body = (", 1)[1].split("F_generalized", 1)[0]
        self.assertRegex(boundary, r"(?m)^\s*#\s*g_eta\\s*$")
        self.assertNotRegex(boundary, r"(?m)^\s*g_eta\\s*(?:\\+|$)")

    def test_dynamic_vessel_boundary_includes_restoring_force(self):
        """The dynamic boundary applies g_eta; static equilibrium currently does not."""
        self.assertIn("g_eta = T.G @ eta", self.dynamic)
        boundary = self.dynamic.split("F_body = (", 1)[1].split("F_generalized", 1)[0]
        self.assertRegex(boundary, r"(?m)^\\s*g_eta\\s*$")


if __name__ == "__main__":
    unittest.main()
