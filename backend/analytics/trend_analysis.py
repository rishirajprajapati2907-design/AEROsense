"""
AEROsense Trend Analysis Module
Evaluates time-series trajectories (Increasing, Decreasing, Stable) via Ordinary Least Squares (OLS)
linear regression, calculates rates of change per hour, detects sudden step shifts,
and generates human-readable statistical explanations.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional, Tuple, Union
import numpy as np
import pandas as pd


@dataclass
class TrendResult:
    """Evaluation result for a single sensor's time-series trend."""
    sensor_name: str
    direction: str  # "INCREASING", "DECREASING", "STABLE", or "INSUFFICIENT_DATA"
    slope_per_hour: float
    slope_per_day: float
    r_squared: float
    start_value: float
    end_value: float
    percent_change: float
    total_samples: int
    duration_hours: float
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def evaluate_linear_trend(
    series: Union[pd.Series, List[float], np.ndarray],
    timestamps: Union[pd.Series, List[Any], np.ndarray],
    sensor_name: str = "sensor",
    stable_threshold_pct: float = 3.0,
    min_samples: int = 5,
) -> TrendResult:
    """
    Fit an Ordinary Least Squares (OLS) linear model to evaluate trend direction and rate.
    Uses time elapsed in seconds from the first observation as the independent variable.
    """
    s = pd.to_numeric(pd.Series(series), errors="coerce")
    ts = pd.to_datetime(pd.Series(timestamps), errors="coerce", utc=True)
    
    # Combine and drop missing
    valid_df = pd.DataFrame({"y": s, "ts": ts}).dropna().sort_values("ts")
    n_samples = len(valid_df)

    if n_samples < min_samples:
        return TrendResult(
            sensor_name=sensor_name,
            direction="INSUFFICIENT_DATA",
            slope_per_hour=0.0,
            slope_per_day=0.0,
            r_squared=0.0,
            start_value=0.0,
            end_value=0.0,
            percent_change=0.0,
            total_samples=n_samples,
            duration_hours=0.0,
            explanation=f"Insufficient observations ({n_samples} < {min_samples}) to fit a reliable trend trajectory.",
        )

    t_start = valid_df["ts"].iloc[0]
    t_end = valid_df["ts"].iloc[-1]
    duration_seconds = (t_end - t_start).total_seconds()
    duration_hours = round(duration_seconds / 3600.0, 2)

    # If duration is 0 or all values identical
    y_vals = valid_df["y"].values
    if duration_seconds < 1.0 or np.all(y_vals == y_vals[0]):
        return TrendResult(
            sensor_name=sensor_name,
            direction="STABLE",
            slope_per_hour=0.0,
            slope_per_day=0.0,
            r_squared=0.0,
            start_value=round(float(y_vals[0]), 2),
            end_value=round(float(y_vals[-1]), 2),
            percent_change=0.0,
            total_samples=n_samples,
            duration_hours=duration_hours,
            explanation=f"Sensor values remained completely uniform across {duration_hours} hours.",
        )

    # Independent variable: hours elapsed
    x_hours = (valid_df["ts"] - t_start).dt.total_seconds().values / 3600.0
    
    # Linear fit: y = slope * x + intercept
    slope, intercept = np.polyfit(x_hours, y_vals, 1)
    slope_per_hour = round(float(slope), 4)
    slope_per_day = round(float(slope * 24.0), 3)

    # Coefficient of determination R^2
    y_pred = slope * x_hours + intercept
    ss_tot = np.sum((y_vals - np.mean(y_vals)) ** 2)
    ss_res = np.sum((y_vals - y_pred) ** 2)
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-9 else 0.0
    r_squared = round(float(max(0.0, min(1.0, r2))), 3)

    # Percentage change between start and end rolling windows (5% heads/tails)
    k_win = max(1, int(n_samples * 0.05))
    start_val = float(np.median(y_vals[:k_win]))
    end_val = float(np.median(y_vals[-k_win:]))
    
    if abs(start_val) > 1e-4:
        pct_change = round(((end_val - start_val) / abs(start_val)) * 100.0, 2)
    else:
        pct_change = round((end_val - start_val) * 100.0, 2)

    # Classification
    if abs(pct_change) < stable_threshold_pct or abs(slope_per_hour) < 1e-4:
        direction = "STABLE"
        direction_text = "remained relatively stable"
    elif pct_change > 0:
        direction = "INCREASING"
        direction_text = "exhibited an upward trajectory"
    else:
        direction = "DECREASING"
        direction_text = "exhibited a downward trajectory"

    explanation = (
        f"{sensor_name.capitalize()} {direction_text} ({pct_change:+.1f}% shift, "
        f"slope: {slope_per_hour:+.3f} units/hr, R² = {r_squared:.2f}) over {duration_hours} monitored hours."
    )

    return TrendResult(
        sensor_name=sensor_name,
        direction=direction,
        slope_per_hour=slope_per_hour,
        slope_per_day=slope_per_day,
        r_squared=r_squared,
        start_value=round(start_val, 2),
        end_value=round(end_val, 2),
        percent_change=pct_change,
        total_samples=n_samples,
        duration_hours=duration_hours,
        explanation=explanation,
    )


def detect_sudden_shifts(
    series: Union[pd.Series, List[float], np.ndarray],
    timestamps: Union[pd.Series, List[Any], np.ndarray],
    sensor_name: str = "sensor",
    sigma_multiplier: float = 3.0,
) -> List[Dict[str, Any]]:
    """
    Detect sudden step shifts or transient jump discontinuities in telemetry series.
    Calculates consecutive first differences and flags instances exceeding sigma_multiplier * std.
    """
    s = pd.to_numeric(pd.Series(series), errors="coerce")
    ts = pd.to_datetime(pd.Series(timestamps), errors="coerce", utc=True)
    df = pd.DataFrame({"y": s, "ts": ts}).dropna().sort_values("ts").reset_index(drop=True)

    if len(df) < 5:
        return []

    diffs = df["y"].diff()
    std_diff = diffs.std()

    if std_diff < 1e-6 or np.isnan(std_diff):
        return []

    threshold = sigma_multiplier * std_diff
    shift_indices = np.where(diffs.abs() > threshold)[0]

    shifts = []
    for idx in shift_indices:
        t_current = df["ts"].iloc[idx]
        val_prev = df["y"].iloc[idx - 1]
        val_curr = df["y"].iloc[idx]
        delta = val_curr - val_prev
        shifts.append({
            "sensor": sensor_name,
            "timestamp": t_current,
            "previous_value": round(float(val_prev), 2),
            "new_value": round(float(val_curr), 2),
            "absolute_delta": round(float(abs(delta)), 2),
            "direction": "SURGE" if delta > 0 else "DROP",
            "sigma_magnitude": round(float(abs(delta) / std_diff), 2),
        })

    return shifts
