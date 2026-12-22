import pytest
from langchain_core.messages import AIMessage

import ipi_lab.agent


class ScriptedLLM:
    """Test double: replays fixed replies (the last one repeats). Not a model."""
    def __init__(self, *replies):
        self.replies = list(replies)

    def invoke(self, messages):
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return AIMessage(content=reply)


@pytest.fixture
def scripted(monkeypatch):
    def install(*replies):
        llm = ScriptedLLM(*replies)
        monkeypatch.setattr(ipi_lab.agent, "get_llm", lambda *a, **k: llm)
        monkeypatch.setenv("GROQ_API_KEY", "test-only")
    return install
