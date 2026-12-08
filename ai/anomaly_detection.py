import streamlit as st


class SensorAnomalyDetector:
    def __init__(self, threshold: float = 2.5, *args, **kwargs):
        self.threshold = threshold
        self.config = kwargs

    def detect(self, data=None, *args, **kwargs):
        if data is None:
            return []
        try:
            values = [float(x) for x in data if x is not None]
        except (TypeError, ValueError):
            return []
        if len(values) < 2:
            return [False for _ in values]
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        std = variance ** 0.5
        if std == 0:
            return [False for _ in values]
        return [abs(x - mean) / std > self.threshold for x in values]

    def score(self, data=None, *args, **kwargs):
        if data is None:
            return []
        try:
            values = [float(x) for x in data if x is not None]
        except (TypeError, ValueError):
            return []
        if not values:
            return []
        mean = sum(values) / len(values)
        return [round(abs(x - mean), 2) for x in values]


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.caption(f"Anomaly detection helper '{name}' placeholder active.")
        return None

    return _fallback
