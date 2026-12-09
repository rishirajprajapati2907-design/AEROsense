"""
AEROsense Environmental Insights Engine
Generates deterministic, rule-based environmental observations traceable to actual
statistical calculations (trends, volatility, period-record extremes, cross-correlations, and data quality).
Enforces engineering compliance: never outputs unsupported medical or clinical claims.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np

from backend.analytics.descriptive_analytics import calculate_dataset_descriptives
from backend.analytics.trend_analysis import evaluate_linear_trend
from backend.analytics.correlation_analysis import compute_correlation_matrix


@dataclass
class EnvironmentalInsight:
    """An individual verifiable analytical observation."""
    insight_id: str
    category: str       # "TREND", "STABILITY", "PEAK", "CORRELATION", "DATA_QUALITY"
    severity: str       # "INFO", "NOTICE", "ATTENTION"
    title: str
    description: str
    evidence_metrics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class EnvironmentalInsightsEngine:
    """
    Deterministic rule engine that synthesizes verifiable analytical observations.
    Evaluates statistical features without fabricating observations.
    """

    @classmethod
    def generate_insights(
        cls,
        df: pd.DataFrame,
        prior_df: Optional[pd.DataFrame] = None,
        sensor_columns: Optional[List[str]] = None,
        time_column: str = "timestamp",
    ) -> List[EnvironmentalInsight]:
        """
        Evaluate time-series dataset and produce structured, verifiable observations.
        """
        if df.empty:
            return [
                EnvironmentalInsight(
                    insight_id="ins_empty_dataset",
                    category="DATA_QUALITY",
                    severity="NOTICE",
                    title="Dataset Empty",
                    description="No sensor observations exist in the selected time window for analysis.",
                    evidence_metrics={"record_count": 0},
                )
            ]

        insights: List[EnvironmentalInsight] = []
        cols = sensor_columns or [c for c in df.columns if c not in ("id", time_column, "source", "entry_id", "date", "hour", "day_name", "week")]

        # 1. Descriptive stats for current window
        descriptives = calculate_dataset_descriptives(df, sensor_columns=cols)

        # Rule 1: Data Availability & Sufficiency Check
        for col, stats in descriptives.items():
            if stats.valid_count < 10:
                insights.append(
                    EnvironmentalInsight(
                        insight_id=f"ins_data_insufficient_{col}",
                        category="DATA_QUALITY",
                        severity="NOTICE",
                        title=f"{col.capitalize()} Data Insufficiency",
                        description=f"{col.capitalize()} has only {stats.valid_count} valid readings ({stats.missing_percentage:.1f}% missing). Statistical reliability is limited.",
                        evidence_metrics={"sensor": col, "valid_count": stats.valid_count, "missing_pct": stats.missing_percentage},
                    )
                )

        # Rule 2: Stability and Volatility Analysis
        for col, stats in descriptives.items():
            if stats.valid_count >= 15 and stats.std is not None:
                cv = (stats.std / abs(stats.mean)) if abs(stats.mean or 0) > 1e-4 else 0.0
                if cv < 0.05:
                    insights.append(
                        EnvironmentalInsight(
                            insight_id=f"ins_stability_{col}",
                            category="STABILITY",
                            severity="INFO",
                            title=f"{col.capitalize()} Thermal/Atmospheric Stability",
                            description=f"{col.capitalize()} remained exceptionally stable throughout the observation window (mean: {stats.mean}, standard deviation: {stats.std}).",
                            evidence_metrics={"sensor": col, "cv": round(cv, 4), "std": stats.std, "mean": stats.mean},
                        )
                    )
                elif cv > 0.35:
                    insights.append(
                        EnvironmentalInsight(
                            insight_id=f"ins_volatility_{col}",
                            category="STABILITY",
                            severity="ATTENTION",
                            title=f"Substantial {col.capitalize()} Dispersion",
                            description=f"{col.capitalize()} exhibited substantial variation with wide dispersion across readings (range: {stats.range}, std: {stats.std}).",
                            evidence_metrics={"sensor": col, "cv": round(cv, 4), "range": stats.range, "std": stats.std},
                        )
                    )

        # Rule 3: Trajectory & Linear Trend Analysis
        if time_column in df.columns:
            for col in cols:
                if col in df.columns:
                    trend = evaluate_linear_trend(df[col], df[time_column], sensor_name=col)
                    if trend.direction in ("INCREASING", "DECREASING") and abs(trend.percent_change) >= 10.0 and trend.r_squared >= 0.25:
                        insights.append(
                            EnvironmentalInsight(
                                insight_id=f"ins_trend_{col}",
                                category="TREND",
                                severity="NOTICE" if trend.direction == "INCREASING" else "INFO",
                                title=f"{col.capitalize()} {trend.direction.capitalize()} Trajectory",
                                description=trend.explanation,
                                evidence_metrics={
                                    "sensor": col,
                                    "direction": trend.direction,
                                    "percent_change": trend.percent_change,
                                    "slope_per_hour": trend.slope_per_hour,
                                    "r_squared": trend.r_squared,
                                },
                            )
                        )

        # Rule 4: Period-over-Period Delta Observations (if prior_df available)
        if prior_df is not None and not prior_df.empty:
            prior_desc = calculate_dataset_descriptives(prior_df, sensor_columns=cols)
            for col in cols:
                if col in descriptives and col in prior_desc:
                    c_stats = descriptives[col]
                    p_stats = prior_desc[col]
                    if c_stats.valid_count >= 10 and p_stats.valid_count >= 10 and p_stats.mean is not None and c_stats.mean is not None:
                        delta = c_stats.mean - p_stats.mean
                        if abs(p_stats.mean) > 1e-4:
                            pct_delta = round((delta / abs(p_stats.mean)) * 100.0, 1)
                        else:
                            pct_delta = 0.0

                        if abs(pct_delta) >= 15.0:
                            insights.append(
                                EnvironmentalInsight(
                                    insight_id=f"ins_period_shift_{col}",
                                    category="TREND",
                                    severity="ATTENTION" if pct_delta > 0 else "INFO",
                                    title=f"{col.capitalize()} Shift vs. Prior Period",
                                    description=f"{col.capitalize()} average shifted by {pct_delta:+.1f}% compared with the prior equivalent period ({p_stats.mean:.1f} ➔ {c_stats.mean:.1f}).",
                                    evidence_metrics={"sensor": col, "prior_mean": p_stats.mean, "current_mean": c_stats.mean, "delta_pct": pct_delta},
                                )
                            )

        # Rule 5: Peak & Boundary Conditions
        for col, stats in descriptives.items():
            if stats.valid_count >= 10 and stats.max is not None and stats.mean is not None and stats.std is not None:
                if stats.std > 1e-6 and (stats.max - stats.mean) > 3.0 * stats.std:
                    insights.append(
                        EnvironmentalInsight(
                            insight_id=f"ins_peak_{col}",
                            category="PEAK",
                            severity="ATTENTION",
                            title=f"{col.capitalize()} Elevated Period Peak",
                            description=f"{col.capitalize()} recorded an elevated peak value of {stats.max} (>3σ above the period average of {stats.mean}).",
                            evidence_metrics={"sensor": col, "peak_value": stats.max, "mean": stats.mean, "std": stats.std},
                        )
                    )

        # Rule 6: Strong Inter-Sensor Cross-Correlations
        corr_res = compute_correlation_matrix(df, method="spearman", sensor_columns=cols)
        if corr_res.pairwise_strongest:
            pair = corr_res.pairwise_strongest
            if abs(pair["coefficient"]) >= 0.75:
                insights.append(
                    EnvironmentalInsight(
                        insight_id=f"ins_corr_{pair['sensor_a']}_{pair['sensor_b']}",
                        category="CORRELATION",
                        severity="INFO",
                        title=f"{pair['relationship']} Association: {pair['sensor_a'].capitalize()} & {pair['sensor_b'].capitalize()}",
                        description=f"Strong monotonic association identified between {pair['sensor_a']} and {pair['sensor_b']} (Spearman ρ = {pair['coefficient']}). Note: statistical association does not establish causality.",
                        evidence_metrics=pair,
                    )
                )

        # Deduplicate and sort by severity (ATTENTION first, then NOTICE, then INFO)
        severity_order = {"ATTENTION": 0, "NOTICE": 1, "INFO": 2}
        insights.sort(key=lambda x: severity_order.get(x.severity, 3))
        return insights
