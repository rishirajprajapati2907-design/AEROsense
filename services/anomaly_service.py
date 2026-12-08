import streamlit as st


class AnomalyService:
    def __init__(self, *args, **kwargs):
        self.config = kwargs

    def get_anomalies(self, data=None, *args, **kwargs):
        return []

    def detect_anomalies(self, data=None, *args, **kwargs):
        return []

    def summarize(self, *args, **kwargs):
        return {"count": 0, "status": "normal"}


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.caption(f"Anomaly service '{name}' placeholder active.")
        return None

    return _fallback
