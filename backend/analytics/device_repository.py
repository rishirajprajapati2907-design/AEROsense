"""
AEROsense Device Repository
Data access layer for physical IoT station identification, configuration, and status tracking in SQLite.
"""

import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Union
import sqlite3

from backend.database.db_connection import DatabaseConnectionManager, default_db_manager
from backend.database.models import DeviceRecord

logger = logging.getLogger(__name__)

__all__ = ["DeviceRepository", "DeviceRecord"]


class DeviceRepository:
    """Encapsulates CRUD operations and status tracking for IoT devices in SQLite."""

    def __init__(self, db_manager: Optional[DatabaseConnectionManager] = None):
        self.db = db_manager or default_db_manager
        self._ensure_table()

    def _ensure_table(self):
        """Ensure devices table and indices exist."""
        sql = """
        CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            device_name TEXT NOT NULL,
            device_type TEXT NOT NULL DEFAULT 'ESP32',
            firmware_version TEXT DEFAULT '1.0.0',
            mac_address TEXT,
            ip_address TEXT,
            channel_id INTEGER,
            status TEXT NOT NULL DEFAULT 'OFFLINE',
            last_seen TEXT,
            last_successful_upload TEXT,
            total_packets_sent INTEGER DEFAULT 0,
            stale_threshold_seconds INTEGER DEFAULT 900,
            offline_threshold_seconds INTEGER DEFAULT 3600,
            config_json TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_devices_status ON devices(status);
        """
        try:
            with self.db.get_connection() as conn:
                conn.executescript(sql)
        except Exception as e:
            logger.error(f"Error ensuring devices table: {e}", exc_info=True)

    def register_device(self, device: Union[DeviceRecord, Dict[str, Any]]) -> bool:
        """Register or update a hardware station in the database."""
        data = device.to_dict() if isinstance(device, DeviceRecord) else device
        cfg_str = data.get("config_json")
        if isinstance(cfg_str, dict):
            cfg_str = json.dumps(cfg_str)

        sql = """
        INSERT INTO devices (
            device_id, device_name, device_type, firmware_version,
            mac_address, ip_address, channel_id, status, last_seen,
            last_successful_upload, total_packets_sent, stale_threshold_seconds,
            offline_threshold_seconds, config_json, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(device_id) DO UPDATE SET
            device_name = excluded.device_name,
            device_type = excluded.device_type,
            firmware_version = excluded.firmware_version,
            mac_address = COALESCE(excluded.mac_address, devices.mac_address),
            ip_address = COALESCE(excluded.ip_address, devices.ip_address),
            channel_id = excluded.channel_id,
            status = excluded.status,
            last_seen = COALESCE(excluded.last_seen, devices.last_seen),
            last_successful_upload = COALESCE(excluded.last_successful_upload, devices.last_successful_upload),
            total_packets_sent = excluded.total_packets_sent,
            stale_threshold_seconds = excluded.stale_threshold_seconds,
            offline_threshold_seconds = excluded.offline_threshold_seconds,
            config_json = COALESCE(excluded.config_json, devices.config_json),
            updated_at = datetime('now');
        """
        try:
            with self.db.get_connection() as conn:
                conn.execute(
                    sql,
                    (
                        data.get("device_id", "ESP32-AEROSENSE-MAIN"),
                        data.get("device_name", "AEROsense Indoor Air Station"),
                        data.get("device_type", "ESP32"),
                        data.get("firmware_version", "1.0.0"),
                        data.get("mac_address"),
                        data.get("ip_address"),
                        int(data.get("channel_id", 3540991)),
                        data.get("status", "OFFLINE"),
                        data.get("last_seen"),
                        data.get("last_successful_upload"),
                        int(data.get("total_packets_sent", 0)),
                        int(data.get("stale_threshold_seconds", 900)),
                        int(data.get("offline_threshold_seconds", 3600)),
                        cfg_str,
                    ),
                )
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error registering device: {e}", exc_info=True)
            return False

    def get_device(self, device_id: str) -> Optional[DeviceRecord]:
        """Fetch a single device by ID."""
        sql = "SELECT * FROM devices WHERE device_id = ? LIMIT 1"
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(sql, (device_id,))
                row = cursor.fetchone()
                if row:
                    return DeviceRecord.from_row(row)
                return None
        except Exception as e:
            logger.error(f"Error fetching device {device_id}: {e}", exc_info=True)
            return None

    def get_all_devices(self) -> List[DeviceRecord]:
        """Fetch all registered devices."""
        sql = "SELECT * FROM devices ORDER BY device_id ASC"
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(sql)
                return [DeviceRecord.from_row(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error fetching devices: {e}", exc_info=True)
            return []

    def update_status(
        self,
        device_id: str,
        status: str,
        last_seen: Optional[str] = None,
        last_upload: Optional[str] = None,
    ) -> bool:
        """Update hardware connectivity state and communication timestamps."""
        fields = ["status = ?", "updated_at = datetime('now')"]
        params: List[Any] = [status]

        if last_seen:
            fields.append("last_seen = ?")
            params.append(last_seen)

        if last_upload:
            fields.append("last_successful_upload = ?")
            params.append(last_upload)

        params.append(device_id)
        sql = f"UPDATE devices SET {', '.join(fields)} WHERE device_id = ?"

        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(sql, params)
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error updating status for {device_id}: {e}", exc_info=True)
            return False

    def record_packet(
        self,
        device_id: str,
        timestamp: Optional[str] = None,
        is_successful: bool = True,
    ) -> bool:
        """Increment packet counter and record communication timestamp."""
        ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if is_successful:
            sql = """
            UPDATE devices SET
                total_packets_sent = total_packets_sent + 1,
                last_seen = ?,
                last_successful_upload = ?,
                updated_at = datetime('now')
            WHERE device_id = ?;
            """
            params = (ts, ts, device_id)
        else:
            sql = """
            UPDATE devices SET
                last_seen = ?,
                updated_at = datetime('now')
            WHERE device_id = ?;
            """
            params = (ts, device_id)

        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(sql, params)
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error recording packet for {device_id}: {e}", exc_info=True)
            return False

    def delete_device(self, device_id: str) -> bool:
        """Delete device from registry."""
        sql = "DELETE FROM devices WHERE device_id = ?"
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(sql, (device_id,))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error deleting device {device_id}: {e}", exc_info=True)
            return False
