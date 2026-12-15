import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]
APP = ROOT / "ocean_intella" / "quacking_dolphin" / "app.py"
PROJECT_PAGE = ROOT / "ocean_intella" / "quacking_dolphin" / "pages" / "3_Project_Setup.py"


class ProjectSetupPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_source = APP.read_text(encoding="utf-8")
        cls.page_source = PROJECT_PAGE.read_text(encoding="utf-8")
        cls.app_tree = ast.parse(cls.app_source)
        cls.page_tree = ast.parse(cls.page_source)

    def test_project_setup_page_and_home_parse(self):
        self.assertIsInstance(self.app_tree, ast.Module)
        self.assertIsInstance(self.page_tree, ast.Module)

    def test_home_links_to_project_setup(self):
        self.assertIn("pages/3_Project_Setup.py", self.app_source)
        self.assertIn("Open Project Setup", self.app_source)

    def test_register_captures_project_and_document_provenance(self):
        for field in (
            "project_name", "project_code", "client", "facility_type",
            "project_phase", "design_basis_ref", "metocean_ref",
            "structural_ref", "geotechnical_ref", "input_status",
            "reviewer", "review_date", "limitations",
        ):
            with self.subTest(field=field):
                self.assertIn(field, self.page_source)

    def test_register_is_exportable_and_session_scoped(self):
        self.assertIn('st.session_state["offshore_rig_project_register"]', self.page_source)
        self.assertIn("st.download_button(", self.page_source)
        self.assertIn("application/json", self.page_source)

    def test_register_does_not_claim_engineering_approval(self):
        self.assertIn("NOT ESTABLISHED BY THIS REGISTER", self.page_source)
        self.assertIn("no solver execution", self.page_source.lower())
        self.assertIn("operational authorization", self.page_source.lower())


if __name__ == "__main__":
    unittest.main()
