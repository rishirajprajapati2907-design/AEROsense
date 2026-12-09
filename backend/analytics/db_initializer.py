"""
AEROsense Database Schema & Initializer
Creates SQLite tables, indexes, uniqueness constraints, and seeds default sensor metadata.
"""

import json
import logging
from typing import Optional
import sqlite3

from backend.database.db_connection import DatabaseConnectionManager
from config import SENSOR_FIELDS
from backend.processing.data_validator import SENSOR_BOUNDS

logger = logging.getLogger(__name__)

CREATE_TABLES_SQL = """
-- 1. Multi-channel Sensor Observations
CREATE TABLE IF NOT EXISTS sensor_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    temperature REAL,
    humidity REAL,
    smoke REAL,
    carbon_monoxide REAL,
    ammonia REAL,
    nitrogen_oxides REAL,
    pm25 REAL,
    source TEXT NOT NULL,
    entry_id TEXT,
    device_id TEXT
);

-- Fast query indexes
CREATE INDEX IF NOT EXISTS idx_sensor_readings_timestamp 
    ON sensor_readings(timestamp);

CREATE INDEX IF NOT EXISTS idx_sensor_readings_source 
    ON sensor_readings(source);

CREATE INDEX IF NOT EXISTS idx_sensor_readings_source_ts 
    ON sensor_readings(source, timestamp);

-- Uniqueness indexes preventing duplicate imports
CREATE UNIQUE INDEX IF NOT EXISTS idx_sensor_readings_source_entry_uniq 
    ON sensor_readings(source, entry_id) 
    WHERE entry_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_sensor_readings_source_ts_uniq 
    ON sensor_readings(source, timestamp) 
    WHERE entry_id IS NULL;


-- 2. Sensor Metadata & Hardware Catalog
CREATE TABLE IF NOT EXISTS sensor_metadata (
    sensor_id TEXT PRIMARY KEY,
    sensor_name TEXT NOT NULL,
    standard_name TEXT NOT NULL,
    description TEXT,
    unit TEXT NOT NULL,
    thingspeak_field TEXT NOT NULL,
    min_valid REAL,
    max_valid REAL,
    config_json TEXT
);


-- 3. Anomaly & Outlier Incident Logs
CREATE TABLE IF NOT EXISTS anomaly_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_name TEXT NOT NULL,
    detected_value REAL,
    timestamp TEXT NOT NULL,
    method TEXT NOT NULL,
    severity TEXT NOT NULL,
    explanation TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_anomaly_logs_timestamp 
    ON anomaly_logs(timestamp);

CREATE INDEX IF NOT EXISTS idx_anomaly_logs_sensor 
    ON anomaly_logs(sensor_name);


-- 4. AI Forecast & Prediction Logs
CREATE TABLE IF NOT EXISTS prediction_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_name TEXT NOT NULL,
    predicted_value REAL NOT NULL,
    prediction_timestamp TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    confidence_lower REAL,
    confidence_upper REAL
);

CREATE INDEX IF NOT EXISTS idx_prediction_logs_target 
    ON prediction_logs(prediction_timestamp);

CREATE INDEX IF NOT EXISTS idx_prediction_logs_sensor 
    ON prediction_logs(sensor_name);


-- 5. System Audit & Operation Event Logs
CREATE TABLE IF NOT EXISTS system_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    event_description TEXT NOT NULL,
    timestamp TEXT NOT NULL DEFAULT (datetime('now')),
    status TEXT NOT NULL DEFAULT 'SUCCESS',
    details_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp 
    ON system_logs(timestamp);

CREATE INDEX IF NOT EXISTS idx_system_logs_type 
    ON system_logs(event_type);


-- 6. Notification & Advisory Logs
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'INFO',
    is_read INTEGER NOT NULL DEFAULT 0,
    related_entity TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    dedup_hash TEXT UNIQUE
);

CREATE INDEX IF NOT EXISTS idx_notifications_timestamp 
    ON notifications(created_at);

CREATE INDEX IF NOT EXISTS idx_notifications_category 
    ON notifications(category);

CREATE INDEX IF NOT EXISTS idx_notifications_read 
    ON notifications(is_read);


-- 7. Integrated Physical IoT Devices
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

CREATE INDEX IF NOT EXISTS idx_devices_status 
    ON devices(status);
"""


def seed_sensor_metadata(conn: sqlite3.Connection):
    """Seed hardware specifications and calibration bands for all 7 physical channels."""
    metadata_rows = []
    for fid, cfg in SENSOR_FIELDS.items():
        bounds = SENSOR_BOUNDS.get(fid, {})
        config_data = {
            "icon": cfg.get("icon", ""),
            "precision": cfg.get("precision", 2),
            "thresholds": cfg.get("thresholds", {}),
            "default_calibration": cfg.get("default_calibration", {}),
        }
        metadata_rows.append((
            fid,
            cfg.get("name", fid),
            bounds.get("standard_name", fid),
            cfg.get("description", ""),
            cfg.get("default_unit", ""),
            fid,
            bounds.get("min_valid"),
            bounds.get("max_valid"),
            json.dumps(config_data),
        ))

    conn.executemany(
        """
        INSERT INTO sensor_metadata (
            sensor_id, sensor_name, standard_name, description, unit,
            thingspeak_field, min_valid, max_valid, config_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(sensor_id) DO UPDATE SET
            sensor_name = excluded.sensor_name,
            standard_name = excluded.standard_name,
            description = excluded.description,
            unit = excluded.unit,
            min_valid = excluded.min_valid,
            max_valid = excluded.max_valid,
            config_json = excluded.config_json;
        """,
        metadata_rows,
    )


def seed_default_devices(conn: sqlite3.Connection):
    """Seed default physical ESP32 station."""
    config_data = {
        "channel_name": "AEROsense Air Quality",
        "poll_interval_seconds": 15,
        "sensor_mapping": {
            "field1": {"name": "Temperature", "unit": "°C", "role": "Microclimate Ambient", "pin": "DHT22 Pin 4", "type": "Calibrated Digital"},
            "field2": {"name": "Relative Humidity", "unit": "%", "role": "Microclimate Moisture", "pin": "DHT22 Pin 4", "type": "Calibrated Digital"},
            "field3": {"name": "Smoke / Volatiles", "unit": "ADC", "role": "Airborne Particulate/Combustion", "pin": "MQ-2 ADC GPIO34", "type": "Analog Gas"},
            "field4": {"name": "Carbon Monoxide (CO)", "unit": "ADC", "role": "Toxic Gas Incomplete Combustion", "pin": "MQ-7 ADC GPIO35", "type": "Analog Gas"},
            "field5": {"name": "Ammonia (NH3)", "unit": "ADC", "role": "Biological Contaminant", "pin": "MQ-135 ADC GPIO32", "type": "Analog Gas"},
            "field6": {"name": "Nitrogen Oxides (NOx)", "unit": "ADC", "role": "Combustion / Traffic Emitted", "pin": "MiCS-2714 ADC GPIO33", "type": "Analog Gas"},
            "field7": {"name": "Particulate Matter (PM2.5)", "unit": "ADC", "role": "Respirable Dust/Aerosol", "pin": "GP2Y1014AU0F GPIO36", "type": "Optical Dust"},
        },
    }
    conn.execute(
        """
        INSERT INTO devices (
            device_id, device_name, device_type, firmware_version,
            channel_id, status, stale_threshold_seconds, offline_threshold_seconds, config_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(device_id) DO UPDATE SET
            config_json = excluded.config_json
        """,
        (
            "ESP32-AEROSENSE-MAIN",
            "AEROsense Indoor Air Station #1",
            "ESP32",
            "1.0.0",
            3540991,
            "OFFLINE",
            900,
            3600,
            json.dumps(config_data),
        ),
    )


def initialize_database(db_path: Optional[str] = None, seed_metadata: bool = True) -> bool:
    """
    Initialize SQLite database: executes DDL schema script and seeds metadata.
    Safe to execute repeatedly (idempotent).
    """
    mgr = DatabaseConnectionManager(db_path)
    try:
        with mgr.transaction() as conn:
            conn.executescript(CREATE_TABLES_SQL)
            if seed_metadata:
                seed_sensor_metadata(conn)
                seed_default_devices(conn)
            
            # Record system initialization event
            conn.execute(
                """
                INSERT INTO system_logs (event_type, event_description, status)
                VALUES ('DATABASE_INIT', 'AEROsense database schema initialized successfully.', 'SUCCESS');
                """
            )
        logger.info(f"Database initialized successfully at {mgr.db_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize database at {mgr.db_path}: {e}")
        raise
