"""The real CrewAI crew runs end to end with a scripted LLM and a fake search."""
import json

import pytest
from crewai import BaseLLM

from src import crew, search, service
from src.db import get_history
from src.errors import GeminiBusyError

PAGE = {"title": "Real page", "href": "https://real.example", "body": "A fact."}


class ScriptedLLM(BaseLLM):
    """Searches once, then answers as each agent. Raises `error` for the Writer if set."""

    error: Exception | None = None
    model_config = {"arbitrary_types_allowed": True}

    def supports_function_calling(self):
        return False

    def call(self, messages, *args, **kwargs):
        text = messages if isinstance(messages, str) else json.dumps(messages, default=str)
        if "You are Researcher" in text:
            if "Observation: [1]" in text or "returned nothing" in text:
                return "Thought: done\nFinal Answer: - A fact [1]"
            return 'Thought: search\nAction: web_search\nAction Input: {"query": "fact"}'
        if "You are Analyst" in text:
            return "Thought: done\nFinal Answer: Theme: a fact [1]"
        if self.error:
            raise self.error
        return "Thought: done\nFinal Answer: # Title\n\n## Summary\nA fact [1]."


def use(monkeypatch, results, error=None):
    monkeypatch.setattr(crew, "build_llm", lambda: ScriptedLLM(model="scripted", error=error))
    monkeypatch.setattr(search, "search_web", lambda query: results)
    monkeypatch.setattr(search, "read_page", lambda url: "")


def test_three_agents_produce_a_logged_report(monkeypatch):
    use(monkeypatch, [PAGE])
    stages = []
    result = service.research_and_log("Topic with {braces}", "v", stages.append)
    assert result["error"] is None
    assert "[[1]](https://real.example)" in result["report"]
    assert stages == ["Researcher", "Analyst", "Writer"]
    row = get_history("v")[0]
    assert (row["status"], row["topic"]) == ("success", "Topic with {braces}")
    assert row["report"] == result["report"]


def test_failed_search_stops_before_the_writer(monkeypatch):
    use(monkeypatch, [])
    stages = []
    result = service.research_and_log("Topic", "v", stages.append)
    assert "web search returned no sources" in result["error"]
    assert stages == ["Researcher"]
    assert get_history("v")[0]["status"] == "failed"


def test_rate_limit_message_survives_crewai(monkeypatch):
    use(monkeypatch, [PAGE], error=GeminiBusyError())
    result = service.research_and_log("Topic", "v")
    assert "request limit was reached" in result["error"]


def test_missing_key_is_explained_and_logged():
    result = service.research_and_log("Topic", "v")
    assert "No Gemini API key" in result["error"]
    assert get_history("v")[0]["status"] == "failed"


def test_unexpected_error_hides_details_and_keys(monkeypatch):
    def broken(topic, on_stage):
        raise ValueError(f"boom AIza{'x' * 35}")

    monkeypatch.setattr(service, "run_crew", broken)
    result = service.research_and_log("Topic", "v")
    assert result["error"] == service.UNEXPECTED
    assert "AIza" not in get_history("v")[0]["error"]


def test_stopped_run_is_logged_as_interrupted(monkeypatch):
    def stopped(topic, on_stage):
        raise KeyboardInterrupt

    monkeypatch.setattr(service, "run_crew", stopped)
    with pytest.raises(KeyboardInterrupt):
        service.research_and_log("Topic", "v")
    assert get_history("v")[0]["status"] == "interrupted"
