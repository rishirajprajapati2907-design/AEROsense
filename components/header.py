import streamlit as st


def render_header(title: str = "AEROsense", subtitle: str = "", *args, **kwargs):
    st.markdown(f"## {title}")
    if subtitle:
        st.caption(subtitle)
