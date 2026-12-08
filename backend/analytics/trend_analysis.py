import streamlit as st


def evaluate_linear_trend(series=None, *args, **kwargs):
    if series is None:
        return {"slope": 0.0, "direction": "stable", "summary": "No trend data"}
    values = [float(x) for x in series if x is not None]
    if len(values) < 2:
        return {"slope": 0.0, "direction": "stable", "summary": "Insufficient points"}
    slope = values[-1] - values[0]
    direction = "rising" if slope > 0 else ("falling" if slope < 0 else "stable")
    return {"slope": slope, "direction": direction, "summary": f"Trend is {direction}"}


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.caption(f"Analytics helper '{name}' placeholder active.")
        return None

    return _fallback
