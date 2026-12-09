"""
AEROsense Sensor Comparison Module
Enables bivariate comparative analysis between arbitrary sensor pairs (e.g., Temp vs RH,
Smoke vs CO, PM2.5 vs RH, NH3 vs NOx) with normalized overlay scaling, ratio tracking,
and explicit scientific disclaimers.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional, Tuple, Union
import numpy as np
import pandas as pd


@dataclass
class SensorComparisonResult:
    """Comprehensive comparison payload for two time-aligned sensor channels."""
    sensor_x: str
    sensor_y: str
    sample_count: int
    pearson_correlation: Optional[float]
    spearman_correlation: Optional[float]
    ols_slope: Optional[float]
    ols_intercept: Optional[float]
    r_squared: Optional[float]
    mean_ratio_x_to_y: Optional[float]
    normalized_dataframe: pd.DataFrame
    scientific_disclaimer: str = "Statistical association between sensors does not imply a causal physical relationship."

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Convert DataFrame to records for serialization
        d["normalized_dataframe"] = self.normalized_dataframe.to_dict(orient="records")
        return d


def compare_sensor_pair(
    df: pd.DataFrame,
    sensor_x: str,
    sensor_y: str,
    time_column: str = "timestamp",
    scaling: str = "min_max",  # "min_max" or "z_score"
) -> SensorComparisonResult:
    """
    Generate complete comparative telemetry for two sensor channels.
    Produces dual normalized series (0 to 1 for Min-Max, or mean 0 / std 1 for Z-Score),
    OLS regression slope, and ratio statistics.
    """
    if df.empty or sensor_x not in df.columns or sensor_y not in df.columns:
        return SensorComparisonResult(
            sensor_x=sensor_x,
            sensor_y=sensor_y,
            sample_count=0,
            pearson_correlation=None,
            spearman_correlation=None,
            ols_slope=None,
            ols_intercept=None,
            r_squared=None,
            mean_ratio_x_to_y=None,
            normalized_dataframe=pd.DataFrame(),
        )

    cols = [time_column, sensor_x, sensor_y] if time_column in df.columns else [sensor_x, sensor_y]
    sub = df[cols].copy()
    sub[sensor_x] = pd.to_numeric(sub[sensor_x], errors="coerce")
    sub[sensor_y] = pd.to_numeric(sub[sensor_y], errors="coerce")
    sub = sub.dropna(subset=[sensor_x, sensor_y]).reset_index(drop=True)
    n = len(sub)

    if n < 3:
        return SensorComparisonResult(
            sensor_x=sensor_x,
            sensor_y=sensor_y,
            sample_count=n,
            pearson_correlation=None,
            spearman_correlation=None,
            ols_slope=None,
            ols_intercept=None,
            r_squared=None,
            mean_ratio_x_to_y=None,
            normalized_dataframe=pd.DataFrame(),
        )

    x_vals = sub[sensor_x].values
    y_vals = sub[sensor_y].values

    # Normalized series for visual comparison
    if scaling == "z_score":
        x_std = x_vals.std(ddof=1) if len(x_vals) > 1 else 1.0
        y_std = y_vals.std(ddof=1) if len(y_vals) > 1 else 1.0
        norm_x = (x_vals - x_vals.mean()) / (x_std if x_std > 1e-6 else 1.0)
        norm_y = (y_vals - y_vals.mean()) / (y_std if y_std > 1e-6 else 1.0)
    else:
        # Min-Max [0, 1]
        x_rng = x_vals.max() - x_vals.min()
        y_rng = y_vals.max() - y_vals.min()
        norm_x = (x_vals - x_vals.min()) / (x_rng if x_rng > 1e-6 else 1.0)
        norm_y = (y_vals - y_vals.min()) / (y_rng if y_rng > 1e-6 else 1.0)

    sub[f"{sensor_x}_norm"] = np.round(norm_x, 4)
    sub[f"{sensor_y}_norm"] = np.round(norm_y, 4)

    # Correlation metrics (Spearman rank correlation defined as Pearson of ranks to avoid scipy dependency)
    pearson_r = float(sub[sensor_x].corr(sub[sensor_y], method="pearson"))
    spearman_rho = float(sub[sensor_x].rank().corr(sub[sensor_y].rank(), method="pearson"))

    # OLS linear fit: y = slope * x + intercept
    if x_vals.std() > 1e-6:
        slope, intercept = np.polyfit(x_vals, y_vals, 1)
        y_pred = slope * x_vals + intercept
        ss_tot = np.sum((y_vals - y_vals.mean()) ** 2)
        ss_res = np.sum((y_vals - y_pred) ** 2)
        r2 = max(0.0, min(1.0, 1.0 - (ss_res / ss_tot))) if ss_tot > 1e-9 else 0.0
        ols_slope = round(float(slope), 4)
        ols_intercept = round(float(intercept), 4)
        r_squared = round(float(r2), 4)
    else:
        ols_slope = 0.0
        ols_intercept = round(float(y_vals.mean()), 4)
        r_squared = 0.0

    # Ratio
    valid_denom = y_vals[y_vals != 0]
    valid_num = x_vals[y_vals != 0]
    mean_ratio = float(np.mean(valid_num / valid_denom)) if len(valid_denom) > 0 else None

    return SensorComparisonResult(
        sensor_x=sensor_x,
        sensor_y=sensor_y,
        sample_count=n,
        pearson_correlation=round(pearson_r, 3) if not np.isnan(pearson_r) else None,
        spearman_correlation=round(spearman_rho, 3) if not np.isnan(spearman_rho) else None,
        ols_slope=ols_slope,
        ols_intercept=ols_intercept,
        r_squared=r_squared,
        mean_ratio_x_to_y=round(mean_ratio, 3) if mean_ratio is not None else None,
        normalized_dataframe=sub,
    )


def calculate_sensor_ratio(
    df: pd.DataFrame,
    numerator_sensor: str,
    denominator_sensor: str,
    time_column: str = "timestamp",
) -> pd.DataFrame:
    """Calculate the ratio series between two sensors over time (e.g., Smoke/CO ratio)."""
    if df.empty or numerator_sensor not in df.columns or denominator_sensor not in df.columns:
        return pd.DataFrame()

    dx = df[[time_column, numerator_sensor, denominator_sensor]].dropna().copy()
    dx[numerator_sensor] = pd.to_numeric(dx[numerator_sensor], errors="coerce")
    dx[denominator_sensor] = pd.to_numeric(dx[denominator_sensor], errors="coerce")
    
    # Avoid zero division
    dx = dx[dx[denominator_sensor] != 0].copy()
    dx["ratio"] = (dx[numerator_sensor] / dx[denominator_sensor]).round(4)
    return dx
