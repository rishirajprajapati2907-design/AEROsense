"""
AEROsense Data Quality Analytics Module
Evaluates dataset completeness, sensor-wise availability, missingness percentages,
duplicate record counts, sampling interval regularity, and timestamp gaps.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np


@dataclass
class DataQualityAnalyticsResult:
    """Comprehensive diagnostic payload of data completeness and temporal continuity."""
    total_records: int
    overall_completeness_pct: float
    duplicate_records: int
    start_time: Optional[str]
    end_time: Optional[str]
    duration_days: float
    duration_hours: float
    active_calendar_days: int
    sensor_availability: Dict[str, Dict[str, Any]]
    timestamp_gaps_count: int
    longest_gap_minutes: float
    largest_gap_details: Optional[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def analyze_data_quality(
    df: pd.DataFrame,
    expected_interval_seconds: float = 15.0,
    time_column: str = "timestamp",
    sensor_columns: Optional[List[str]] = None,
) -> DataQualityAnalyticsResult:
    """
    Perform audit of time-series data completeness, missingness, and sampling gaps.
    """
    if df.empty:
        return DataQualityAnalyticsResult(
            total_records=0,
            overall_completeness_pct=0.0,
            duplicate_records=0,
            start_time=None,
            end_time=None,
            duration_days=0.0,
            duration_hours=0.0,
            active_calendar_days=0,
            sensor_availability={},
            timestamp_gaps_count=0,
            longest_gap_minutes=0.0,
            largest_gap_details=None,
        )

    dx = df.copy()
    if time_column in dx.columns and not pd.api.types.is_datetime64_any_dtype(dx[time_column]):
        dx[time_column] = pd.to_datetime(dx[time_column], errors="coerce", utc=True)
        dx = dx.dropna(subset=[time_column]).sort_values(time_column).reset_index(drop=True)

    total_records = len(dx)
    cols = sensor_columns or [c for c in dx.columns if c not in ("id", time_column, "source", "entry_id", "date", "hour", "day_name", "week")]

    # Duplicates check (same timestamp or all-field duplicate)
    duplicate_count = 0
    if time_column in dx.columns:
        duplicate_count = int(dx.duplicated(subset=[time_column]).sum())

    # Sensor availability
    sensor_avail = {}
    total_cells = total_records * len(cols) if cols else 1
    total_valid_cells = 0

    for col in cols:
        valid_cnt = int(dx[col].notna().sum()) if col in dx.columns else 0
        missing_cnt = total_records - valid_cnt
        valid_pct = round((valid_cnt / total_records * 100.0), 2) if total_records > 0 else 0.0
        missing_pct = round(100.0 - valid_pct, 2)
        total_valid_cells += valid_cnt
        sensor_avail[col] = {
            "valid_records": valid_cnt,
            "missing_records": missing_cnt,
            "availability_pct": valid_pct,
            "missing_pct": missing_pct,
        }

    overall_comp = round((total_valid_cells / total_cells * 100.0), 2) if total_cells > 0 else 0.0

    # Temporal span & gaps
    t_start_str = None
    t_end_str = None
    span_days = 0.0
    span_hours = 0.0
    active_days = 0
    gap_count = 0
    longest_gap_min = 0.0
    largest_gap = None

    if time_column in dx.columns and total_records >= 2:
        t_min = dx[time_column].min()
        t_max = dx[time_column].max()
        t_start_str = str(t_min)
        t_end_str = str(t_max)
        diff_sec = (t_max - t_min).total_seconds()
        span_days = round(diff_sec / 86400.0, 2)
        span_hours = round(diff_sec / 3600.0, 1)
        active_days = int(dx[time_column].dt.date.nunique())

        # Gaps: consecutive intervals exceeding 3x expected sampling rate
        gap_threshold_sec = max(60.0, expected_interval_seconds * 3.0)
        time_deltas = dx[time_column].diff().dt.total_seconds().dropna()
        gaps_mask = time_deltas > gap_threshold_sec
        gap_count = int(gaps_mask.sum())

        if gap_count > 0:
            max_delta = time_deltas.max()
            longest_gap_min = round(max_delta / 60.0, 1)
            max_idx = time_deltas.idxmax()
            largest_gap = {
                "gap_duration_minutes": longest_gap_min,
                "gap_start": str(dx[time_column].iloc[max_idx - 1]),
                "gap_end": str(dx[time_column].iloc[max_idx]),
            }

    return DataQualityAnalyticsResult(
        total_records=total_records,
        overall_completeness_pct=overall_comp,
        duplicate_records=duplicate_count,
        start_time=t_start_str,
        end_time=t_end_str,
        duration_days=span_days,
        duration_hours=span_hours,
        active_calendar_days=active_days,
        sensor_availability=sensor_avail,
        timestamp_gaps_count=gap_count,
        longest_gap_minutes=longest_gap_min,
        largest_gap_details=largest_gap,
    )
