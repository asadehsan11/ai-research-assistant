"""Anonymous visitor ID, so people only see their own history."""
import re
import secrets

import streamlit as st

COOKIE = "research_visitor"
MAX_AGE = 60 * 60 * 24 * 90  # 90 days


def get_visitor_id():
    """Reuse the ID in this browser's cookie, or create a random one."""
    if "visitor_id" not in st.session_state:
        saved = str(st.context.cookies.get(COOKIE, ""))
        valid = re.fullmatch(r"[0-9a-f]{32}", saved)
        st.session_state.visitor_id = saved if valid else secrets.token_hex(16)
    return st.session_state.visitor_id


def save_visitor_cookie():
    """Remember the ID in the browser. Without cookies, history lasts for the session."""
    st.html(
        "<script>document.cookie = "
        f"'{COOKIE}={get_visitor_id()}; max-age={MAX_AGE}; path=/; SameSite=Lax'"
        " + (location.protocol === 'https:' ? '; Secure' : '');</script>",
        unsafe_allow_javascript=True,
    )
