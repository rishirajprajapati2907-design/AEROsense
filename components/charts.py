import plotly.graph_objects as go
import streamlit as st


def apply_aerosense_chart_theme(fig, *args, **kwargs):
    if fig is not None and hasattr(fig, "update_layout"):
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#E8EDEB",
        )
    return fig


def build_sparkline(data=None, title: str = "", *args, **kwargs):
    values = list(data) if data is not None else [0, 1, 0, 1]
    fig = go.Figure(
        data=[
            go.Scatter(
                y=values,
                mode="lines",
                line=dict(color="#B7F34A", width=2),
            )
        ]
    )
    fig.update_layout(
        title=title,
        height=90,
        margin=dict(l=8, r=8, t=24 if title else 8, b=8),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
    )
    return apply_aerosense_chart_theme(fig)


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.caption(f"Chart helper '{name}' placeholder active.")
        return None

    return _fallback
