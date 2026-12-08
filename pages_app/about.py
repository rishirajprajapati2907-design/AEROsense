import streamlit as st


def render_about_page(*args, **kwargs):
    st.title("About AEROsense")
    st.write("About page is active.")


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.info(f"About helper '{name}' placeholder active.")
        return None

    return _fallback
