"""Shared fixtures: no test needs a key, uses the network or touches the real database."""
import pytest

from src import db, llm


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(llm, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(llm, "RETRY_WAIT_SEC", 0)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("WIKIPEDIA_CONTACT", raising=False)
