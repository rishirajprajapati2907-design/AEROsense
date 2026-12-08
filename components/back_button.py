import streamlit as st


def render_back_button(label: str = "← Back", target_page: str | None = None, *args, **kwargs):
    if st.button(label):
        if target_page and "page" in st.session_state:
            st.session_state["page"] = target_page
        st.rerun()
