"""
AEROsense Descriptive Analytics Module
Computes robust univariate summary statistics, dispersion metrics, percentiles,
and missing-value audits across sensor telemetry series.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional, Union
import numpy as np
import pandas as pd


@dataclass
class DescriptiveStats:
    """Statistical summary metrics for an individual sensor channel."""
    sensor_name: str
    total_records: int
    valid_count: int
    missing_count: int
    missing_percentage: float
    mean: Optional[float] = None
    median: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    range: Optional[float] = None
    std: Optional[float] = None
    variance: Optional[float] = None
    skewness: Optional[float] = None
    kurtosis: Optional[float] = None
    p05: Optional[float] = None
    p25: Optional[float] = None
    p50: Optional[float] = None
    p75: Optional[float] = None
    p95: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert statistics to dictionary."""
        return asdict(self)


def calculate_sensor_descriptives(
    series: Union[pd.Series, List[float], np.ndarray],
    sensor_name: str = "sensor",
    precision: int = 2,
) -> DescriptiveStats:
    """
    Calculate comprehensive descriptive statistics for a single sensor series.
    Safely handles empty datasets, all-NaN arrays, and constant values.
    """
    if not isinstance(series, pd.Series):
        series = pd.Series(series, dtype=float)

    total_records = len(series)
    valid_series = pd.to_numeric(series, errors="coerce").dropna()
    valid_count = int(len(valid_series))
    missing_count = total_records - valid_count
    missing_pct = round((missing_count / total_records * 100.0), 2) if total_records > 0 else 0.0

    if valid_count == 0:
        return DescriptiveStats(
            sensor_name=sensor_name,
            total_records=total_records,
            valid_count=0,
            missing_count=missing_count,
            missing_percentage=missing_pct,
        )

    # Core moments and order statistics
    min_val = float(valid_series.min())
    max_val = float(valid_series.max())
    mean_val = float(valid_series.mean())
    median_val = float(valid_series.median())
    range_val = max_val - min_val

    # Sample dispersion
    if valid_count > 1:
        std_val = float(valid_series.std(ddof=1))
        var_val = float(valid_series.var(ddof=1))
    else:
        std_val = 0.0
        var_val = 0.0

    # Shape metrics (skewness and kurtosis require at least 3 points and non-zero variance)
    if valid_count >= 3 and std_val > 1e-6:
        skew_val = float(valid_series.skew())
        kurt_val = float(valid_series.kurtosis())
    else:
        skew_val = 0.0
        kurt_val = 0.0

    # Percentiles
    p05 = float(valid_series.quantile(0.05))
    p25 = float(valid_series.quantile(0.25))
    p50 = median_val
    p75 = float(valid_series.quantile(0.75))
    p95 = float(valid_series.quantile(0.95))

    return DescriptiveStats(
        sensor_name=sensor_name,
        total_records=total_records,
        valid_count=valid_count,
        missing_count=missing_count,
        missing_percentage=missing_pct,
        mean=round(mean_val, precision),
        median=round(median_val, precision),
        min=round(min_val, precision),
        max=round(max_val, precision),
        range=round(range_val, precision),
        std=round(std_val, precision),
        variance=round(var_val, precision),
        skewness=round(skew_val, precision) if not np.isnan(skew_val) else 0.0,
        kurtosis=round(kurt_val, precision) if not np.isnan(kurt_val) else 0.0,
        p05=round(p05, precision),
        p25=round(p25, precision),
        p50=round(p50, precision),
        p75=round(p75, precision),
        p95=round(p95, precision),
    )


def calculate_dataset_descriptives(
    df: pd.DataFrame,
    sensor_columns: Optional[List[str]] = None,
    precision: int = 2,
) -> Dict[str, DescriptiveStats]:
    """
    Calculate summary statistics across multiple sensor columns in a DataFrame.
    Returns a dictionary mapping column_name -> DescriptiveStats.
    """
    if df.empty:
        return {}

    cols = sensor_columns or [c for c in df.columns if c not in ("id", "timestamp", "date", "source", "entry_id")]
    results = {}
    for col in cols:
        if col in df.columns:
            results[col] = calculate_sensor_descriptives(df[col], sensor_name=col, precision=precision)
    return results


def descriptives_to_dataframe(stats_dict: Dict[str, DescriptiveStats]) -> pd.DataFrame:
    """Convert a dictionary of DescriptiveStats into an exportable Pandas DataFrame."""
    if not stats_dict:
        return pd.DataFrame()
    rows = [s.to_dict() for s in stats_dict.values()]
    return pd.DataFrame(rows)
