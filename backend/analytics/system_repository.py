"""
AEROsense System Log Repository
Maintains audit trails for data ingestion, pipeline errors, and platform status events.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import pandas as pd

from backend.database.db_connection import DatabaseConnectionManager, default_db_manager
from backend.database.models import SystemLog

logger = logging.getLogger(__name__)


class SystemRepository:
    """Data access repository for the `system_logs` audit table."""

    def __init__(self, db_manager: Optional[DatabaseConnectionManager] = None):
        self.db = db_manager or default_db_manager

    def log_event(
        self,
        event_type: str,
        event_description: str,
        status: str = "SUCCESS",
        details: Optional[Dict[str, Any]] = None,
    ) -> Optional[int]:
        """Record a system lifecycle event or error in the database."""
        details_str = json.dumps(details) if details else None
        now_ts = datetime.now(timezone.utc).isoformat()

        sql = """
        INSERT INTO system_logs (event_type, event_description, timestamp, status, details_json)
        VALUES (?, ?, ?, ?, ?);
        """
        try:
            with self.db.transaction() as conn:
                cursor = conn.execute(sql, (event_type, event_description, now_ts, status, details_str))
                return cursor.lastrowid
        except Exception as e:
            logger.error(f"Failed to record system event ({event_type}): {e}")
            return None

    def get_recent_logs(
        self,
        limit: int = 50,
        event_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> pd.DataFrame:
        """Retrieve recent system audit logs."""
        sql = "SELECT * FROM system_logs "
        conditions = []
        params: List[Any] = []

        if event_type:
            conditions.append("event_type = ?")
            params.append(event_type)
        if status:
            conditions.append("status = ?")
            params.append(status)

        if conditions:
            sql += "WHERE " + " AND ".join(conditions) + " "

        sql += "ORDER BY timestamp DESC, id DESC LIMIT ?;"
        params.append(limit)

        with self.db.get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            if not rows:
                return pd.DataFrame(columns=["id", "event_type", "event_description", "timestamp", "status", "details_json"])
            return pd.DataFrame([dict(r) for r in rows])
