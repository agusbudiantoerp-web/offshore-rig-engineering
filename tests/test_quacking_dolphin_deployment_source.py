import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]
APP_DIR = ROOT / "ocean_intella" / "quacking_dolphin"


class QuackingDolphinDeploymentSourceTests(unittest.TestCase):
    def test_logic_module_parses(self):
        source = (APP_DIR / "logic.py").read_text(encoding="utf-8")
        ast.parse(source)

    def test_api_key_can_come_from_environment_or_streamlit_secrets(self):
        source = (APP_DIR / "logic.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("GROQ_API_KEY")', source)
        self.assertIn('st.secrets.get("GROQ_API_KEY")', source)

    def test_streamlit_secrets_fallback_is_defined_only_once(self):
        source = (APP_DIR / "logic.py").read_text(encoding="utf-8")
        self.assertEqual(source.count('st.secrets.get("GROQ_API_KEY")'), 1)

    def test_no_real_api_key_is_committed_in_example(self):
        example = (ROOT / ".streamlit" / "secrets.toml.example").read_text(encoding="utf-8")
        self.assertIn("replace-with-your-groq-api-key", example)
        self.assertNotIn("gsk_", example)

    def test_runtime_requirements_cover_streamlit_agent_and_numeric_stack(self):
        requirements = (APP_DIR / "requirements.txt").read_text(encoding="utf-8")
        for package in ("streamlit", "langgraph", "langchain-openai", "numpy", "pydantic"):
            with self.subTest(package=package):
                self.assertIn(package, requirements)

    def test_readme_documents_deployment_entrypoint_and_secret(self):
        readme = (APP_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("ocean_intella/quacking_dolphin/app.py", readme)
        self.assertIn("GROQ_API_KEY", readme)
        self.assertNotIn("OPENAI_API_KEY", readme)

    def test_live_tool_schema_preserves_fractional_numeric_inputs(self):
        source = (APP_DIR / "logic.py").read_text(encoding="utf-8")
        self.assertNotIn(": int = Field", source)
        self.assertGreaterEqual(source.count(": float = Field"), 20)
        self.assertIn("allow_inf_nan=False", source)

    def test_live_tool_runs_shared_preflight_before_solver_equations(self):
        source = (APP_DIR / "logic.py").read_text(encoding="utf-8")
        self.assertIn("StaticPipelayInputs", source)
        self.assertIn("run_validated_static_pipelay(preflight_inputs)", source)
        self.assertNotIn("validate_static_pipelay_inputs(preflight_inputs)", source)
        self.assertNotIn("Pi = 3.14", source)

    def test_local_streamlit_secrets_are_git_ignored(self):
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".streamlit/secrets.toml", gitignore)


if __name__ == "__main__":
    unittest.main()
