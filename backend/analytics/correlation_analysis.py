"""
AEROsense Correlation Analysis Module
Calculates Pearson (linear) and Spearman (rank-order monotonic) correlation matrices,
formats heatmap-ready payloads for Plotly, and enforces scientific non-causality disclaimers.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional, Union
import numpy as np
import pandas as pd


@dataclass
class CorrelationResult:
    """Matrix payload and structured data for correlation visualization."""
    method: str  # "pearson" or "spearman"
    sensor_labels: List[str]
    correlation_matrix: List[List[float]]
    sample_sizes: Dict[str, int]
    pairwise_strongest: Optional[Dict[str, Any]]
    disclaimer: str = (
        "Scientific Notice: Correlation analysis identifies statistical association only "
        "and does not establish a causal or physical mechanism between parameters."
    )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def compute_correlation_matrix(
    df: pd.DataFrame,
    method: str = "pearson",
    sensor_columns: Optional[List[str]] = None,
    min_pairwise_samples: int = 5,
) -> CorrelationResult:
    """
    Compute pairwise Pearson or Spearman correlation matrix across sensor channels.
    Drops pairwise NaNs and guarantees bounded [-1.0, 1.0] output.
    """
    if method.lower() not in ("pearson", "spearman"):
        raise ValueError(f"Unsupported correlation method '{method}'. Must be 'pearson' or 'spearman'.")

    cols = sensor_columns or [c for c in df.columns if c not in ("id", "timestamp", "source", "entry_id", "date", "hour", "day_name", "week")]
    numeric_cols = []
    dx = df.copy()
    for c in cols:
        if c in dx.columns:
            dx[c] = pd.to_numeric(dx[c], errors="coerce")
            if dx[c].dropna().count() >= min_pairwise_samples and dx[c].dropna().std() > 1e-6:
                numeric_cols.append(c)

    if len(numeric_cols) < 2:
        return CorrelationResult(
            method=method.lower(),
            sensor_labels=numeric_cols,
            correlation_matrix=[],
            sample_sizes={c: int(dx[c].dropna().count()) for c in numeric_cols} if numeric_cols else {},
            pairwise_strongest=None,
        )

    if method.lower() == "spearman":
        corr_df = dx[numeric_cols].rank().corr(method="pearson")
    else:
        corr_df = dx[numeric_cols].corr(method="pearson")
    matrix_vals = corr_df.fillna(0.0).round(3).values.tolist()

    # Identify strongest off-diagonal correlation
    strongest_pair = None
    max_abs_r = -1.0
    for i in range(len(numeric_cols)):
        for j in range(i + 1, len(numeric_cols)):
            r_val = float(corr_df.iloc[i, j])
            if not np.isnan(r_val) and abs(r_val) > max_abs_r:
                max_abs_r = abs(r_val)
                strongest_pair = {
                    "sensor_a": numeric_cols[i],
                    "sensor_b": numeric_cols[j],
                    "coefficient": round(r_val, 3),
                    "relationship": "Strong Positive" if r_val > 0.7 else ("Moderate Positive" if r_val > 0.4 else ("Strong Negative" if r_val < -0.7 else ("Moderate Negative" if r_val < -0.4 else "Weak/Negligible"))),
                }

    sample_sizes = {c: int(dx[c].dropna().count()) for c in numeric_cols}

    return CorrelationResult(
        method=method.lower(),
        sensor_labels=numeric_cols,
        correlation_matrix=matrix_vals,
        sample_sizes=sample_sizes,
        pairwise_strongest=strongest_pair,
    )


def format_heatmap_payload(
    corr_result: CorrelationResult,
    label_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Format correlation matrix into Plotly-ready coordinates and annotations.
    """
    labels = corr_result.sensor_labels
    display_labels = [label_map.get(lbl, lbl.capitalize()) for lbl in labels] if label_map else labels
    z_matrix = corr_result.correlation_matrix
    text_matrix = [[f"{val:.2f}" for val in row] for row in z_matrix]

    return {
        "x": display_labels,
        "y": display_labels,
        "z": z_matrix,
        "text": text_matrix,
        "method": corr_result.method.capitalize(),
        "disclaimer": corr_result.disclaimer,
    }
