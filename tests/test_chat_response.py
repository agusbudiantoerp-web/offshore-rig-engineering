import unittest

from engineering_validation.chat_response import extract_assistant_text


class ChatResponseTests(unittest.TestCase):
    def test_extracts_latest_assistant_string_and_ignores_tool_messages(self):
        messages = [
            {"role": "assistant", "content": "Earlier response"},
            {"role": "tool", "content": "internal tool output"},
            {"role": "assistant", "content": "Final response"},
        ]
        self.assertEqual(extract_assistant_text(messages), "Final response")

    def test_supports_langchain_ai_message_shape(self):
        class AIMessage:
            type = "ai"
            content = "Agent answer"

        self.assertEqual(extract_assistant_text([AIMessage()]), "Agent answer")

    def test_joins_text_blocks_without_stringifying_objects(self):
        messages = [{
            "role": "assistant",
            "content": [
                {"type": "text", "text": "First part"},
                {"type": "tool_call", "id": "ignored"},
                {"type": "text", "text": "Second part"},
            ],
        }]
        self.assertEqual(
            extract_assistant_text(messages),
            "First part\\nSecond part",
        )

    def test_rejects_missing_or_non_displayable_assistant_response(self):
        with self.assertRaises(ValueError):
            extract_assistant_text(None)
        with self.assertRaises(ValueError):
            extract_assistant_text([{"role": "tool", "content": "private output"}])
        with self.assertRaises(ValueError):
            extract_assistant_text([{"role": "assistant", "content": ""}])


if __name__ == "__main__":
    unittest.main()
