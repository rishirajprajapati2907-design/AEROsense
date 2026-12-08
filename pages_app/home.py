import streamlit as st


def render_home_page(*args, **kwargs):
    st.title("AEROsense Dashboard")
    st.write("Home page is active.")


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.info(f"Page helper '{name}' placeholder active.")
        return None

    return _fallback
