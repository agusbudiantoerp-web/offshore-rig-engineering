import ast
from pathlib import Path
import unittest


APP_PATH = Path(__file__).parents[1] / "ocean_intella" / "quacking_dolphin" / "app.py"


class QuackingDolphinAppSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APP_PATH.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_streamlit_app_source_parses(self):
        self.assertIsInstance(self.tree, ast.Module)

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

    def test_app_uses_validated_assistant_response_extractor(self):
        self.assertIn("extract_assistant_text", self.source)
        self.assertIn('result.get("messages")', self.source)
        self.assertNotIn('result["messages"][-1]', self.source)

    def test_agent_errors_do_not_echo_raw_exception_details_to_users(self):
        self.assertIn("Check the deployment logs", self.source)
        self.assertNotIn("Technical detail:", self.source)


if __name__ == "__main__":
    unittest.main()
