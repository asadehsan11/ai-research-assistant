"""Anonymous visitor ID, so people only see their own history."""
import re
import secrets

import streamlit as st

# The browser keeps the ID in local storage and hands it to the app. Cookies would be
# simpler, but Streamlit Community Cloud does not pass them on to the app.
SYNC_JS = """
export default function ({ data, setStateValue }) {
    const KEY = "research_visitor";
    try {
        const saved = localStorage.getItem(KEY) || "";
        if (!/^[0-9a-f]{32}$/.test(saved)) {
            localStorage.setItem(KEY, data.id);
        } else if (saved !== data.id) {
            setStateValue("id", saved);
        }
    } catch (error) {
        // Storage is blocked: history then lasts until the page is reloaded.
    }
}
"""
_sync = st.components.v2.component("visitor_id", js=SYNC_JS)


def is_valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value) is not None


def get_visitor_id():
    """Return this session's visitor ID, creating a random one if needed."""
    if "visitor_id" not in st.session_state:
        st.session_state.visitor_id = secrets.token_hex(16)
    return st.session_state.visitor_id


def sync_visitor_id():
    """Adopt the ID saved in this browser, or save the new one there. Call once per run."""
    with st.container(key="visitor_sync"):
        result = _sync(data={"id": get_visitor_id()}, key="visitor", on_id_change=lambda: None)
    if is_valid_id(result.id):
        st.session_state.visitor_id = result.id
