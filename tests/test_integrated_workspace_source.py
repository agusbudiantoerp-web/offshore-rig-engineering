import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]
APP = ROOT / "ocean_intella" / "quacking_dolphin" / "app.py"
HUB = ROOT / "ocean_intella" / "quacking_dolphin" / "pages" / "10_Offshore_Installation_Engineering_Hub.py"


class IntegratedWorkspaceSourceTests(unittest.TestCase):
    def test_home_and_installation_hub_parse(self):
        ast.parse(APP.read_text(encoding="utf-8"))
        ast.parse(HUB.read_text(encoding="utf-8"))

    def test_home_exposes_both_engineering_domains(self):
        source = APP.read_text(encoding="utf-8")
        self.assertIn("A. Offshore Structural Engineering", source)
        self.assertIn("B. Offshore Installation Engineering", source)
        self.assertIn("pages/0_Main_Structure_Model_Builder.py", source)
        self.assertIn("pages/10_Offshore_Installation_Engineering_Hub.py", source)

    def test_installation_hub_discloses_integration_status(self):
        source = HUB.read_text(encoding="utf-8")
        for term in ("robotic_pipe", "OTEC_pipe", "PDE_pipe", "pipelay_profile_optimization",
                     "REVIEW REQUIRED", "integration pending"):
            self.assertIn(term, source)


if __name__ == "__main__":
    unittest.main()
