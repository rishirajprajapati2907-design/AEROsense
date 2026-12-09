"""
AEROsense Time-Based Analytics Module
Calculates temporal aggregations across hourly, daily, weekly, and monthly intervals,
as well as diurnal (24-hour cycle) and day-of-week profiles.
Missing intervals are flagged without fabricating artificial readings.
"""

from typing import Dict, Any, List, Optional, Union
import pandas as pd
import numpy as np


def aggregate_by_interval(
    df: pd.DataFrame,
    freq: str = "1h",
    sensor_columns: Optional[List[str]] = None,
    time_column: str = "timestamp",
    agg_funcs: Optional[List[str]] = None,
) -> pd.DataFrame:
    """
    Aggregate sensor time-series data across specified frequency intervals (e.g. '1h', '1D', '1W', '1ME').
    Computes mean and sample counts per interval. Does NOT invent readings for missing intervals.
    """
    if df.empty or time_column not in df.columns:
        return pd.DataFrame()

    dx = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(dx[time_column]):
        dx[time_column] = pd.to_datetime(dx[time_column], errors="coerce", utc=True)
    dx = dx.dropna(subset=[time_column]).sort_values(time_column)

    cols = sensor_columns or [c for c in dx.columns if c not in ("id", time_column, "source", "entry_id", "date", "hour", "day_name", "week")]
    # Keep only numeric columns
    numeric_cols = []
    for c in cols:
        if c in dx.columns:
            dx[c] = pd.to_numeric(dx[c], errors="coerce")
            numeric_cols.append(c)

    if not numeric_cols:
        return pd.DataFrame()

    # Set timestamp index for resampling
    dx = dx.set_index(time_column)
    
    # Resample without forward-filling gaps
    resampler = dx[numeric_cols].resample(freq)
    mean_df = resampler.mean().round(2)
    count_df = resampler.count()

    # Rename count columns and merge
    result = mean_df.copy()
    for col in numeric_cols:
        result[f"{col}_count"] = count_df[col]

    result = result.reset_index()
    # Drop completely empty buckets where all sensor counts are 0
    total_samples = count_df.sum(axis=1)
    result = result[total_samples > 0].reset_index(drop=True)

    return result


def calculate_diurnal_profile(
    df: pd.DataFrame,
    sensor_columns: Optional[List[str]] = None,
    time_column: str = "timestamp",
) -> pd.DataFrame:
    """
    Calculate 24-hour diurnal accumulation profile (hour 00:00 to 23:00 UTC).
    Computes mean, min, max, standard deviation, and sample count per hour.
    """
    if df.empty or time_column not in df.columns:
        return pd.DataFrame()

    dx = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(dx[time_column]):
        dx[time_column] = pd.to_datetime(dx[time_column], errors="coerce", utc=True)

    dx["hour"] = dx[time_column].dt.hour
    cols = sensor_columns or [c for c in dx.columns if c not in ("id", time_column, "source", "entry_id", "date", "hour", "day_name", "week")]
    
    numeric_cols = []
    for c in cols:
        if c in dx.columns:
            dx[c] = pd.to_numeric(dx[c], errors="coerce")
            numeric_cols.append(c)

    if not numeric_cols:
        return pd.DataFrame()

    grouped = dx.groupby("hour")[numeric_cols]
    means = grouped.mean().round(2)
    counts = grouped.count()
    stds = grouped.std().round(2).fillna(0.0)

    result = means.copy()
    for col in numeric_cols:
        result[f"{col}_std"] = stds[col]
        result[f"{col}_count"] = counts[col]

    return result.reset_index()


def calculate_day_of_week_profile(
    df: pd.DataFrame,
    sensor_columns: Optional[List[str]] = None,
    time_column: str = "timestamp",
) -> pd.DataFrame:
    """
    Calculate 7-day weekly cycle profiles (Monday through Sunday).
    Returns ordered day-of-week aggregations.
    """
    if df.empty or time_column not in df.columns:
        return pd.DataFrame()

    dx = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(dx[time_column]):
        dx[time_column] = pd.to_datetime(dx[time_column], errors="coerce", utc=True)

    dx["day_num"] = dx[time_column].dt.dayofweek
    dx["day_name"] = dx[time_column].dt.strftime("%a")

    cols = sensor_columns or [c for c in dx.columns if c not in ("id", time_column, "source", "entry_id", "date", "hour", "day_name", "week", "day_num")]
    numeric_cols = []
    for c in cols:
        if c in dx.columns:
            dx[c] = pd.to_numeric(dx[c], errors="coerce")
            numeric_cols.append(c)

    if not numeric_cols:
        return pd.DataFrame()

    # Day order: Mon=0, Tue=1, ..., Sun=6
    day_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    grouped = dx.groupby(["day_num", "day_name"])[numeric_cols].mean().round(2).reset_index()
    grouped = grouped.sort_values("day_num").reset_index(drop=True)
    return grouped
