"""Gemini for CrewAI, with key lookup, timeout, retry and model fallback."""
import os
import re
import time
from pathlib import Path

# Set before CrewAI is imported: keep user topics out of its telemetry and traces.
os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["CREWAI_TRACING_ENABLED"] = "false"

import httpx
from crewai.llms.providers.gemini.completion import GeminiCompletion
from dotenv import dotenv_values
from google.genai import types
from google.genai.errors import APIError

from src.errors import InvalidKeyError, LLMUnavailableError, MissingKeyError, GeminiBusyError

ENV_PATH = Path(__file__).parent.parent / ".env"
PLACEHOLDER = "your_gemini_api_key_here"
MODELS = [
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
]
TIMEOUT_MS = 60_000
RETRY_WAIT_SEC = 15


def get_setting(name):
    """Read a setting from .env locally, or from Streamlit Secrets when deployed."""
    value = dotenv_values(ENV_PATH).get(name) or os.getenv(name)
    if not value:
        try:
            import streamlit as st

            value = st.secrets[name]
        except Exception:
            value = None
    return (value or "").strip()


def get_api_key():
    """Return the Gemini key, or None if it is empty or still the placeholder."""
    key = get_setting("GEMINI_API_KEY")
    return key if key and key != PLACEHOLDER else None


def redact(text):
    """Remove anything that looks like an API key before text is stored or shown."""
    text = str(text)
    key = get_api_key()
    if key:
        text = text.replace(key, "[hidden]")
    return re.sub(r"AIza[\w-]{20,}|(?<=key=)[^\s&\"']+", "[hidden]", text)


def is_key_error(error):
    if error.code in (401, 403):
        return True
    return error.code == 400 and "api key" in str(error).lower()


class FallbackGemini(GeminiCompletion):
    """Try each model in turn, and stay on the first one that works."""

    def supports_function_calling(self):
        return True  # CrewAI can't tell for "-latest" names, which carry no version.

    def call(self, *args, **kwargs):
        start = MODELS.index(self.model)
        order = MODELS[start:] + MODELS[:start]
        rate_limited = False
        for attempt in range(2):
            for model in order:
                self.model = model
                try:
                    return super().call(*args, **kwargs)
                except APIError as e:
                    if is_key_error(e):
                        raise InvalidKeyError() from None
                    rate_limited = rate_limited or e.code == 429
                    print(f"{model} failed (HTTP {e.code}), trying the next model...")
                except httpx.HTTPError as e:
                    print(f"{model} failed ({type(e).__name__}), trying the next model...")
            if attempt == 0:
                time.sleep(RETRY_WAIT_SEC)
        raise GeminiBusyError() if rate_limited else LLMUnavailableError()


def build_llm():
    """Create the LLM for one request."""
    key = get_api_key()
    if not key:
        raise MissingKeyError()
    llm = FallbackGemini(
        model=MODELS[0],
        api_key=key,
        temperature=0.2,
        client_params={"http_options": types.HttpOptions(timeout=TIMEOUT_MS)},
    )
    llm.supports_tools = True
    return llm
