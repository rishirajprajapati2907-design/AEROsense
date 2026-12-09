"""
AEROsense Period Comparison Module
Performs comparative time-window analysis (e.g. Current Window vs Prior Equivalent Period,
Today vs Yesterday, This Week vs Last Week) with delta metrics, percentage change,
variance ratio shifts, and sample-size sufficiency gating.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional, Tuple, Union
import numpy as np
import pandas as pd


@dataclass
class PeriodComparisonResult:
    """Detailed comparative evaluation across two time-bounded periods."""
    status: str  # "SUCCESS" or "INSUFFICIENT_DATA"
    current_records: int
    previous_records: int
    current_start: Optional[str]
    current_end: Optional[str]
    previous_start: Optional[str]
    previous_end: Optional[str]
    sensor_comparisons: Dict[str, Dict[str, Any]]
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def compare_periods(
    df_current: pd.DataFrame,
    df_previous: pd.DataFrame,
    sensor_columns: Optional[List[str]] = None,
    min_samples_per_period: int = 10,
    time_column: str = "timestamp",
) -> PeriodComparisonResult:
    """
    Compare environmental telemetry between two periods.
    Computes mean delta, % change, standard deviation shift, variance ratio, and min/max movement.
    Gated by sample-size sufficiency to prevent misleading conclusions.
    """
    n_curr = len(df_current)
    n_prev = len(df_previous)

    if n_curr < min_samples_per_period or n_prev < min_samples_per_period:
        return PeriodComparisonResult(
            status="INSUFFICIENT_DATA",
            current_records=n_curr,
            previous_records=n_prev,
            current_start=str(df_current[time_column].min()) if not df_current.empty and time_column in df_current else None,
            current_end=str(df_current[time_column].max()) if not df_current.empty and time_column in df_current else None,
            previous_start=str(df_previous[time_column].min()) if not df_previous.empty and time_column in df_previous else None,
            previous_end=str(df_previous[time_column].max()) if not df_previous.empty and time_column in df_previous else None,
            sensor_comparisons={},
            explanation=(
                f"Insufficient observation count for statistical period comparison. "
                f"Current period has {n_curr} samples, previous period has {n_prev} samples "
                f"(minimum requirement: {min_samples_per_period} per period)."
            ),
        )

    cols = sensor_columns or [c for c in df_current.columns if c in df_previous.columns and c not in ("id", time_column, "source", "entry_id", "date", "hour", "day_name", "week")]

    comparisons: Dict[str, Dict[str, Any]] = {}
    significant_shifts: List[str] = []

    for col in cols:
        s_curr = pd.to_numeric(df_current[col], errors="coerce").dropna()
        s_prev = pd.to_numeric(df_previous[col], errors="coerce").dropna()

        if len(s_curr) < min_samples_per_period or len(s_prev) < min_samples_per_period:
            continue

        c_mean = float(s_curr.mean())
        p_mean = float(s_prev.mean())
        delta = c_mean - p_mean
        
        if abs(p_mean) > 1e-4:
            pct_change = round((delta / abs(p_mean)) * 100.0, 2)
        else:
            pct_change = round(delta * 100.0, 2)

        c_std = float(s_curr.std(ddof=1)) if len(s_curr) > 1 else 0.0
        p_std = float(s_prev.std(ddof=1)) if len(s_prev) > 1 else 0.0

        c_var = float(s_curr.var(ddof=1)) if len(s_curr) > 1 else 0.0
        p_var = float(s_prev.var(ddof=1)) if len(s_prev) > 1 else 0.0
        variance_ratio = round(c_var / p_var, 3) if p_var > 1e-6 else 1.0

        c_min = float(s_curr.min())
        p_min = float(s_prev.min())
        c_max = float(s_curr.max())
        p_max = float(s_prev.max())

        comparisons[col] = {
            "current_mean": round(c_mean, 2),
            "previous_mean": round(p_mean, 2),
            "absolute_delta": round(delta, 2),
            "percent_change": pct_change,
            "current_std": round(c_std, 2),
            "previous_std": round(p_std, 2),
            "variance_ratio": variance_ratio,
            "current_min": round(c_min, 2),
            "previous_min": round(p_min, 2),
            "current_max": round(c_max, 2),
            "previous_max": round(p_max, 2),
            "direction": "INCREASED" if pct_change > 3.0 else ("DECREASED" if pct_change < -3.0 else "STABLE"),
        }

        if abs(pct_change) >= 10.0:
            significant_shifts.append(f"{col} ({pct_change:+.1f}%)")

    explanation = (
        f"Period comparison verified over {n_curr} current vs {n_prev} prior records. "
        + (f"Notable shifts detected in: {', '.join(significant_shifts)}." if significant_shifts else "All channels maintained consistent period averages within ±10%.")
    )

    return PeriodComparisonResult(
        status="SUCCESS",
        current_records=n_curr,
        previous_records=n_prev,
        current_start=str(df_current[time_column].min()) if time_column in df_current else None,
        current_end=str(df_current[time_column].max()) if time_column in df_current else None,
        previous_start=str(df_previous[time_column].min()) if time_column in df_previous else None,
        previous_end=str(df_previous[time_column].max()) if time_column in df_previous else None,
        sensor_comparisons=comparisons,
        explanation=explanation,
    )
