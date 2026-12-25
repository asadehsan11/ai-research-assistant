"""Streamlit UI for the AI Research Assistant."""
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

from src.db import get_history
from src.errors import MissingKeyError
from src.llm import get_api_key
from src.service import research_and_log
from src.visitor import get_visitor_id, save_visitor_cookie

PROFILE_URL = "https://github.com/asadehsan11"
REPO_URL = f"{PROFILE_URL}/ai-research-assistant"
MAX_TOPIC_CHARS = 300
EXAMPLES = [
    "How are small retailers using AI for stock forecasting?",
    "What are the benefits and costs of urban green roofs?",
    "How do four-day work weeks affect productivity?",
]
STAGES = {
    "Researcher": "Researcher is searching the web...",
    "Analyst": "Analyst is checking and organising the findings...",
    "Writer": "Writer is writing the report...",
}

st.set_page_config(page_title="AI Research Assistant", page_icon=":material/ink_highlighter:")
CSS = (Path(__file__).parent / "assets" / "style.css").read_text(encoding="utf-8")
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def show_report(report, topic, key):
    """Show a report with its download button. Raw HTML in a report is never rendered."""
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:50] or "report"
    with st.container(key=f"report_{key}"):
        st.download_button(
            "Download as Markdown",
            data=report,
            file_name=f"{slug}.md",
            mime="text/markdown",
            key=f"download_{key}",
            on_click="ignore",
        )
        st.markdown(report.replace("$", "\\$"))


def local_time(created_at):
    """Show the time in the visitor's own time zone when the browser reports it."""
    try:
        zone = ZoneInfo(st.context.timezone)
    except Exception:
        zone = ZoneInfo("UTC")
    return datetime.fromisoformat(created_at).astimezone(zone).strftime("%d %b %Y, %H:%M %Z")


def research_page():
    st.markdown(
        """
        <div class="intro">
            <h1>Research a topic</h1>
            <p>Three agents search the web, check what they find and write it up.
            Every link in the report comes from a real search result.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if not get_api_key():
        st.warning(str(MissingKeyError()))

    with st.form("topic_form"):
        typed = st.text_input(
            "Topic",
            placeholder="How do heat pumps perform in cold climates?",
            max_chars=MAX_TOPIC_CHARS,
            label_visibility="collapsed",
        )
        asked = st.form_submit_button("Write report")
    st.caption(
        "Your topic is sent to Google Gemini and web search engines, so leave out private "
        "information. Keep this page open while the report is being written."
    )

    example = None
    with st.container(key="examples"):
        st.markdown('<div class="label">Or start with one of these</div>', unsafe_allow_html=True)
        for i, text in enumerate(EXAMPLES):
            if st.button(text, key=f"ex{i}", type="tertiary"):
                example = text

    topic = example or (typed.strip() if asked else None)
    if asked and not topic:
        st.info("Enter a topic first.")
    if topic:
        st.session_state.result = None
        with st.status("Starting...", expanded=False) as progress:
            result = research_and_log(
                topic, get_visitor_id(), lambda name: progress.update(label=STAGES[name])
            )
            if result["error"]:
                progress.update(label="Stopped", state="error")
            else:
                progress.update(label=f"Done in {result['duration_sec']:.0f} s", state="complete")
        st.session_state.result = result

    result = st.session_state.get("result")
    if result and result["error"]:
        st.error(result["error"])
    elif result:
        show_report(result["report"], result["topic"], key="latest")


def history_page():
    st.markdown('<div class="intro"><h1>Your past requests</h1></div>', unsafe_allow_html=True)
    st.caption(
        "Only requests made from this browser are shown. They are kept on the app's server "
        "and may be cleared when the app restarts."
    )
    rows = get_history(get_visitor_id())
    if not rows:
        st.info("No requests yet. Your reports will be listed here.")
    for row in rows:
        note = "" if row["status"] == "success" else f" ({row['status']})"
        topic = re.sub(r"([\[\]*_`$:\\<>])", r"\\\1", row["topic"])
        with st.expander(f"{topic}{note}"):
            took = f"{row['duration_sec']:.1f} s" if row["duration_sec"] is not None else "not finished"
            st.caption(f"{local_time(row['created_at'])} · {took} · {row['status']}")
            if row["report"]:
                show_report(row["report"], row["topic"], key=str(row["id"]))
            elif row["error"]:
                st.error(row["error"])


save_visitor_cookie()
research = st.Page(research_page, title="Research", default=True)
history = st.Page(history_page, title="History", url_path="history")
page = st.navigation([research, history], position="hidden")

with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
    st.markdown('<div class="brand">AI Research Assistant</div>', unsafe_allow_html=True)
    for link in (research, history):
        with st.container(key="nav_current" if link == page else "nav_other", width="content"):
            st.page_link(link)

page.run()

st.markdown(
    f'<div class="footer">Built by <a href="{PROFILE_URL}" target="_blank">Asad Ehsan</a>. '
    f'<a href="{REPO_URL}" target="_blank">Source code</a>. '
    "Reports are written by AI and can be wrong, so check the sources.</div>",
    unsafe_allow_html=True,
)
