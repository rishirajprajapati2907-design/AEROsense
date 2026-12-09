"""
AEROsense Database Models
Dataclasses representing domain entities across the SQLite database.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Dict, Any, Union
import json

__all__ = [
    "SensorReading",
    "SensorMetadata",
    "AnomalyLog",
    "PredictionLog",
    "SystemLog",
    "NotificationRecord",
    "DeviceRecord",
]


@dataclass
class SensorReading:
    """Represents a single multi-channel indoor air quality sensor observation."""
    id: Optional[int] = None
    timestamp: Optional[str] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    smoke: Optional[float] = None
    carbon_monoxide: Optional[float] = None
    ammonia: Optional[float] = None
    nitrogen_oxides: Optional[float] = None
    pm25: Optional[float] = None
    source: str = "unknown"
    entry_id: Optional[str] = None
    device_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary for database insertion."""
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "smoke": self.smoke,
            "carbon_monoxide": self.carbon_monoxide,
            "ammonia": self.ammonia,
            "nitrogen_oxides": self.nitrogen_oxides,
            "pm25": self.pm25,
            "source": self.source,
            "entry_id": str(self.entry_id) if self.entry_id is not None else None,
            "device_id": self.device_id,
        }

    @classmethod
    def from_row(cls, row: Any) -> "SensorReading":
        """Instantiate SensorReading from sqlite3.Row or dict."""
        d = dict(row)
        return cls(
            id=d.get("id"),
            timestamp=d.get("timestamp"),
            temperature=d.get("temperature"),
            humidity=d.get("humidity"),
            smoke=d.get("smoke"),
            carbon_monoxide=d.get("carbon_monoxide"),
            ammonia=d.get("ammonia"),
            nitrogen_oxides=d.get("nitrogen_oxides"),
            pm25=d.get("pm25"),
            source=d.get("source", "unknown"),
            entry_id=str(d.get("entry_id")) if d.get("entry_id") is not None else None,
            device_id=d.get("device_id"),
        )


@dataclass
class SensorMetadata:
    """Hardware and operational metadata for a sensor channel."""
    sensor_id: str
    sensor_name: str
    standard_name: str
    description: str
    unit: str
    thingspeak_field: str
    min_valid: Optional[float] = None
    max_valid: Optional[float] = None
    config_json: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_row(cls, row: Any) -> "SensorMetadata":
        d = dict(row)
        return cls(
            sensor_id=d.get("sensor_id", ""),
            sensor_name=d.get("sensor_name", ""),
            standard_name=d.get("standard_name", ""),
            description=d.get("description", ""),
            unit=d.get("unit", ""),
            thingspeak_field=d.get("thingspeak_field", ""),
            min_valid=d.get("min_valid"),
            max_valid=d.get("max_valid"),
            config_json=d.get("config_json"),
        )


@dataclass
class AnomalyLog:
    """Record of an anomalous sensor observation or statistical outlier."""
    id: Optional[int] = None
    sensor_name: str = ""
    detected_value: Optional[float] = None
    timestamp: Optional[str] = None
    method: str = "Z_SCORE"
    severity: str = "WARNING"
    explanation: str = ""
    created_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "sensor_name": self.sensor_name,
            "detected_value": self.detected_value,
            "timestamp": self.timestamp,
            "method": self.method,
            "severity": self.severity,
            "explanation": self.explanation,
            "created_at": self.created_at,
        }

    @classmethod
    def from_row(cls, row: Any) -> "AnomalyLog":
        d = dict(row)
        return cls(
            id=d.get("id"),
            sensor_name=d.get("sensor_name", ""),
            detected_value=d.get("detected_value"),
            timestamp=d.get("timestamp"),
            method=d.get("method", "Z_SCORE"),
            severity=d.get("severity", "WARNING"),
            explanation=d.get("explanation", ""),
            created_at=d.get("created_at"),
        )


@dataclass
class PredictionLog:
    """Historical record of AI predictive forecasts."""
    id: Optional[int] = None
    sensor_name: str = ""
    predicted_value: Optional[float] = None
    prediction_timestamp: Optional[str] = None
    model_name: str = "BASELINE_HEURISTIC"
    model_version: str = "1.0"
    created_at: Optional[str] = None
    confidence_lower: Optional[float] = None
    confidence_upper: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "sensor_name": self.sensor_name,
            "predicted_value": self.predicted_value,
            "prediction_timestamp": self.prediction_timestamp,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "created_at": self.created_at,
            "confidence_lower": self.confidence_lower,
            "confidence_upper": self.confidence_upper,
        }

    @classmethod
    def from_row(cls, row: Any) -> "PredictionLog":
        d = dict(row)
        return cls(
            id=d.get("id"),
            sensor_name=d.get("sensor_name", ""),
            predicted_value=d.get("predicted_value"),
            prediction_timestamp=d.get("prediction_timestamp"),
            model_name=d.get("model_name", ""),
            model_version=d.get("model_version", "1.0"),
            created_at=d.get("created_at"),
            confidence_lower=d.get("confidence_lower"),
            confidence_upper=d.get("confidence_upper"),
        )


@dataclass
class SystemLog:
    """Audit log of platform data lifecycle events and errors."""
    id: Optional[int] = None
    event_type: str = "INFO"
    event_description: str = ""
    timestamp: Optional[str] = None
    status: str = "SUCCESS"
    details_json: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "event_type": self.event_type,
            "event_description": self.event_description,
            "timestamp": self.timestamp,
            "status": self.status,
            "details_json": self.details_json,
        }

    @classmethod
    def from_row(cls, row: Any) -> "SystemLog":
        d = dict(row)
        return cls(
            id=d.get("id"),
            event_type=d.get("event_type", "INFO"),
            event_description=d.get("event_description", ""),
            timestamp=d.get("timestamp"),
            status=d.get("status", "SUCCESS"),
            details_json=d.get("details_json"),
        )


@dataclass
class NotificationRecord:
    """Notification entity representing platform events, alerts, and advisories."""
    id: Optional[int] = None
    title: str = ""
    description: str = ""
    category: str = "SENSOR_CONNECTIVITY"
    severity: str = "INFO"  # INFO, WARNING, CRITICAL
    is_read: int = 0  # 0: unread, 1: read
    related_entity: Optional[str] = None
    created_at: Optional[str] = None
    dedup_hash: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "severity": self.severity,
            "is_read": self.is_read,
            "related_entity": self.related_entity,
            "created_at": self.created_at,
            "dedup_hash": self.dedup_hash,
        }

    @classmethod
    def from_row(cls, row: Any) -> "NotificationRecord":
        d = dict(row)
        return cls(
            id=d.get("id"),
            title=d.get("title", ""),
            description=d.get("description", ""),
            category=d.get("category", "SENSOR_CONNECTIVITY"),
            severity=d.get("severity", "INFO"),
            is_read=int(d.get("is_read", 0)),
            related_entity=d.get("related_entity"),
            created_at=d.get("created_at"),
            dedup_hash=d.get("dedup_hash"),
        )


@dataclass
class DeviceRecord:
    """Represents an integrated physical IoT hardware node (e.g. ESP32)."""
    device_id: str = "ESP32-AEROSENSE-MAIN"
    device_name: str = "AEROsense Indoor Air Station #1"
    device_type: str = "ESP32"
    firmware_version: str = "1.0.0"
    mac_address: Optional[str] = None
    ip_address: Optional[str] = None
    channel_id: int = 3540991
    status: str = "OFFLINE"  # ONLINE, OFFLINE, STALE, UNKNOWN
    last_seen: Optional[str] = None
    last_successful_upload: Optional[str] = None
    total_packets_sent: int = 0
    stale_threshold_seconds: int = 900
    offline_threshold_seconds: int = 3600
    config_json: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "device_name": self.device_name,
            "device_type": self.device_type,
            "firmware_version": self.firmware_version,
            "mac_address": self.mac_address,
            "ip_address": self.ip_address,
            "channel_id": self.channel_id,
            "status": self.status,
            "last_seen": self.last_seen,
            "last_successful_upload": self.last_successful_upload,
            "total_packets_sent": self.total_packets_sent,
            "stale_threshold_seconds": self.stale_threshold_seconds,
            "offline_threshold_seconds": self.offline_threshold_seconds,
            "config_json": self.config_json,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_row(cls, row: Any) -> "DeviceRecord":
        d = dict(row)
        return cls(
            device_id=d.get("device_id", "ESP32-AEROSENSE-MAIN"),
            device_name=d.get("device_name", "AEROsense Indoor Air Station #1"),
            device_type=d.get("device_type", "ESP32"),
            firmware_version=d.get("firmware_version", "1.0.0"),
            mac_address=d.get("mac_address"),
            ip_address=d.get("ip_address"),
            channel_id=int(d.get("channel_id", 3540991)),
            status=d.get("status", "OFFLINE"),
            last_seen=d.get("last_seen"),
            last_successful_upload=d.get("last_successful_upload"),
            total_packets_sent=int(d.get("total_packets_sent", 0)),
            stale_threshold_seconds=int(d.get("stale_threshold_seconds", 900)),
            offline_threshold_seconds=int(d.get("offline_threshold_seconds", 3600)),
            config_json=d.get("config_json"),
            created_at=d.get("created_at"),
            updated_at=d.get("updated_at"),
        )


