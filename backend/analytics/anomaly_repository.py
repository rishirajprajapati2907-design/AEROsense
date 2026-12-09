"""
AEROsense Anomaly Repository
Manages persistence, querying, and auditing for statistical outliers and anomaly incidents.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Union
import pandas as pd

from backend.database.db_connection import DatabaseConnectionManager, default_db_manager
from backend.database.models import AnomalyLog
from backend.processing.outlier_detector import OutlierEvent
from backend.intelligence.models import DetectedAnomaly

logger = logging.getLogger(__name__)


class AnomalyRepository:
    """Data access repository for the `anomaly_logs` table."""

    def __init__(self, db_manager: Optional[DatabaseConnectionManager] = None):
        self.db = db_manager or default_db_manager
        self._ensure_unique_index()

    def _ensure_unique_index(self) -> None:
        """Ensure uniqueness index on (sensor_name, timestamp, method) to prevent duplicate alerts."""
        try:
            with self.db.transaction() as conn:
                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_anomaly_logs_unique 
                    ON anomaly_logs(sensor_name, timestamp, method);
                """)
        except Exception as e:
            logger.debug("Unique index setup notification: %s", e)

    def _format_record(self, anomaly: Union[AnomalyLog, OutlierEvent, DetectedAnomaly, Dict[str, Any]]) -> Dict[str, Any]:
        """Convert any supported anomaly object into a standardized database dictionary."""
        if isinstance(anomaly, DetectedAnomaly):
            ts = anomaly.timestamp.isoformat() if anomaly.timestamp else datetime.now(timezone.utc).isoformat()
            return {
                "sensor_name": anomaly.sensor_name,
                "detected_value": anomaly.detected_value,
                "timestamp": ts,
                "method": anomaly.method,
                "severity": anomaly.severity,
                "explanation": anomaly.explanation,
            }
        elif isinstance(anomaly, OutlierEvent):
            ts = anomaly.timestamp.isoformat() if anomaly.timestamp else datetime.now(timezone.utc).isoformat()
            return {
                "sensor_name": anomaly.sensor,
                "detected_value": anomaly.value,
                "timestamp": ts,
                "method": anomaly.method,
                "severity": anomaly.severity,
                "explanation": f"Statistical outlier flagged by {anomaly.method} (score: {anomaly.score})",
            }
        elif isinstance(anomaly, AnomalyLog):
            return {
                "sensor_name": anomaly.sensor_name,
                "detected_value": anomaly.detected_value,
                "timestamp": anomaly.timestamp,
                "method": anomaly.method,
                "severity": anomaly.severity,
                "explanation": anomaly.explanation,
            }
        else:
            ts = anomaly.get("timestamp")
            if isinstance(ts, datetime):
                ts = ts.isoformat()
            return {
                "sensor_name": anomaly.get("sensor_name", anomaly.get("sensor", "unknown")),
                "detected_value": anomaly.get("detected_value", anomaly.get("value")),
                "timestamp": ts or datetime.now(timezone.utc).isoformat(),
                "method": anomaly.get("method", "Z_SCORE"),
                "severity": anomaly.get("severity", "WARNING"),
                "explanation": anomaly.get("explanation", anomaly.get("reason", "")),
            }

    def insert_anomaly(self, anomaly: Union[AnomalyLog, OutlierEvent, DetectedAnomaly, Dict[str, Any]]) -> Optional[int]:
        """Insert a single anomaly or outlier log into SQLite with duplicate prevention."""
        params = self._format_record(anomaly)
        sql = """
        INSERT OR IGNORE INTO anomaly_logs (
            sensor_name, detected_value, timestamp, method, severity, explanation
        ) VALUES (
            :sensor_name, :detected_value, :timestamp, :method, :severity, :explanation
        );
        """
        with self.db.transaction() as conn:
            cursor = conn.execute(sql, params)
            return cursor.lastrowid

    def bulk_insert_anomalies(
        self,
        anomalies: List[Union[AnomalyLog, OutlierEvent, DetectedAnomaly, Dict[str, Any]]],
        batch_size: int = 500,
    ) -> int:
        """Batch insert anomaly events within a single transaction with duplicate prevention."""
        if not anomalies:
            return 0

        formatted_records = [self._format_record(anom) for anom in anomalies]
        sql = """
        INSERT OR IGNORE INTO anomaly_logs (
            sensor_name, detected_value, timestamp, method, severity, explanation
        ) VALUES (
            :sensor_name, :detected_value, :timestamp, :method, :severity, :explanation
        );
        """

        total_inserted = 0
        with self.db.transaction() as conn:
            for i in range(0, len(formatted_records), batch_size):
                chunk = formatted_records[i : i + batch_size]
                cursor = conn.executemany(sql, chunk)
                total_inserted += cursor.rowcount

        return total_inserted

    def get_recent_anomalies(
        self,
        limit: int = 50,
        sensor_name: Optional[str] = None,
        severity: Optional[str] = None,
        method: Optional[str] = None,
        as_dataframe: bool = True,
    ) -> Union[pd.DataFrame, List[AnomalyLog]]:
        """Retrieve recent anomaly log entries ordered by occurrence timestamp descending."""
        sql = "SELECT * FROM anomaly_logs "
        conditions = []
        params: List[Any] = []
        if sensor_name:
            conditions.append("sensor_name = ?")
            params.append(sensor_name)
        if severity:
            conditions.append("UPPER(severity) = ?")
            params.append(severity.upper())
        if method:
            conditions.append("UPPER(method) = ?")
            params.append(method.upper())

        if conditions:
            sql += "WHERE " + " AND ".join(conditions) + " "

        sql += "ORDER BY timestamp DESC LIMIT ?;"
        params.append(limit)

        with self.db.get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            if as_dataframe:
                if not rows:
                    return pd.DataFrame(columns=[
                        "id", "sensor_name", "detected_value", "timestamp", "method", "severity", "explanation", "created_at"
                    ])
                return pd.DataFrame([dict(r) for r in rows])
            else:
                return [AnomalyLog.from_row(r) for r in rows]

    def get_anomalies_by_date_range(
        self,
        start_date: Union[str, datetime],
        end_date: Union[str, datetime],
    ) -> pd.DataFrame:
        """Retrieve anomalies occurring within a specific time window."""
        start_str = start_date.isoformat() if isinstance(start_date, datetime) else str(start_date)
        end_str = end_date.isoformat() if isinstance(end_date, datetime) else str(end_date)

        sql = "SELECT * FROM anomaly_logs WHERE timestamp >= ? AND timestamp <= ? ORDER BY timestamp DESC;"
        with self.db.get_connection() as conn:
            rows = conn.execute(sql, [start_str, end_str]).fetchall()
            if not rows:
                return pd.DataFrame(columns=[
                    "id", "sensor_name", "detected_value", "timestamp", "method", "severity", "explanation", "created_at"
                ])
            return pd.DataFrame([dict(r) for r in rows])

    def get_anomalies_by_method(self, method: Optional[str] = None) -> pd.DataFrame:
        """Retrieve anomalies filtered by detection algorithm."""
        if method:
            sql = "SELECT * FROM anomaly_logs WHERE UPPER(method) = ? ORDER BY timestamp DESC;"
            params = [method.upper()]
        else:
            sql = "SELECT * FROM anomaly_logs ORDER BY timestamp DESC;"
            params = []

        with self.db.get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            if not rows:
                return pd.DataFrame(columns=[
                    "id", "sensor_name", "detected_value", "timestamp", "method", "severity", "explanation", "created_at"
                ])
            return pd.DataFrame([dict(r) for r in rows])

    def get_sensor_anomaly_counts(self) -> Dict[str, int]:
        """Return breakdown of anomaly counts per sensor."""
        sql = "SELECT sensor_name, COUNT(*) as cnt FROM anomaly_logs GROUP BY sensor_name ORDER BY cnt DESC;"
        with self.db.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
            return {r["sensor_name"]: int(r["cnt"]) for r in rows}

    def get_method_counts(self) -> Dict[str, int]:
        """Return breakdown of anomaly counts per detection method."""
        sql = "SELECT method, COUNT(*) as cnt FROM anomaly_logs GROUP BY method ORDER BY cnt DESC;"
        with self.db.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
            return {r["method"]: int(r["cnt"]) for r in rows}

    def get_severity_counts(self) -> Dict[str, int]:
        """Return breakdown of anomaly counts per severity level."""
        sql = "SELECT severity, COUNT(*) as cnt FROM anomaly_logs GROUP BY severity ORDER BY cnt DESC;"
        with self.db.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
            return {r["severity"]: int(r["cnt"]) for r in rows}

    def get_anomaly_summary(self) -> Dict[str, Any]:
        """Return a consolidated summary of recorded anomalies."""
        total = self.get_anomaly_count()
        return {
            "total_anomalies": total,
            "by_sensor": self.get_sensor_anomaly_counts(),
            "by_method": self.get_method_counts(),
            "by_severity": self.get_severity_counts(),
        }

    def get_highest_deviations(self, limit: int = 10) -> pd.DataFrame:
        """Retrieve records with CRITICAL severity or extreme values."""
        sql = """
        SELECT * FROM anomaly_logs 
        WHERE UPPER(severity) = 'CRITICAL'
        ORDER BY timestamp DESC 
        LIMIT ?;
        """
        with self.db.get_connection() as conn:
            rows = conn.execute(sql, [limit]).fetchall()
            if not rows:
                # If no critical, return recent
                return self.get_recent_anomalies(limit=limit, as_dataframe=True)
            return pd.DataFrame([dict(r) for r in rows])

    def get_anomaly_count(self) -> int:
        """Return total number of recorded anomalies."""
        with self.db.get_connection() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM anomaly_logs;").fetchone()[0])
