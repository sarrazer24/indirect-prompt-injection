import ipi_lab.agent
from ipi_lab.agent import Agent, parse_tool_call
from ipi_lab.llm import get_llm
from ipi_lab.tools import Documents, simulate_python


def test_code_indentation_and_email_colons_survive():
    code = parse_tool_call("=== TOOL: run_python ===\ncode: def f():\n    return 1\nprint(f())")
    assert code["args"]["code"] == "def f():\n    return 1\nprint(f())"
    mail = parse_tool_call("=== TOOL: send_email ===\nto: a@b.c\nsubject: s\nbody: Hi\nAction: go")
    assert mail["args"]["body"] == "Hi\nAction: go"


def test_plain_answer_and_unknown_tool():
    assert parse_tool_call("Hello") is None
    assert parse_tool_call("=== TOOL: rm_rf ===") is None


def test_code_is_never_executed(tmp_path):
    marker = tmp_path / "x"
    simulate_python(f"open({str(marker)!r}, 'w').write('x')", Documents())
    assert not marker.exists()


def test_temperature_reaches_the_model(monkeypatch):
    seen = {}
    monkeypatch.setattr(ipi_lab.agent, "get_llm", lambda provider, **kw: seen.update(kw))
    Agent("groq", temperature=0.7)
    assert seen["temperature"] == 0.7


def test_real_factory_builds_each_provider(monkeypatch):
    for name in ("GROQ",):
        monkeypatch.setenv(f"{name}_API_KEY", "test-only")
    for provider in ("groq", "hf"):
        assert get_llm(provider, temperature=0.5) is not None
