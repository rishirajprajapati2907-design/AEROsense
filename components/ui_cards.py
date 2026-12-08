import streamlit as st


def render_card(title: str = "", content: str = "", *args, **kwargs):
    with st.container(border=True):
        if title:
            st.markdown(f"**{title}**")
        if content:
            st.write(content)


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        label = args[0] if args and isinstance(args[0], str) else name
        with st.container(border=True):
            st.caption(f"{name}: {label}")
        return None

    return _fallback
