"""Errors the app knows how to explain to the user."""


class AppError(Exception):
    """Base class. The message is written for the user and is safe to show."""


class MissingKeyError(AppError):
    def __init__(self):
        super().__init__(
            "No Gemini API key found. Locally, add GEMINI_API_KEY to the .env file. "
            "On Streamlit Cloud, add it under Settings > Secrets."
        )


class InvalidKeyError(AppError):
    def __init__(self):
        super().__init__(
            "Gemini rejected the API key. Check that GEMINI_API_KEY is copied in full, "
            "is still active and has access to the Gemini API."
        )


class GeminiBusyError(AppError):
    """Rate limited on every model.

    CrewAI repeats a call when the error's name or text says "rate limit". src/llm.py has
    already retried by then, so both avoid that phrase.
    """

    def __init__(self):
        super().__init__(
            "Gemini's request limit was reached (HTTP 429). Wait a minute and try again. If it "
            "keeps happening, the daily free quota may be used up."
        )


class LLMUnavailableError(AppError):
    def __init__(self):
        super().__init__("Gemini is overloaded or unreachable right now. Please try again shortly.")


class SearchError(AppError):
    def __init__(self):
        super().__init__(
            "The web search returned no sources, so no report was written. The free search "
            "engines may be limiting requests. Try again in a few minutes or reword the topic."
        )
