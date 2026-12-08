import streamlit as st


class PredictionService:
    def __init__(self, *args, **kwargs):
        self.config = kwargs

    def get_predictions(self, data=None, horizon: int = 24, *args, **kwargs):
        base = 50.0
        if isinstance(data, (int, float)):
            base = float(data)
        elif isinstance(data, (list, tuple)) and len(data) > 0:
            try:
                base = float(data[-1])
            except (TypeError, ValueError):
                base = 50.0
        return [round(base, 2) for _ in range(max(1, int(horizon)))]

    def predict_aqi(self, *args, **kwargs):
        return self.get_predictions(*args, **kwargs)


def __getattr__(name: str):
    def _fallback(*args, **kwargs):
        st.caption(f"Prediction service '{name}' placeholder active.")
        return None

    return _fallback
  
