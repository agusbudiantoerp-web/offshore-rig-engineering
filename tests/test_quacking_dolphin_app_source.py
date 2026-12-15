import ast
from pathlib import Path
import unittest


APP_PATH = Path(__file__).parents[1] / "ocean_intella" / "quacking_dolphin" / "pages" / "2_Quacking_Dolphin_Pipelay_Assistant.py"
HOME_APP_PATH = Path(__file__).parents[1] / "ocean_intella" / "quacking_dolphin" / "app.py"
LOGIC_PATH = Path(__file__).parents[1] / "ocean_intella" / "quacking_dolphin" / "logic.py"


class QuackingDolphinAppSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APP_PATH.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        cls.home_source = HOME_APP_PATH.read_text(encoding="utf-8")
        cls.home_tree = ast.parse(cls.home_source)
        cls.logic_source = LOGIC_PATH.read_text(encoding="utf-8")
        cls.logic_tree = ast.parse(cls.logic_source)

    def test_streamlit_app_source_parses(self):
        self.assertIsInstance(self.tree, ast.Module)
        self.assertIsInstance(self.home_tree, ast.Module)

    def test_home_page_is_the_central_streamlit_workspace(self):
        self.assertIn("Offshore RIG Engineering Workbench", self.home_source)
        self.assertIn("pages/1_Offshore_Structural_Benchmarks.py", self.home_source)
        self.assertIn("pages/2_Quacking_Dolphin_Pipelay_Assistant.py", self.home_source)

    def test_chat_input_processing_is_guarded_by_prompt(self):
        self.assertIn("if prompt:", self.source)
        self.assertLess(self.source.index("if prompt:"), self.source.index("agent.invoke"))

    def test_agent_does_not_use_shared_hard_coded_thread_id(self):
        self.assertNotIn('"thread_id": "abc321"', self.source)
        self.assertNotIn("'thread_id': 'abc321'", self.source)
        self.assertNotIn("from langgraph.checkpoint.memory", self.source)

    def test_only_user_and_assistant_messages_are_rendered(self):
        self.assertIn('message["role"] in ("user", "assistant")', self.source)

    def test_engineering_system_prompt_requires_human_review(self):
        self.assertIn("qualified", self.source.lower())
        self.assertIn("preliminary", self.source.lower())

    def test_system_prompt_discloses_static_pipelay_model_limitations(self):
        required_disclosures = (
            "tonne-force (tonnef)",
            "not code acceptance checks",
            "zero-shear plane-stress",
            "Shear stress",
            "finite-friction roller recurrence",
            "does not validate the friction law",
            "no explicit sliding-direction selector",
            "deployment versus recovery",
            "Never infer PASS, SAFE, FIT FOR PURPOSE",
        )
        for disclosure in required_disclosures:
            with self.subTest(disclosure=disclosure):
                self.assertIn(disclosure, self.source)

    def test_app_uses_validated_assistant_response_extractor(self):
        self.assertIn("extract_assistant_text", self.source)
        self.assertIn('result.get("messages")', self.source)
        self.assertNotIn('result["messages"][-1]', self.source)

    def test_agent_errors_do_not_echo_raw_exception_details_to_users(self):
        self.assertIn("Check the deployment logs", self.source)
        self.assertNotIn("Technical detail:", self.source)

    def test_missing_api_key_does_not_abort_logic_module_import(self):
        self.assertIn(
            "MODEL = DialogModel(GROQ_MODEL, GROQ_API_KEY) if GROQ_API_KEY else None",
            self.logic_source,
        )
        self.assertNotIn('raise RuntimeError(\n        "GROQ_API_KEY is not configured.', self.logic_source)

    def test_whitespace_only_api_key_is_normalized_to_missing(self):
        self.assertIn("GROQ_API_KEY = GROQ_API_KEY.strip() or None", self.logic_source)

    def test_missing_api_key_displays_setup_guidance_and_disables_chat(self):
        self.assertIn("if MODEL is None:", self.source)
        self.assertIn("Tambahkan GROQ_API_KEY pada Streamlit Secrets", self.source)
        self.assertIn("prompt = None", self.source)

    def test_live_pipelay_tool_delegates_to_validated_legacy_adapter(self):
        tool_function = next(
            node for node in self.logic_tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "get_static_pipelay_res"
        )
        function_source = ast.get_source_segment(self.logic_source, tool_function)
        self.assertIn("run_validated_static_pipelay(preflight_inputs)", function_source)
        self.assertNotIn("def T2(", function_source)
        self.assertNotIn("np.sqrt(", function_source)

    def test_live_pipelay_tool_labels_tension_units_and_preliminary_status(self):
        self.assertIn('"top_tension_unit": "tonnef"', self.logic_source)
        self.assertIn('"top_tension_kN": result["top_tension_kN"]', self.logic_source)
        self.assertIn('"assessment_status": result["assessment_status"]', self.logic_source)

    def test_provider_is_groq_openai_compatible_endpoint_only(self):
        self.assertIn('GROQ_BASE_URL = "https://api.groq.com/openai/v1"', self.logic_source)
        self.assertIn('GROQ_MODEL = "openai/gpt-oss-120b"', self.logic_source)
        self.assertNotIn("OPENAI_API_KEY", self.logic_source)


if __name__ == "__main__":
    unittest.main()
