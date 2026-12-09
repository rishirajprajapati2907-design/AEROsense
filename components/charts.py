import plotly.graph_objects as go
import streamlit as st


def apply_aerosense_chart_theme(fig, *args, **kwargs):
    if fig is not None and hasattr(fig, "update_layout"):
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)"f,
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

def build_multi_sensor_trend_chart(df=None, cols=None, sensors=None, title: str = "", height: int = 300, *args, **kwargs):
    fig = go.Figure()
    if df is not None and not getattr(df, "empty", True) and cols:
        plot_df = df.tail(5000)
        x_vals = plot_df["created_at"] if "created_at" in plot_df.columns else plot_df.index
        for col in cols:
            if col in plot_df.columns:
                meta = sensors.get(col, {}) if isinstance(sensors, dict) else {}
                label = meta.get("name") or meta.get("short") or col
                color = meta.get("color")
                line_cfg = dict(width=2, color=color) if color else dict(width=2)
                fig.add_trace(
                    go.Scatter(
                        x=x_vals,
                        y=plot_df[col],
                        mode="lines",
                        name=label,
                        line=line_cfg,
                    )
                )

    fig.update_layout(
        title=title,
        height=height,
        margin=dict(l=24, r=24, t=40, b=24),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    return apply_aerosense_chart_theme(fig)
def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.caption(f"Chart helper '{name}' placeholder active.")
        return None

    return _fallback
