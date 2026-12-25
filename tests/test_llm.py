"""Key handling, model fallback and Gemini error mapping."""
import httpx
import pytest
from crewai.llms.providers.gemini.completion import GeminiCompletion
from google.genai.errors import APIError

from src import llm
from src.errors import InvalidKeyError, LLMUnavailableError, MissingKeyError, GeminiBusyError

FAKE_KEY = "test-key-not-real"


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)


def fail_with(monkeypatch, *errors, answer="ok"):
    """Make Gemini raise each error in turn, then answer. Returns the models tried."""
    queue, tried = list(errors), []

    def call(self, *args, **kwargs):
        tried.append(self.model)
        if queue:
            raise queue.pop(0)
        return answer

    monkeypatch.setattr(GeminiCompletion, "call", call)
    return tried


def api_error(code, message="problem"):
    return APIError(code, {"error": {"code": code, "message": message}})


@pytest.mark.parametrize("value", ["", "  ", llm.PLACEHOLDER])
def test_empty_or_placeholder_key_counts_as_missing(monkeypatch, value):
    monkeypatch.setenv("GEMINI_API_KEY", value)
    with pytest.raises(MissingKeyError):
        llm.build_llm()


def test_key_is_read_from_env_file_without_a_restart():
    assert llm.get_api_key() is None
    llm.ENV_PATH.write_text(f"GEMINI_API_KEY={FAKE_KEY}\n")
    assert llm.get_api_key() == FAKE_KEY


def test_falls_back_and_stays_on_the_working_model(monkeypatch, key):
    tried = fail_with(monkeypatch, api_error(503), httpx.ReadTimeout("slow"))
    model = llm.build_llm()
    assert model.call("hi") == "ok"
    model.call("again")
    assert tried == [*llm.MODELS[:3], llm.MODELS[2]]


def test_rate_limit_on_every_model(monkeypatch, key):
    tried = fail_with(monkeypatch, *[api_error(429)] * 20)
    with pytest.raises(GeminiBusyError):
        llm.build_llm().call("hi")
    assert len(tried) == 2 * len(llm.MODELS)


def test_overload_on_every_model(monkeypatch, key):
    fail_with(monkeypatch, *[api_error(503)] * 20)
    with pytest.raises(LLMUnavailableError):
        llm.build_llm().call("hi")


@pytest.mark.parametrize("error", [api_error(400, "API key not valid."), api_error(403)])
def test_bad_key_stops_at_once(monkeypatch, key, error):
    tried = fail_with(monkeypatch, error)
    with pytest.raises(InvalidKeyError):
        llm.build_llm().call("hi")
    assert len(tried) == 1


def test_keys_are_redacted(key):
    text = llm.redact(f"bad {FAKE_KEY} and AIza{'x' * 35} url?key=abc123&b=1")
    assert FAKE_KEY not in text
    assert "AIza" not in text
    assert "abc123" not in text
