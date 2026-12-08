import plotly.graph_objects as go
import streamlit as st


def create_circular_aqi_gauge(aqi_value=50, title: str = "AQI", *args, **kwargs):
    try:
        val = float(aqi_value)
    except (TypeError, ValueError):
        val = 50.0

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=val,
            title={"text": title},
            gauge={
                "axis": {"range": [0, 500]},
                "bar": {"color": "#B7F34A"},
                "bgcolor": "#17232D",
            },
        )
    )
    fig.update_layout(
        height=240,
        margin=dict(l=20, r=20, t=40, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#E8EDEB",
    )
    return fig


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.caption(f"Gauge helper '{name}' placeholder active.")
        return None

    return _fallback
