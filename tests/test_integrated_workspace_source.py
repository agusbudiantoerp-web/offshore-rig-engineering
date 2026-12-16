import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).parents[1]
APP = ROOT / "ocean_intella" / "quacking_dolphin" / "app.py"
PAGES = ROOT / "ocean_intella" / "quacking_dolphin" / "pages"
INSTALL_HUB = PAGES / "10_Offshore_Installation_Engineering_Hub.py"
RACK_HUB = PAGES / "11_Onshore_Pipe_Rack_Engineering.py"

class IntegratedWorkspaceSourceTests(unittest.TestCase):
    def test_workspace_pages_parse(self):
        for path in (APP, INSTALL_HUB, RACK_HUB):
            ast.parse(path.read_text(encoding="utf-8"))

    def test_home_exposes_three_domains_and_shared_setup(self):
        source = APP.read_text(encoding="utf-8")
        for term in ("A. Offshore Structural Engineering", "B. Offshore Installation Engineering",
                     "C. Onshore Structural Engineering", "pages/11_Onshore_Pipe_Rack_Engineering.py",
                     "pages/3_Project_Setup.py", "Engineering domains", "Domain-specific"):
            self.assertIn(term, source)

    def test_installation_hub_discloses_integration_status(self):
        source = INSTALL_HUB.read_text(encoding="utf-8")
        for term in ("robotic_pipe", "OTEC_pipe", "PDE_pipe", "pipelay_profile_optimization",
                     "REVIEW REQUIRED", "integration pending"):
            self.assertIn(term, source)

    def test_pipe_rack_page_routes_to_shared_engineering_modules(self):
        source = RACK_HUB.read_text(encoding="utf-8")
        for term in ("pages/0_Main_Structure_Model_Builder.py",
                     "pages/8_FEM_Load_Cases_And_Structural_Response.py",
                     "pages/6_Connection_Detail_And_Joint_Design.py",
                     "pages/9_FEM_Validation_And_Design_Checks.py",
                     "REVIEW REQUIRED", "piping flexibility/stress analysis"):
            self.assertIn(term, source)

if __name__ == "__main__":
    unittest.main()
