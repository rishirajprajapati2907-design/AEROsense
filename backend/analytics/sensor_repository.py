"""
AEROsense Sensor Repository
Encapsulates CRUD operations, bulk insertions with duplicate prevention,
parameterized range queries, and CSV export for sensor observations.
"""

import os
import csv
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple, Union
import pandas as pd

from backend.database.db_connection import DatabaseConnectionManager, default_db_manager
from backend.database.models import SensorReading, SensorMetadata

logger = logging.getLogger(__name__)


def _normalize_timestamp_str(ts_val: Union[str, datetime, Any]) -> str:
    """Normalize timestamp representation to space-separated UTC string for consistent SQLite sorting."""
    if isinstance(ts_val, (datetime, pd.Timestamp)):
        s = ts_val.isoformat()
    else:
        s = str(ts_val)
    return s.replace("T", " ").replace("Z", "+00:00")


class SensorRepository:
    """Data access repository for the `sensor_readings` table."""

    def __init__(self, db_manager: Optional[DatabaseConnectionManager] = None):
        self.db = db_manager or default_db_manager

    def insert_reading(self, reading: Union[SensorReading, Dict[str, Any]]) -> Optional[int]:
        """
        Insert an individual sensor reading using parameterized SQL.
        Returns the new row ID, or None if skipped as duplicate.
        """
        data = reading.to_dict() if isinstance(reading, SensorReading) else reading

        # Format timestamp to ISO string if datetime object passed
        ts = data.get("timestamp")
        if ts is not None:
            ts = _normalize_timestamp_str(ts)

        sql = """
        INSERT INTO sensor_readings (
            timestamp, temperature, humidity, smoke, carbon_monoxide,
            ammonia, nitrogen_oxides, pm25, source, entry_id
        ) VALUES (
            :timestamp, :temperature, :humidity, :smoke, :carbon_monoxide,
            :ammonia, :nitrogen_oxides, :pm25, :source, :entry_id
        )
        ON CONFLICT DO NOTHING;
        """
        params = {
            "timestamp": ts,
            "temperature": data.get("temperature"),
            "humidity": data.get("humidity"),
            "smoke": data.get("smoke"),
            "carbon_monoxide": data.get("carbon_monoxide"),
            "ammonia": data.get("ammonia"),
            "nitrogen_oxides": data.get("nitrogen_oxides"),
            "pm25": data.get("pm25"),
            "source": data.get("source", "unknown"),
            "entry_id": str(data.get("entry_id")) if data.get("entry_id") is not None else None,
        }

        with self.db.transaction() as conn:
            cursor = conn.execute(sql, params)
            if cursor.rowcount > 0:
                return cursor.lastrowid
            return None

    def bulk_insert_readings(
        self,
        readings: Union[List[Dict[str, Any]], pd.DataFrame],
        source: str = "unknown",
        batch_size: int = 1000,
    ) -> Tuple[int, int]:
        """
        Efficiently insert historical or batch readings using chunked transactions.
        Idempotent: Uses `ON CONFLICT DO NOTHING` to prevent duplicate imports.
        Returns:
            (inserted_count, skipped_duplicates_count)
        """
        if isinstance(readings, pd.DataFrame):
            df = readings.copy()
            # Support both standardized names and field1-7
            field_name_map = {
                "field1": "temperature",
                "field2": "humidity",
                "field3": "smoke",
                "field4": "carbon_monoxide",
                "field5": "ammonia",
                "field6": "nitrogen_oxides",
                "field7": "pm25",
            }
            for fid, std in field_name_map.items():
                if std not in df.columns and fid in df.columns:
                    df[std] = df[fid]

            if "timestamp" in df.columns:
                df["timestamp"] = df["timestamp"].astype(str)

            records: List[Dict[str, Any]] = df.to_dict(orient="records")
        else:
            records = [r.to_dict() if hasattr(r, "to_dict") else r for r in readings]

        if not records:
            return 0, 0

        total_inserted = 0
        total_records = len(records)

        with self.db.transaction() as conn:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(sensor_readings);").fetchall()}
            has_device_id = "device_id" in cols

            if has_device_id:
                sql = """
                INSERT INTO sensor_readings (
                    timestamp, temperature, humidity, smoke, carbon_monoxide,
                    ammonia, nitrogen_oxides, pm25, source, entry_id, device_id
                ) VALUES (
                    :timestamp, :temperature, :humidity, :smoke, :carbon_monoxide,
                    :ammonia, :nitrogen_oxides, :pm25, :source, :entry_id, :device_id
                )
                ON CONFLICT DO NOTHING;
                """
            else:
                sql = """
                INSERT INTO sensor_readings (
                    timestamp, temperature, humidity, smoke, carbon_monoxide,
                    ammonia, nitrogen_oxides, pm25, source, entry_id
                ) VALUES (
                    :timestamp, :temperature, :humidity, :smoke, :carbon_monoxide,
                    :ammonia, :nitrogen_oxides, :pm25, :source, :entry_id
                )
                ON CONFLICT DO NOTHING;
                """

            for i in range(0, total_records, batch_size):
                chunk = records[i : i + batch_size]
                formatted_chunk = []
                for r in chunk:
                    ts = r.get("timestamp")
                    if ts is not None:
                        ts = _normalize_timestamp_str(ts)
                    row_dict = {
                        "timestamp": ts,
                        "temperature": r.get("temperature"),
                        "humidity": r.get("humidity"),
                        "smoke": r.get("smoke"),
                        "carbon_monoxide": r.get("carbon_monoxide"),
                        "ammonia": r.get("ammonia"),
                        "nitrogen_oxides": r.get("nitrogen_oxides"),
                        "pm25": r.get("pm25"),
                        "source": r.get("source", source) or source,
                        "entry_id": str(r.get("entry_id")) if r.get("entry_id") is not None else None,
                    }
                    if has_device_id:
                        row_dict["device_id"] = r.get("device_id")
                    formatted_chunk.append(row_dict)

                cursor = conn.executemany(sql, formatted_chunk)
                total_inserted += cursor.rowcount

        skipped_count = total_records - total_inserted
        return total_inserted, skipped_count

    def get_latest_reading(self, source: Optional[str] = None) -> Optional[SensorReading]:
        """Retrieve the most recent sensor reading from the database."""
        sql = "SELECT * FROM sensor_readings "
        params: List[Any] = []
        if source:
            sql += "WHERE source = ? "
            params.append(source)
        sql += "ORDER BY timestamp DESC, id DESC LIMIT 1;"

        with self.db.get_connection() as conn:
            row = conn.execute(sql, params).fetchone()
            if row:
                return SensorReading.from_row(row)
            return None

    @staticmethod
    def _rows_to_dataframe(cursor) -> pd.DataFrame:
        """Fast SQLite cursor-to-DataFrame conversion avoiding per-row dict allocation."""
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        if not rows:
            return pd.DataFrame(columns=columns)
        # Convert sqlite3.Row objects into plain tuples before DataFrame construction
        df = pd.DataFrame.from_records([tuple(r) for r in rows], columns=columns)
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
        return df

    def get_readings_by_date_range(
        self,
        start_date: Union[str, datetime],
        end_date: Union[str, datetime],
        source: Optional[str] = None,
        as_dataframe: bool = True,
    ) -> Union[pd.DataFrame, List[SensorReading]]:
        """Query readings between two timestamps using indexed range filter."""
        start_str = _normalize_timestamp_str(start_date)
        end_str = _normalize_timestamp_str(end_date)

        sql = "SELECT * FROM sensor_readings WHERE timestamp >= ? AND timestamp <= ? "
        params: List[Any] = [start_str, end_str]
        if source:
            sql += "AND source = ? "
            params.append(source)
        sql += "ORDER BY timestamp ASC;"

        with self.db.get_connection() as conn:
            cursor = conn.execute(sql, params)
            if as_dataframe:
                return self._rows_to_dataframe(cursor)
            rows = cursor.fetchall()
            return [SensorReading.from_row(r) for r in rows]

    def get_readings_by_sensor(
        self,
        sensor_column: str,
        limit: int = 100,
        source: Optional[str] = None,
    ) -> pd.DataFrame:
        """Retrieve historical series for a specific sensor channel."""
        valid_sensors = [
            "temperature", "humidity", "smoke", "carbon_monoxide",
            "ammonia", "nitrogen_oxides", "pm25"
        ]
        if sensor_column not in valid_sensors:
            raise ValueError(f"Invalid sensor column '{sensor_column}'. Must be one of {valid_sensors}")

        sql = f"SELECT id, timestamp, {sensor_column}, source, entry_id FROM sensor_readings WHERE {sensor_column} IS NOT NULL "
        params: List[Any] = []
        if source:
            sql += "AND source = ? "
            params.append(source)
        sql += "ORDER BY timestamp DESC LIMIT ?;"
        params.append(limit)

        with self.db.get_connection() as conn:
            df = self._rows_to_dataframe(conn.execute(sql, params))
            if df.empty:
                return pd.DataFrame(columns=["id", "timestamp", sensor_column, "source", "entry_id"])
            return df.sort_values("timestamp").reset_index(drop=True)

    def get_readings_by_source(
        self,
        source: str,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        """Retrieve records filtered by data provenance source."""
        sql = "SELECT * FROM sensor_readings WHERE source = ? ORDER BY timestamp ASC"
        params: List[Any] = [source]
        if limit:
            sql += " LIMIT ?"
            params.append(limit)

        with self.db.get_connection() as conn:
            return self._rows_to_dataframe(conn.execute(sql, params))

    def get_readings_dataframe(
        self,
        source: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        """Convenience method to query readings as a DataFrame."""
        if source:
            return self.get_readings_by_source(source=source, limit=limit)
        sql = "SELECT * FROM sensor_readings ORDER BY timestamp ASC"
        params: List[Any] = []
        if limit:
            sql += " LIMIT ?"
            params.append(limit)
        with self.db.get_connection() as conn:
            return self._rows_to_dataframe(conn.execute(sql, params))

    def get_downsampled_readings(
        self,
        start_date: Optional[Union[str, datetime]] = None,
        end_date: Optional[Union[str, datetime]] = None,
        source: Optional[str] = None,
        interval: str = "auto",
        max_points: int = 800,
    ) -> pd.DataFrame:
        """Retrieve sensor readings bucketed/downsampled cleanly for high-speed charting."""
        clauses: List[str] = []
        params: List[Any] = []
        if start_date is not None:
            clauses.append("timestamp >= ?")
            params.append(_normalize_timestamp_str(start_date))
        if end_date is not None:
            clauses.append("timestamp <= ?")
            params.append(_normalize_timestamp_str(end_date))
        if source:
            clauses.append("source = ?")
            params.append(source)

        where_sql = f"WHERE {' AND '.join(clauses)} " if clauses else ""
        sql = (
            "SELECT timestamp, temperature, humidity, smoke, carbon_monoxide, "
            "ammonia, nitrogen_oxides, pm25 "
            f"FROM sensor_readings {where_sql}ORDER BY timestamp ASC;"
        )
        with self.db.get_connection() as conn:
            df = self._rows_to_dataframe(conn.execute(sql, params))

        if df.empty:
            return df

        df = df.dropna(subset=["timestamp"]).sort_values("timestamp")
        numeric_cols = [
            "temperature", "humidity", "smoke", "carbon_monoxide",
            "ammonia", "nitrogen_oxides", "pm25"
        ]
        rule_map = {"1m": "1min", "5m": "5min", "15m": "15min", "1h": "1h", "6h": "6h", "1d": "1D"}
        rule = rule_map.get(interval.lower()) if interval else None

        if rule is None and interval == "auto" and len(df) > max_points:
            span_seconds = max(1.0, (df["timestamp"].iloc[-1] - df["timestamp"].iloc[0]).total_seconds())
            bucket_seconds = max(60, int(span_seconds // max(1, max_points)))
            rule = f"{bucket_seconds}s"

        if rule:
            resampled = df.set_index("timestamp")[numeric_cols].resample(rule).mean().dropna(how="all").reset_index()
            return resampled

        return df.reset_index(drop=True)

    def check_duplicate(
        self,
        source: str,
        entry_id: Optional[str] = None,
        timestamp: Optional[str] = None,
    ) -> bool:
        """Check whether a reading from the given source already exists in database."""
        if entry_id is not None:
            sql = "SELECT 1 FROM sensor_readings WHERE source = ? AND entry_id = ? LIMIT 1;"
            params = [source, str(entry_id)]
        elif timestamp is not None:
            sql = "SELECT 1 FROM sensor_readings WHERE source = ? AND timestamp = ? LIMIT 1;"
            params = [source, str(timestamp)]
        else:
            return False

        with self.db.get_connection() as conn:
            res = conn.execute(sql, params).fetchone()
            return res is not None

    def get_reading_count(self, source: Optional[str] = None) -> int:
        """Return total count of stored records (optionally filtered by source)."""
        sql = "SELECT COUNT(*) FROM sensor_readings "
        params: List[Any] = []
        if source:
            sql += "WHERE source = ? "
            params.append(source)

        with self.db.get_connection() as conn:
            return int(conn.execute(sql, params).fetchone()[0])

    def export_to_csv(
        self,
        file_path: str,
        start_date: Optional[Union[str, datetime]] = None,
        end_date: Optional[Union[str, datetime]] = None,
        source: Optional[str] = None,
    ) -> str:
        """Export sensor readings from the database to a standard CSV file."""
        if start_date and end_date:
            df = self.get_readings_by_date_range(start_date, end_date, source=source, as_dataframe=True)
        elif source:
            df = self.get_readings_by_source(source=source)
        else:
            with self.db.get_connection() as conn:
                df = self._rows_to_dataframe(conn.execute("SELECT * FROM sensor_readings ORDER BY timestamp ASC;"))

        os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
        df.to_csv(file_path, index=False)
        return file_path

    def get_all_metadata(self) -> Dict[str, SensorMetadata]:
        """Retrieve all sensor metadata records indexed by sensor_id or standard_name."""
        sql = "SELECT * FROM sensor_metadata ORDER BY sensor_id ASC;"
        with self.db.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
            result = {}
            for r in rows:
                meta = SensorMetadata.from_row(r)
                result[meta.sensor_id] = meta
            return result

    def get_sensor_metadata(self, sensor_id: str) -> Optional[SensorMetadata]:
        """Retrieve metadata for a specific sensor by ID or standard_name."""
        sql = "SELECT * FROM sensor_metadata WHERE sensor_id = ? OR standard_name = ? LIMIT 1;"
        with self.db.get_connection() as conn:
            row = conn.execute(sql, (sensor_id, sensor_id)).fetchone()
            if row:
                return SensorMetadata.from_row(row)
            return None
