"""
AEROsense Prediction Repository Module
Manages persistence, querying, and auditing for time-series forecast records in SQLite.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Union
import pandas as pd

from backend.database.db_connection import DatabaseConnectionManager, default_db_manager

logger = logging.getLogger(__name__)


class PredictionRepository:
    """Data access repository for the `prediction_logs` table."""

    def __init__(self, db_manager: Optional[DatabaseConnectionManager] = None):
        self.db = db_manager or default_db_manager
        self._ensure_unique_index()

    def _ensure_unique_index(self) -> None:
        """Ensure uniqueness index on (sensor_name, prediction_timestamp, model_name) to prevent duplicate forecasts."""
        try:
            with self.db.transaction() as conn:
                # Deduplicate pre-existing historical rows before creating unique index
                conn.execute("""
                    DELETE FROM prediction_logs 
                    WHERE id NOT IN (
                        SELECT MIN(id) 
                        FROM prediction_logs 
                        GROUP BY sensor_name, prediction_timestamp, model_name
                    );
                """)
                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_prediction_logs_unique 
                    ON prediction_logs(sensor_name, prediction_timestamp, model_name);
                """)
        except Exception as e:
            logger.debug("Unique index setup notification for prediction_logs: %s", e)

    def _format_record(self, pred: Any) -> Dict[str, Any]:
        """Normalize prediction record to SQLite dictionary."""
        if hasattr(pred, "to_dict"):
            d = pred.to_dict()
        elif isinstance(pred, dict):
            d = pred
        else:
            d = dict(pred)

        p_ts = d.get("prediction_timestamp")
        if isinstance(p_ts, datetime):
            p_ts = p_ts.isoformat()

        return {
            "sensor_name": str(d.get("sensor_name", "unknown")).lower(),
            "predicted_value": float(d["predicted_value"]),
            "prediction_timestamp": str(p_ts),
            "model_name": str(d.get("model_name", "UNKNOWN_MODEL")),
            "model_version": str(d.get("model_version", "v1.0")),
            "confidence_lower": float(d["confidence_lower"]) if d.get("confidence_lower") is not None else None,
            "confidence_upper": float(d["confidence_upper"]) if d.get("confidence_upper") is not None else None,
        }

    def insert_prediction(self, prediction: Dict[str, Any]) -> Optional[int]:
        """Insert a single forecast prediction into SQLite with duplicate prevention."""
        params = self._format_record(prediction)
        sql = """
        INSERT OR IGNORE INTO prediction_logs (
            sensor_name, predicted_value, prediction_timestamp, model_name,
            model_version, confidence_lower, confidence_upper
        ) VALUES (
            :sensor_name, :predicted_value, :prediction_timestamp, :model_name,
            :model_version, :confidence_lower, :confidence_upper
        );
        """
        with self.db.transaction() as conn:
            cursor = conn.execute(sql, params)
            return cursor.lastrowid

    def bulk_insert_predictions(self, predictions: List[Dict[str, Any]], batch_size: int = 500) -> int:
        """Batch insert predictions within a single transaction with duplicate prevention."""
        if not predictions:
            return 0

        formatted_records = [self._format_record(p) for p in predictions]
        sql = """
        INSERT OR IGNORE INTO prediction_logs (
            sensor_name, predicted_value, prediction_timestamp, model_name,
            model_version, confidence_lower, confidence_upper
        ) VALUES (
            :sensor_name, :predicted_value, :prediction_timestamp, :model_name,
            :model_version, :confidence_lower, :confidence_upper
        );
        """

        total_inserted = 0
        with self.db.transaction() as conn:
            for i in range(0, len(formatted_records), batch_size):
                chunk = formatted_records[i : i + batch_size]
                cursor = conn.executemany(sql, chunk)
                total_inserted += cursor.rowcount

        return total_inserted

    def get_recent_predictions(
        self,
        sensor_name: Optional[str] = None,
        model_name: Optional[str] = None,
        limit: int = 50,
        as_dataframe: bool = True,
    ) -> Union[pd.DataFrame, List[Dict[str, Any]]]:
        """Retrieve recent prediction records ordered by prediction_timestamp descending."""
        sql = "SELECT * FROM prediction_logs "
        conditions = []
        params: List[Any] = []

        if sensor_name:
            conditions.append("LOWER(sensor_name) = ?")
            params.append(sensor_name.lower())
        if model_name:
            conditions.append("model_name = ?")
            params.append(model_name)

        if conditions:
            sql += "WHERE " + " AND ".join(conditions) + " "

        sql += "ORDER BY prediction_timestamp DESC LIMIT ?;"
        params.append(limit)

        with self.db.get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            if as_dataframe:
                if not rows:
                    return pd.DataFrame(columns=[
                        "id", "sensor_name", "predicted_value", "prediction_timestamp",
                        "model_name", "model_version", "created_at", "confidence_lower", "confidence_upper"
                    ])
                df = pd.DataFrame([dict(r) for r in rows])
                df["prediction_timestamp"] = pd.to_datetime(df["prediction_timestamp"], errors="coerce", utc=True)
                return df
            return [dict(r) for r in rows]

    # Backwards compatibility alias for older tests
    get_latest_predictions = get_recent_predictions

    def get_prediction_count(self, sensor_name: Optional[str] = None) -> int:
        """Return total count of recorded predictions."""
        sql = "SELECT COUNT(*) FROM prediction_logs"
        params: List[Any] = []
        if sensor_name:
            sql += " WHERE LOWER(sensor_name) = ?"
            params.append(sensor_name.lower())

        with self.db.get_connection() as conn:
            return int(conn.execute(sql, params).fetchone()[0])
