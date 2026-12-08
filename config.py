"""
AEROsense Dashboard Configuration
Channel ID: 3540991 | Name: AEROsense Air Quality | Access: PRIVATE
"""

import os
import sys
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ThingSpeak Channel Settings
def _resolve_read_api_key() -> str:
    """Resolve API key securely from environment variables first, falling back to Streamlit secrets only if loaded."""
    env_key = os.environ.get("THINGSPEAK_READ_API_KEY", "").strip()
    if env_key and env_key != "YOUR_READ_API_KEY_HERE":
        return env_key
    if "streamlit" in sys.modules:
        try:
            st = sys.modules["streamlit"]
            if hasattr(st, "secrets") and "THINGSPEAK_READ_API_KEY" in st.secrets:
                key = str(st.secrets["THINGSPEAK_READ_API_KEY"]).strip()
                if key and key != "YOUR_READ_API_KEY":
                    return key
        except Exception:
            pass
    return env_key

DEFAULT_CHANNEL_ID = int(os.environ.get("THINGSPEAK_CHANNEL_ID", "3540991").strip() or 3540991)
DEFAULT_READ_API_KEY = _resolve_read_api_key()
DEFAULT_CHANNEL_NAME = "AEROsense Air Quality"
THINGSPEAK_BASE_URL = "https://api.thingspeak.com"

# Timing & Rate Limits
REFRESH_INTERVAL_SECONDS = 15  # Conforms to ThingSpeak rate limit (15s minimum for free tier)
STALE_DATA_TIMEOUT_SECONDS = 300  # 5 minutes: warning for stale data
OFFLINE_TIMEOUT_SECONDS = 900    # 15 minutes: marked offline

# Field Mapping (1-indexed matching ThingSpeak field names)
SENSOR_FIELDS: Dict[str, Dict[str, Any]] = {
    "field1": {
        "id": "field1",
        "name": "Temperature",
        "short_name": "Temp",
        "default_unit": "°C",
        "alt_unit": "°F",
        "icon": "🌡️",
        "precision": 1,
        "description": "Ambient room temperature",
        # Validated comfort bands (°C)
        "thresholds": {
            "optimal_min": 20.0,
            "optimal_max": 24.5,
            "moderate_min": 18.0,
            "moderate_max": 27.0,
            "warning_min": 15.0,
            "warning_max": 30.0,
        },
        "default_calibration": {"scale": 1.0, "offset": 0.0},
    },
    "field2": {
        "id": "field2",
        "name": "Relative Humidity",
        "short_name": "Humidity",
        "default_unit": "%",
        "alt_unit": "%",
        "icon": "💧",
        "precision": 1,
        "description": "Relative indoor air humidity",
        # Validated comfort bands (% RH)
        "thresholds": {
            "optimal_min": 35.0,
            "optimal_max": 50.0,
            "moderate_min": 30.0,
            "moderate_max": 60.0,
            "warning_min": 20.0,
            "warning_max": 70.0,
        },
        "default_calibration": {"scale": 1.0, "offset": 0.0},
    },
    "field3": {
        "id": "field3",
        "name": "Smoke",
        "short_name": "Smoke",
        "default_unit": "ADC",
        "alt_unit": "ADC",
        "icon": "💨",
        "precision": 0,
        "description": "Raw MQ-2 analog sensor reading (0–1023 scale; uncalibrated to ppm)",
        "thresholds": {
            "optimal_max": 280.0,
            "moderate_max": 320.0,
            "warning_max": 340.0,
        },
        "default_calibration": {"scale": 1.0, "offset": 0.0},
    },
    "field4": {
        "id": "field4",
        "name": "Carbon Monoxide",
        "short_name": "CO",
        "default_unit": "ADC",
        "alt_unit": "ADC",
        "icon": "⚠️",
        "precision": 0,
        "description": "Raw MQ-7 analog sensor reading (0–1023 scale; uncalibrated to ppm)",
        "thresholds": {
            "optimal_max": 300.0,
            "moderate_max": 350.0,
            "warning_max": 400.0,
        },
        "default_calibration": {"scale": 1.0, "offset": 0.0},
    },
    "field5": {
        "id": "field5",
        "name": "Ammonia",
        "short_name": "NH3",
        "default_unit": "ADC",
        "alt_unit": "ADC",
        "icon": "🧪",
        "precision": 0,
        "description": "Raw MQ-137 analog sensor reading (0–1023 scale; uncalibrated to ppm)",
        "thresholds": {
            "optimal_max": 220.0,
            "moderate_max": 280.0,
            "warning_max": 350.0,
        },
        "default_calibration": {"scale": 1.0, "offset": 0.0},
    },
    "field6": {
        "id": "field6",
        "name": "Nitrogen Oxides",
        "short_name": "NOx",
        "default_unit": "ADC",
        "alt_unit": "ADC",
        "icon": "🏭",
        "precision": 0,
        "description": "Raw MiCS-6814 analog sensor reading (0–1023 scale; uncalibrated to ppm)",
        "thresholds": {
            "optimal_max": 180.0,
            "moderate_max": 220.0,
            "warning_max": 280.0,
        },
        "default_calibration": {"scale": 1.0, "offset": 0.0},
    },
    "field7": {
        "id": "field7",
        "name": "Particulate Matter 2.5",
        "short_name": "PM2.5",
        "default_unit": "ADC",
        "alt_unit": "ADC",
        "icon": "🌫️",
        "precision": 1,
        "description": "Optical dust sensor raw ADC reading (ceiling at 560.9 ADC in archive)",
        "thresholds": {
            "optimal_max": 300.0,
            "moderate_max": 450.0,
            "warning_max": 500.0,
        },
        "default_calibration": {"scale": 1.0, "offset": 0.0},
    },
}

# Field 8 is explicitly noted as not configured
FIELD_8_NAME = "Not configured"
