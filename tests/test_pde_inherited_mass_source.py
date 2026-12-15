"""Source guards for inherited PDE pipe mass and rotary-inertia assumptions."""
import json
import unittest
from pathlib import Path


NOTEBOOK = (
    Path(__file__).resolve().parents[1]
    / "engineering_validation"
    / "reviewed_notebooks"
    / "pde_pipe_v33c_reviewed.ipynb"
)


def _code():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    return "".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )


class PdeInheritedMassSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = _code()

    def test_inherited_line_mass_value_and_submerged_weight_comment_are_preserved(self):
        self.assertIn("mp = 125.90", self.source)
        self.assertIn("(submerged pipe weight) [kg/m]", self.source)

    def test_same_scalar_is_used_for_translational_inertia_and_gravity(self):
        self.assertIn("A=mp*1/2*(1-x_int)*1/2*(1+x_int)*np.identity(3)", self.source)
        self.assertIn("fe_g = np.array([0,0, -mp*9.81])", self.source)

    def test_net_submerged_mass_parameter_is_reused_as_inertial_mass(self):
        """Eq. 28 uses physical mass; Eq. 33 applies buoyancy separately."""
        # Source-paper Eq. 28 uses physical pipe mass in translational inertia;
        # Eq. 33 applies buoyancy separately in the restoring-force term.
        inertia_assignment = "A=mp*1/2*(1-x_int)*1/2*(1+x_int)*np.identity(3)"
        gravity_assignment = "fe_g = np.array([0,0, -mp*9.81])"
        self.assertIn(inertia_assignment, self.source)
        self.assertIn(gravity_assignment, self.source)
        self.assertIn("qw = 1025", self.source)
        self.assertIn("d0 = 0.762", self.source)
        self.assertIn("dI = (762-33*2)/1000", self.source)

    def test_rotary_inertia_uses_homogeneous_annular_line_mass_formulas(self):
        self.assertIn("I1=(1/2)*mp*((d0/2)**2+(dI/2)**2)", self.source)
        self.assertIn("I2 = (1/12)*mp*(3*(d0/2)**2+3*(dI/2)**2)", self.source)
        self.assertIn("I3 = I2", self.source)

    def test_independent_mass_diagnostic_is_not_wired_into_solver(self):
        self.assertNotIn("compare_inherited_mass_parameter(", self.source)
        self.assertNotIn("compare_inherited_rotary_inertia(", self.source)


if __name__ == "__main__":
    unittest.main()
