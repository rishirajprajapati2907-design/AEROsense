import streamlit as st


def init_navigation(default_page: str = "dashboard", *args, **kwargs):
    if "page" not in st.session_state:
        st.session_state["page"] = default_page
    if "nav_history" not in st.session_state:
        st.session_state["nav_history"] = [default_page]


def navigate_to(page: str, *args, **kwargs):
    init_navigation()
    st.session_state["page"] = page
    st.session_state["nav_history"].append(page)


def get_current_page(default_page: str = "dashboard") -> str:
    init_navigation(default_page)
    return st.session_state.get("page", default_page)


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        init_navigation()
        if args and isinstance(args[0], str):
            st.session_state["page"] = args[0]
        return st.session_state.get("page", "dashboard")

    return _fallback
