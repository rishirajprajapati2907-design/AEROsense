"""
AEROsense Database Package
Provides SQLite persistence, models, repositories, and connection managers.
"""

from backend.database.models import (
    SensorReading,
    SensorMetadata,
    AnomalyLog,
    PredictionLog,
    SystemLog,
    NotificationRecord,
    DeviceRecord,
)
from backend.database.db_connection import (
    DatabaseConnectionManager,
    get_db_connection,
    get_db_transaction,
    DEFAULT_DB_PATH,
)
from backend.database.db_initializer import initialize_database
from backend.database.sensor_repository import SensorRepository
from backend.database.anomaly_repository import AnomalyRepository
from backend.database.prediction_repository import PredictionRepository
from backend.database.system_repository import SystemRepository
from backend.database.device_repository import DeviceRepository
from backend.database.backup_service import DatabaseBackupService

__all__ = [
    "SensorReading",
    "SensorMetadata",
    "AnomalyLog",
    "PredictionLog",
    "SystemLog",
    "NotificationRecord",
    "DeviceRecord",
    "DatabaseConnectionManager",
    "get_db_connection",
    "get_db_transaction",
    "DEFAULT_DB_PATH",
    "initialize_database",
    "SensorRepository",
    "AnomalyRepository",
    "PredictionRepository",
    "SystemRepository",
    "DeviceRepository",
    "DatabaseBackupService",
]
