"""
AEROsense Versioned SQLite Schema Migrations.
Guarantees additive, repeatable migrations without mutating existing sensor readings.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import bcrypt

from backend.database.db_connection import DatabaseConnectionManager, default_db_manager
from backend.database.db_initializer import CREATE_TABLES_SQL, seed_sensor_metadata
from config import SENSOR_FIELDS

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(plain_password: str) -> str:
    """Hash a password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    if not plain_password or not password_hash or not password_hash.startswith("$2"):
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _migration_001_device_id_and_indexes(conn: sqlite3.Connection) -> None:
    """Ensure core tables exist and add nullable device_id + indexes on sensor_readings."""
    conn.executescript(CREATE_TABLES_SQL)
    seed_sensor_metadata(conn)

    cols = {row[1] for row in conn.execute("PRAGMA table_info(sensor_readings);").fetchall()}
    if "device_id" not in cols:
        conn.execute("ALTER TABLE sensor_readings ADD COLUMN device_id TEXT;")

    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_sensor_readings_device_ts "
        "ON sensor_readings(device_id, timestamp);"
    )


def _migration_002_saas_platform_tables(conn: sqlite3.Connection) -> None:
    """Create enterprise SaaS tables (runs, calibration, maintenance, alerts, RBAC, settings)."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            run_type TEXT NOT NULL,
            status TEXT NOT NULL,
            device_id TEXT,
            triggered_by TEXT DEFAULT 'system',
            started_at TEXT NOT NULL,
            finished_at TEXT,
            duration_ms REAL,
            rows_affected INTEGER NOT NULL DEFAULT 0,
            summary_json TEXT,
            error_message TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_runs_started_at ON runs(started_at DESC);
        CREATE INDEX IF NOT EXISTS idx_runs_type_status ON runs(run_type, status);

        CREATE TABLE IF NOT EXISTS field_mapping (
            field_key TEXT PRIMARY KEY,
            device_id TEXT NOT NULL DEFAULT 'ESP32-AEROSENSE-MAIN',
            sensor_key TEXT NOT NULL,
            display_name TEXT NOT NULL,
            unit TEXT NOT NULL,
            sensor_model TEXT,
            is_calibrated INTEGER NOT NULL DEFAULT 0,
            calibration_date TEXT,
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS calibration_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL DEFAULT 'ESP32-AEROSENSE-MAIN',
            sensor_key TEXT NOT NULL,
            field_key TEXT,
            method TEXT NOT NULL,
            reference_instrument TEXT,
            raw_baseline REAL,
            calibrated_unit TEXT,
            slope REAL,
            intercept REAL,
            calibrated_at TEXT NOT NULL,
            valid_until TEXT,
            is_verified INTEGER NOT NULL DEFAULT 0,
            notes TEXT,
            created_by TEXT DEFAULT 'admin'
        );
        CREATE INDEX IF NOT EXISTS idx_calibration_sensor ON calibration_records(sensor_key, is_verified);

        CREATE TABLE IF NOT EXISTS maintenance_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL DEFAULT 'ESP32-AEROSENSE-MAIN',
            sensor_key TEXT,
            title TEXT NOT NULL,
            description TEXT,
            task_type TEXT NOT NULL DEFAULT 'CALIBRATION',
            priority TEXT NOT NULL DEFAULT 'MEDIUM',
            status TEXT NOT NULL DEFAULT 'OPEN',
            due_date TEXT,
            completed_at TEXT,
            assigned_to TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_maintenance_status ON maintenance_tasks(status);

        CREATE TABLE IF NOT EXISTS alert_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_name TEXT NOT NULL UNIQUE,
            sensor_key TEXT NOT NULL,
            condition_op TEXT NOT NULL DEFAULT 'gt',
            warning_threshold REAL,
            critical_threshold REAL,
            cooldown_minutes INTEGER NOT NULL DEFAULT 15,
            severity TEXT NOT NULL DEFAULT 'WARNING',
            is_enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS alert_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_id INTEGER,
            device_id TEXT DEFAULT 'ESP32-AEROSENSE-MAIN',
            sensor_key TEXT NOT NULL,
            observed_value REAL,
            unit TEXT,
            severity TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            message TEXT NOT NULL,
            triggered_at TEXT NOT NULL DEFAULT (datetime('now')),
            acknowledged_at TEXT,
            acknowledged_by TEXT,
            resolved_at TEXT,
            dedup_key TEXT UNIQUE
        );
        CREATE INDEX IF NOT EXISTS idx_alert_events_status ON alert_events(status, triggered_at DESC);

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            report_format TEXT NOT NULL,
            start_date TEXT,
            end_date TEXT,
            file_path TEXT,
            file_size_bytes INTEGER NOT NULL DEFAULT 0,
            generated_by TEXT DEFAULT 'admin',
            status TEXT NOT NULL DEFAULT 'READY',
            metadata_json TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS roles (
            role_name TEXT PRIMARY KEY,
            description TEXT NOT NULL,
            is_system INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS permissions (
            permission_key TEXT PRIMARY KEY,
            description TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS role_permissions (
            role_name TEXT NOT NULL,
            permission_key TEXT NOT NULL,
            PRIMARY KEY (role_name, permission_key)
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            role_name TEXT NOT NULL DEFAULT 'viewer',
            password_hash TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            must_rotate_password INTEGER NOT NULL DEFAULT 0,
            last_login_at TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            resource_type TEXT NOT NULL,
            resource_id TEXT,
            status TEXT NOT NULL DEFAULT 'SUCCESS',
            details_json TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at DESC);

        CREATE TABLE IF NOT EXISTS app_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'general',
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )


def _migration_003_seed_defaults(conn: sqlite3.Connection) -> None:
    """Seed RBAC roles, field mappings (preserving ADC), alert defaults, and settings."""
    roles = [
        ("admin", "Full workspace administrator with system, user, and integration control", 1),
        ("operator", "Operations engineer managing devices, alerts, calibration, and models", 1),
        ("viewer", "Read-only observer for telemetry dashboards, analytics, and reports", 1),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO roles (role_name, description, is_system) VALUES (?, ?, ?);",
        roles,
    )

    permissions = [
        ("read:telemetry", "View live and historical sensor telemetry"),
        ("write:telemetry", "Trigger ingestion runs and CSV/ThingSpeak imports"),
        ("manage:devices", "Register, edit, and maintain IoT devices"),
        ("manage:alerts", "Configure alert rules and acknowledge alert events"),
        ("manage:models", "Train ML models and generate forecasts"),
        ("manage:users", "Create users and manage RBAC roles"),
        ("manage:settings", "Modify workspace settings, API keys, and calibration"),
        ("export:reports", "Generate and download PDF/Excel/CSV reports"),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO permissions (permission_key, description) VALUES (?, ?);",
        permissions,
    )

    role_perms: List[Tuple[str, str]] = []
    for perm_key, _ in permissions:
        role_perms.append(("admin", perm_key))
    for perm_key in ("read:telemetry", "write:telemetry", "manage:devices", "manage:alerts", "manage:models", "export:reports"):
        role_perms.append(("operator", perm_key))
    for perm_key in ("read:telemetry", "export:reports"):
        role_perms.append(("viewer", perm_key))
    conn.executemany(
        "INSERT OR IGNORE INTO role_permissions (role_name, permission_key) VALUES (?, ?);",
        role_perms,
    )

    sensor_models = {
        "field1": "DHT22 / BME280",
        "field2": "DHT22 / BME280",
        "field3": "MQ-2",
        "field4": "MQ-7 / MQ-9",
        "field5": "MQ-135",
        "field6": "MQ-135 / MiCS",
        "field7": "Optical Dust / PM2.5 ADC",
    }
    sensor_key_map = {
        "field1": "temperature",
        "field2": "humidity",
        "field3": "smoke",
        "field4": "carbon_monoxide",
        "field5": "ammonia",
        "field6": "nitrogen_oxides",
        "field7": "pm25",
    }
    now_iso = _utc_now_iso()
    for fid, cfg in SENSOR_FIELDS.items():
        default_unit = cfg.get("default_unit", "ADC")
        is_physical = 1 if default_unit in ("°C", "%") else 0
        conn.execute(
            """
            INSERT OR IGNORE INTO field_mapping (
                field_key, device_id, sensor_key, display_name, unit, sensor_model, is_calibrated, updated_at
            ) VALUES (?, 'ESP32-AEROSENSE-MAIN', ?, ?, ?, ?, ?, ?);
            """,
            (
                fid,
                sensor_key_map.get(fid, fid),
                cfg.get("name", fid),
                default_unit,
                sensor_models.get(fid, "ESP32 Sensor"),
                is_physical,
                now_iso,
            ),
        )

    default_settings = [
        ("aqi_standard", "", "aqi"),
        ("sync_interval_seconds", os.environ.get("AEROSENSE_SYNC_INTERVAL_SECONDS", "15"), "telemetry"),
        ("timezone", os.environ.get("AEROSENSE_TIMEZONE", "Asia/Kolkata"), "general"),
        ("thingspeak_channel_id", os.environ.get("THINGSPEAK_CHANNEL_ID", "3540991"), "integrations"),
        ("station_name", "AEROsense Node 01", "general"),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO app_settings (setting_key, setting_value, category, updated_at) VALUES (?, ?, ?, ?);",
        [(k, v, c, now_iso) for k, v, c in default_settings],
    )

    # Seed baseline rules only if alert_rules table is empty (raw units respected)
    rule_count = int(conn.execute("SELECT COUNT(*) FROM alert_rules;").fetchone()[0])
    if rule_count == 0:
        starter_rules = [
            ("High Ambient Temperature", "temperature", "gt", 30.0, 35.0, 15, "WARNING"),
            ("Elevated Relative Humidity", "humidity", "gt", 70.0, 85.0, 15, "WARNING"),
            ("Smoke Raw ADC Spike", "smoke", "gt", 1200.0, 1800.0, 10, "CRITICAL"),
            ("Carbon Monoxide Raw ADC Spike", "carbon_monoxide", "gt", 1200.0, 1800.0, 10, "CRITICAL"),
            ("Particulate Matter Raw ADC Spike", "pm25", "gt", 1500.0, 2200.0, 10, "CRITICAL"),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO alert_rules (
                rule_name, sensor_key, condition_op, warning_threshold, critical_threshold, cooldown_minutes, severity
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            starter_rules,
        )

    # Seed a single initial admin record without hardcoding passwords
    user_count = int(conn.execute("SELECT COUNT(*) FROM users;").fetchone()[0])
    if user_count == 0:
        admin_email = os.environ.get("AEROSENSE_ADMIN_EMAIL", "admin@aerosense.local").strip().lower()
        env_password = os.environ.get("AEROSENSE_ADMIN_PASSWORD", "").strip()
        pw_hash = hash_password(env_password) if env_password else "BOOTSTRAP_REQUIRED"
        conn.execute(
            """
            INSERT INTO users (email, full_name, role_name, password_hash, is_active, must_rotate_password)
            VALUES (?, 'AEROsense Admin', 'admin', ?, 1, ?);
            """,
            (admin_email, pw_hash, 0 if env_password else 1),
        )


MIGRATIONS: List[Tuple[int, str, Callable[[sqlite3.Connection], None]]] = [
    (1, "001_add_device_id_and_indexes", _migration_001_device_id_and_indexes),
    (2, "002_saas_platform_tables", _migration_002_saas_platform_tables),
    (3, "003_seed_defaults_and_admin", _migration_003_seed_defaults),
]


def run_migrations(db_manager: Optional[DatabaseConnectionManager] = None) -> Dict[str, Any]:
    """Run all pending schema migrations transactionally and idempotently."""
    mgr = db_manager or default_db_manager
    applied_now: List[str] = []

    with mgr.transaction() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """
        )
        applied_versions = {
            int(row[0])
            for row in conn.execute("SELECT version FROM schema_migrations;").fetchall()
        }

        for version, name, fn in MIGRATIONS:
            if version in applied_versions:
                continue
            logger.info("Applying database migration %s (%s)", version, name)
            fn(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?);",
                (version, name, _utc_now_iso()),
            )
            applied_now.append(name)

        total_applied = conn.execute(
            "SELECT version, name, applied_at FROM schema_migrations ORDER BY version ASC;"
        ).fetchall()

    return {
        "status": "OK",
        "applied_now": applied_now,
        "migrations": [dict(row) for row in total_applied],
    }
