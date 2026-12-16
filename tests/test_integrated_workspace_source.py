import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).parents[1]
APP = ROOT / "ocean_intella" / "quacking_dolphin" / "app.py"
PAGES = ROOT / "ocean_intella" / "quacking_dolphin" / "pages"
INSTALL_HUB = PAGES / "10_Offshore_Installation_Engineering_Hub.py"
RACK_HUB = PAGES / "11_Onshore_Pipe_Rack_Engineering.py"
ROBOTIC_HUB = PAGES / "12_Robotic_Pipelay_And_Optimization.py"
PROJECT_SETUP = PAGES / "3_Project_Setup.py"

class IntegratedWorkspaceSourceTests(unittest.TestCase):
    def test_workspace_pages_parse(self):
        for path in (APP, INSTALL_HUB, RACK_HUB, ROBOTIC_HUB, PROJECT_SETUP):
            ast.parse(path.read_text(encoding="utf-8"))

    def test_home_exposes_three_domains_shared_setup_and_robotic_workspace(self):
        source = APP.read_text(encoding="utf-8")
        for term in ("A. Offshore Structural Engineering", "B. Offshore Installation Engineering",
                     "C. Onshore Structural Engineering", "pages/11_Onshore_Pipe_Rack_Engineering.py",
                     "pages/12_Robotic_Pipelay_And_Optimization.py", "pages/3_Project_Setup.py",
                     "Engineering domains", "Domain-specific"):
            self.assertIn(term, source)

    def test_shared_project_setup_supports_three_domains_and_pipelay_spreads(self):
        source = PROJECT_SETUP.read_text(encoding="utf-8")
        for term in ("Offshore Structural Engineering", "Offshore Installation Engineering",
                     "Onshore Structural Engineering", "Robotic S-lay pipelay spread",
                     "Onshore pipe rack", "engineering_domains", "schema_version"):
            self.assertIn(term, source)

    def test_installation_hub_discloses_integration_status(self):
        source = INSTALL_HUB.read_text(encoding="utf-8")
        for term in ("robotic_pipe", "OTEC_pipe", "PDE_pipe", "pipelay_profile_optimization",
                     "J-lay-specific solver not identified", "REVIEW REQUIRED"):
            self.assertIn(term, source)

    def test_pipe_rack_page_routes_to_shared_engineering_modules(self):
        source = RACK_HUB.read_text(encoding="utf-8")
        for term in ("pages/0_Main_Structure_Model_Builder.py",
                     "pages/8_FEM_Load_Cases_And_Structural_Response.py",
                     "pages/6_Connection_Detail_And_Joint_Design.py",
                     "pages/9_FEM_Validation_And_Design_Checks.py",
                     "REVIEW REQUIRED", "piping flexibility/stress analysis"):
            self.assertIn(term, source)

    def test_robotic_pipelay_page_exposes_project_solver_workflows_and_gaps(self):
        source = ROBOTIC_HUB.read_text(encoding="utf-8")
        for term in ("Run original S-lay v8a notebook",
                     "Run project pipelay GA optimization",
                     "Download GA calculation report (PDF)",
                     "tau_stinger", "J-lay", "REVIEW REQUIRED"):
            self.assertIn(term, source)

    def test_slay_source_map_and_saved_baseline_are_present(self):
        source_map = ROOT / "engineering_validation" / "ROBOTIC_SLAY_SOURCE_TO_VARIABLE_MAP.md"
        baseline = ROOT / "engineering_validation" / "fixtures" / "robotic_slay_saved_baseline.json"
        text = source_map.read_text(encoding="utf-8")
        for term in ("pipe_weight_per_unit_length", "solve_ivp", "tau_stinger",
                     "KeyboardInterrupt", "J-lay source search", "one constant `dt`"):
            self.assertIn(term, text)
        import json
        record = json.loads(baseline.read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "SAVED_NOTEBOOK_SNAPSHOT_NOT_REPRODUCED")
        self.assertFalse(record["v8b"]["dynamic_snapshot"]["accepted_dynamic_baseline_available"])
        self.assertEqual(record["dynamic_time_step_sensitivity"]["status"], "NOT_RUN")
        self.assertEqual(len(record["mesh_profile_reference"]["cases"]), 3)

if __name__ == "__main__":
    unittest.main()
