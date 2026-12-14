"""Safe extraction of displayable assistant text from agent results."""
from __future__ import annotations


def _message_role(message):
    if isinstance(message, dict):
        return message.get("role") or message.get("type")
    return getattr(message, "role", None) or getattr(message, "type", None)


def _message_content(message):
    if isinstance(message, dict):
        return message.get("content")
    return getattr(message, "content", None)


def _text_from_content(content):
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, (list, tuple)):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                value = block.get("text")
                if isinstance(value, str):
                    parts.append(value)
            else:
                value = getattr(block, "text", None)
                if isinstance(value, str):
                    parts.append(value)
        return "\\n".join(part.strip() for part in parts if part.strip())
    return ""


def extract_assistant_text(messages) -> str:
    """Return the latest non-empty assistant/AI text, never stringify tool objects."""
    if not isinstance(messages, (list, tuple)):
        raise ValueError("Agent result must contain a message sequence.")
    for message in reversed(messages):
        if _message_role(message) not in ("assistant", "ai"):
            continue
        text = _text_from_content(_message_content(message))
        if text:
            return text
    raise ValueError("Agent result contains no displayable assistant response.")
