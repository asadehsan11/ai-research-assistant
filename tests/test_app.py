"""The Streamlit pages load and show the right message."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")


def test_missing_key_is_shown_and_a_request_explains_it():
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    assert "No Gemini API key" in app.warning[0].value
    app.text_input[0].input("Heat pumps")
    next(b for b in app.button if b.label == "Write report").click().run()
    assert not app.exception
    assert "No Gemini API key" in app.error[0].value
