"""
ThingSpeak REST API Client for AEROsense Dashboard
Handles secure communication, response parsing, rate limits, staleness detection,
field mapping, and Pandas DataFrame conversions.
"""

import os
import time
import math
import logging
import threading
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass, field
import requests
import pandas as pd
import numpy as np

from config import (
    THINGSPEAK_BASE_URL,
    DEFAULT_CHANNEL_ID,
    DEFAULT_CHANNEL_NAME,
    STALE_DATA_TIMEOUT_SECONDS,
    OFFLINE_TIMEOUT_SECONDS,
    SENSOR_FIELDS,
)

logger = logging.getLogger(__name__)

# Standard Sensor Field Name Mapping
FIELD_NAME_MAP: Dict[str, str] = {
    "field1": "temperature",
    "field2": "humidity",
    "field3": "smoke",
    "field4": "co",
    "field5": "nh3",
    "field6": "nox",
    "field7": "pm25",
}

FRIENDLY_NAME_MAP: Dict[str, str] = {
    "field1": "Temperature (°C)",
    "field2": "Humidity (%)",
    "field3": "Smoke (ADC)",
    "field4": "Carbon Monoxide (ADC)",
    "field5": "Ammonia (ADC)",
    "field6": "Nitrogen Oxides (ADC)",
    "field7": "PM2.5 (ADC)",
}


def format_elapsed_time(seconds: Optional[float]) -> str:
    """Format elapsed seconds into human-readable duration string."""
    if seconds is None:
        return "Unknown"
    seconds = max(0.0, seconds)
    if seconds < 60:
        return f"{int(seconds)}s ago"
    elif seconds < 3600:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}m {secs}s ago"
    else:
        hours = int(seconds // 3600)
        mins = int((seconds % 3600) // 60)
        return f"{hours}h {mins}m ago"


@dataclass
class ChannelStatus:
    # Sensor connection state: strictly "LIVE", "STALE", or "OFFLINE"
    state: str              # "LIVE", "STALE", "OFFLINE" (or "DEMO")
    status_label: str       # Display label: "LIVE", "STALE", "OFFLINE", "DEMO MODE"
    status_color: str       # Hex color: #10B981 (LIVE), #F59E0B (STALE), #EF4444 (OFFLINE)
    api_connected: bool     # Indicates whether ThingSpeak REST API is reachable
    sensor_active: bool     # Indicates whether physical ESP32 is actively transmitting
    last_entry_time: Optional[datetime] = None
    seconds_since_last: Optional[float] = None
    time_elapsed_display: str = "—"
    error_message: Optional[str] = None
    details: str = ""
    is_demo: bool = False

    @property
    def is_connected(self) -> bool:
        """Backward compatibility for legacy callers."""
        return self.api_connected and self.state in ("LIVE", "STALE", "DEMO")


@dataclass
class TelemetryEntry:
    entry_id: Optional[int]
    timestamp: datetime
    values: Dict[str, Optional[float]]
    raw_values: Dict[str, Any]
    is_stale: bool = False
    is_demo: bool = False
    source: str = "thingspeak"

    def to_dict(self, include_mapped: bool = True) -> Dict[str, Any]:
        """Convert entry into dictionary with optional mapped sensor names."""
        res: Dict[str, Any] = {
            "entry_id": self.entry_id,
            "timestamp": self.timestamp,
            "is_stale": self.is_stale,
            "source": self.source,
        }
        for k, v in self.values.items():
            res[k] = v
            if include_mapped and k in FIELD_NAME_MAP:
                res[FIELD_NAME_MAP[k]] = v
        return res


class ThingSpeakClient:
    """Robust, reusable client for fetching ThingSpeak Channel telemetry."""

    def __init__(
        self,
        channel_id: int = DEFAULT_CHANNEL_ID,
        read_api_key: Optional[str] = None,
        base_url: str = THINGSPEAK_BASE_URL,
        timeout: float = 8.0,
        cache_ttl_seconds: float = 15.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.15,
    ):
        self.channel_id = channel_id
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.cache_ttl_seconds = max(0.0, float(cache_ttl_seconds))
        self.max_retries = max(0, int(max_retries))
        self.retry_backoff_seconds = max(0.0, float(retry_backoff_seconds))

        # Secure credential hierarchy: argument -> environment variable -> empty
        self.read_api_key = (
            read_api_key
            or os.environ.get("THINGSPEAK_READ_API_KEY", "").strip()
            or ""
        )
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "AEROsense-IndoorAirQuality-Dashboard/2.0",
            "Accept": "application/json",
        })
        self._last_request_time = 0.0
        self._cache_lock = threading.Lock()
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self.last_latency_ms: Optional[float] = None
        self.last_success_at: Optional[datetime] = None
        self.last_error: Optional[str] = None
        self.last_status: Optional[ChannelStatus] = None

    def set_api_key(self, api_key: str):
        """Update the Read API key securely and clear cached responses."""
        self.read_api_key = api_key.strip() if api_key else ""
        self.invalidate_cache()

    def invalidate_cache(self) -> None:
        """Clear all cached ThingSpeak responses."""
        with self._cache_lock:
            self._cache.clear()

    def _cache_get(self, key: str) -> Optional[Any]:
        if self.cache_ttl_seconds <= 0:
            return None
        now_mono = time.monotonic()
        with self._cache_lock:
            item = self._cache.get(key)
            if item is None:
                return None
            expires_at, value = item
            if now_mono <= expires_at:
                return value
            self._cache.pop(key, None)
            return None

    def _cache_set(self, key: str, value: Any) -> None:
        if self.cache_ttl_seconds <= 0:
            return
        with self._cache_lock:
            self._cache[key] = (time.monotonic() + self.cache_ttl_seconds, value)

    def _request_with_retry(
        self,
        url: str,
        params: Dict[str, Any],
        timeout: float,
    ) -> requests.Response:
        """Execute GET request with bounded exponential backoff on transient failures."""
        attempt = 0
        while True:
            t0 = time.perf_counter()
            self._last_request_time = time.time()
            try:
                response = self.session.get(url, params=params, timeout=timeout)
                self.last_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if response.status_code >= 500 and attempt < self.max_retries:
                    attempt += 1
                    time.sleep(self.retry_backoff_seconds * (2 ** (attempt - 1)))
                    continue
                return response
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                self.last_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if attempt >= self.max_retries:
                    self.last_error = type(exc).__name__
                    raise
                attempt += 1
                time.sleep(self.retry_backoff_seconds * (2 ** (attempt - 1)))

    def _parse_timestamp(self, ts_str: Optional[str]) -> Optional[datetime]:
        """Parse ThingSpeak ISO8601 UTC timestamp to timezone-aware datetime."""
        if not ts_str:
            return None
        try:
            ts_clean = str(ts_str).strip().replace("Z", "+00:00")
            utc_dt = datetime.fromisoformat(ts_clean)
            # Ensure timezone awareness
            if utc_dt.tzinfo is None:
                utc_dt = utc_dt.replace(tzinfo=timezone.utc)
            return utc_dt.astimezone()
        except Exception as e:
            logger.warning(f"Error parsing timestamp '{ts_str}': {e}")
            return None

    def _clean_float(self, raw_val: Any) -> Optional[float]:
        """Safely convert sensor raw values to float, preserving missing values."""
        if raw_val is None:
            return None
        val_str = str(raw_val).strip()
        if not val_str or val_str.lower() in ("nan", "null", "none", "err", "--", "na"):
            return None
        try:
            val = float(val_str)
            if math.isnan(val) or math.isinf(val):
                return None
            return val
        except (ValueError, TypeError):
            return None

    def fetch_latest(self, use_cache: bool = True) -> Tuple[Optional[TelemetryEntry], ChannelStatus]:
        """
        Fetch the most recent channel entry from ThingSpeak REST API.
        Uses short TTL caching when enabled and never fabricates sensor readings.
        """
        cache_key = f"latest:{self.channel_id}"
        if use_cache:
            cached = self._cache_get(cache_key)
            if cached is not None:
                return cached

        url = f"{self.base_url}/channels/{self.channel_id}/feeds/last.json"
        params: Dict[str, Any] = {}
        if self.read_api_key:
            params["api_key"] = self.read_api_key

        now_local = datetime.now().astimezone()

        try:
            response = self._request_with_retry(url, params=params, timeout=self.timeout)

            # Check HTTP responses & ThingSpeak auth reject responses
            if response.status_code in (401, 403) or (response.status_code == 400 and response.text.strip() == "-1"):
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=False,
                    sensor_active=False,
                    error_message="ThingSpeak rejected the Read API Key (-1). Private channels require your valid Channel Read API Key.",
                    details="ThingSpeak API authentication failed: Check Channel Read API Key in .env",
                )
                self.last_status = status
                return None, status
            elif response.status_code == 404:
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=False,
                    sensor_active=False,
                    error_message=f"ThingSpeak channel #{self.channel_id} not found.",
                    details="Channel not found on ThingSpeak servers.",
                )
                self.last_status = status
                return None, status
            elif response.status_code == 429:
                status = ChannelStatus(
                    state="STALE",
                    status_label="STALE",
                    status_color="#F59E0B",
                    api_connected=True,
                    sensor_active=False,
                    error_message="ThingSpeak rate limit exceeded. Minimum poll interval is 15 seconds.",
                    details="API rate limit hit. Throttling requests.",
                )
                self.last_status = status
                return None, status
            elif response.status_code != 200:
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=False,
                    sensor_active=False,
                    error_message=f"HTTP Error {response.status_code}: {response.text[:100]}",
                    details=f"API error code {response.status_code}",
                )
                self.last_status = status
                return None, status

            data = response.json()
            if not data or data == -1 or not isinstance(data, dict):
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=True,
                    sensor_active=False,
                    error_message="Channel has not recorded any feed entries yet.",
                    details="Channel exists, but 0 sensor records were found.",
                )
                self.last_status = status
                return None, status

            entry_id = data.get("entry_id")
            raw_ts = data.get("created_at")
            entry_dt = self._parse_timestamp(raw_ts) or now_local

            # Calculate time delta for stale data detection
            diff_seconds = max(0.0, (now_local - entry_dt).total_seconds())

            is_stale = diff_seconds > STALE_DATA_TIMEOUT_SECONDS
            is_offline = diff_seconds > OFFLINE_TIMEOUT_SECONDS
            elapsed_disp = format_elapsed_time(diff_seconds)

            if is_offline:
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=True,
                    sensor_active=False,
                    last_entry_time=entry_dt,
                    seconds_since_last=diff_seconds,
                    time_elapsed_display=elapsed_disp,
                    error_message=f"No sensor data received in {elapsed_disp} (ESP32 Station Offline).",
                    details="API link active, but physical sensor node is unresponsive (>15m).",
                )
            elif is_stale:
                status = ChannelStatus(
                    state="STALE",
                    status_label="STALE",
                    status_color="#F59E0B",
                    api_connected=True,
                    sensor_active=False,
                    last_entry_time=entry_dt,
                    seconds_since_last=diff_seconds,
                    time_elapsed_display=elapsed_disp,
                    error_message=f"Sensor reading delayed ({elapsed_disp}).",
                    details="API link active, but new sensor readings are delayed (>5m).",
                )
            else:
                status = ChannelStatus(
                    state="LIVE",
                    status_label="LIVE",
                    status_color="#10B981",
                    api_connected=True,
                    sensor_active=True,
                    last_entry_time=entry_dt,
                    seconds_since_last=diff_seconds,
                    time_elapsed_display=elapsed_disp,
                    details=f"Live sensor telemetry active (last updated {elapsed_disp}).",
                )

            values: Dict[str, Optional[float]] = {}
            for field_key in SENSOR_FIELDS.keys():
                values[field_key] = self._clean_float(data.get(field_key))

            entry = TelemetryEntry(
                entry_id=entry_id,
                timestamp=entry_dt,
                values=values,
                raw_values=data,
                is_stale=is_stale,
                is_demo=False,
                source="thingspeak_live",
            )
            self.last_success_at = now_local
            self.last_error = None
            self.last_status = status
            result = (entry, status)
            if use_cache:
                self._cache_set(cache_key, result)
            return result

        except requests.exceptions.Timeout:
            status = ChannelStatus(
                state="OFFLINE",
                status_label="OFFLINE",
                status_color="#EF4444",
                api_connected=False,
                sensor_active=False,
                error_message=f"ThingSpeak API request timed out (>{self.timeout}s).",
                details="HTTP request timed out.",
            )
            self.last_status = status
            return None, status
        except requests.exceptions.ConnectionError:
            status = ChannelStatus(
                state="OFFLINE",
                status_label="OFFLINE",
                status_color="#EF4444",
                api_connected=False,
                sensor_active=False,
                error_message="Could not connect to api.thingspeak.com. Check network connectivity.",
                details="Network connection error.",
            )
            self.last_status = status
            return None, status
        except Exception as e:
            status = ChannelStatus(
                state="OFFLINE",
                status_label="OFFLINE",
                status_color="#EF4444",
                api_connected=False,
                sensor_active=False,
                error_message=str(e),
                details="Unexpected client error.",
            )
            self.last_status = status
            return None, status

    def fetch_historical(
        self,
        results: int = 100,
        minutes: Optional[int] = None,
        days: Optional[int] = None,
        start: Optional[str] = None,
        end: Optional[str] = None,
        use_cache: bool = True,
    ) -> Tuple[List[TelemetryEntry], Optional[Dict[str, Any]], ChannelStatus]:
        """
        Fetch historical feeds for time-series analytics.
        Uses results count or time windows (minutes/days/start/end).
        """
        cache_key = f"hist:{self.channel_id}:{results}:{minutes}:{days}:{start}:{end}"
        if use_cache:
            cached = self._cache_get(cache_key)
            if cached is not None:
                return cached

        url = f"{self.base_url}/channels/{self.channel_id}/feeds.json"
        params: Dict[str, Any] = {}
        if self.read_api_key:
            params["api_key"] = self.read_api_key

        if start:
            params["start"] = start
        if end:
            params["end"] = end

        if days is not None:
            params["days"] = min(days, 30)
        elif minutes is not None:
            params["minutes"] = min(minutes, 8000)
        elif not start and not end:
            params["results"] = min(max(results, 1), 8000)

        now_local = datetime.now().astimezone()

        try:
            response = self._request_with_retry(url, params=params, timeout=max(self.timeout, 12.0))
            if response.status_code in (401, 403) or (response.status_code == 400 and response.text.strip() == "-1"):
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=False,
                    sensor_active=False,
                    error_message="Invalid or missing Read API Key for private channel (-1).",
                    details="ThingSpeak API authentication failed for historical feed.",
                )
                return [], None, status
            elif response.status_code == 429:
                status = ChannelStatus(
                    state="STALE",
                    status_label="STALE",
                    status_color="#F59E0B",
                    api_connected=True,
                    sensor_active=False,
                    error_message="ThingSpeak rate limit exceeded.",
                    details="API rate limit hit during historical query.",
                )
                return [], None, status
            elif response.status_code != 200:
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=False,
                    sensor_active=False,
                    error_message=f"HTTP {response.status_code}: {response.text[:80]}",
                    details=f"API error code {response.status_code}",
                )
                return [], None, status

            payload = response.json()
            channel_meta = payload.get("channel", {})
            feeds_data = payload.get("feeds", [])

            entries: List[TelemetryEntry] = []
            for item in feeds_data:
                entry_dt = self._parse_timestamp(item.get("created_at")) or now_local
                values: Dict[str, Optional[float]] = {}
                for field_key in SENSOR_FIELDS.keys():
                    values[field_key] = self._clean_float(item.get(field_key))

                entries.append(
                    TelemetryEntry(
                        entry_id=item.get("entry_id"),
                        timestamp=entry_dt,
                        values=values,
                        raw_values=item,
                        is_stale=False,
                        is_demo=False,
                        source="thingspeak_historical",
                    )
                )

            # Check status of the latest historical entry
            if entries:
                latest_ts = entries[-1].timestamp
                diff_sec = max(0.0, (now_local - latest_ts).total_seconds())
                is_stale = diff_sec > STALE_DATA_TIMEOUT_SECONDS
                is_offline = diff_sec > OFFLINE_TIMEOUT_SECONDS
                elapsed_disp = format_elapsed_time(diff_sec)

                if is_offline:
                    status = ChannelStatus(
                        state="OFFLINE",
                        status_label="OFFLINE",
                        status_color="#EF4444",
                        api_connected=True,
                        sensor_active=False,
                        last_entry_time=latest_ts,
                        seconds_since_last=diff_sec,
                        time_elapsed_display=elapsed_disp,
                        error_message=f"Sensor inactive for {elapsed_disp}.",
                        details=f"API link active, but sensor connection unavailable (>15m).",
                    )
                elif is_stale:
                    status = ChannelStatus(
                        state="STALE",
                        status_label="STALE",
                        status_color="#F59E0B",
                        api_connected=True,
                        sensor_active=False,
                        last_entry_time=latest_ts,
                        seconds_since_last=diff_sec,
                        time_elapsed_display=elapsed_disp,
                        error_message=f"No new readings in {elapsed_disp} (Stale).",
                        details=f"API link active, sensor delayed (>5m).",
                    )
                else:
                    status = ChannelStatus(
                        state="LIVE",
                        status_label="LIVE",
                        status_color="#10B981",
                        api_connected=True,
                        sensor_active=True,
                        last_entry_time=latest_ts,
                        seconds_since_last=diff_sec,
                        time_elapsed_display=elapsed_disp,
                        details=f"Live sensor telemetry active (last updated {elapsed_disp}).",
                    )
            else:
                status = ChannelStatus(
                    state="OFFLINE",
                    status_label="OFFLINE",
                    status_color="#EF4444",
                    api_connected=True,
                    sensor_active=False,
                    error_message="No feed entries recorded in this window.",
                    details="Channel feed is empty.",
                )

            self.last_success_at = now_local
            self.last_error = None
            result = (entries, channel_meta, status)
            if use_cache:
                self._cache_set(cache_key, result)
            return result

        except Exception as e:
            status = ChannelStatus(
                state="OFFLINE",
                status_label="OFFLINE",
                status_color="#EF4444",
                api_connected=False,
                sensor_active=False,
                error_message=str(e),
                details="Network or parsing error on historical feeds.",
            )
            return [], None, status

    def entries_to_dataframe(
        self,
        entries: List[TelemetryEntry],
        include_mapped_columns: bool = True,
    ) -> pd.DataFrame:
        """
        Convert a list of TelemetryEntry objects into a structured Pandas DataFrame.
        Includes original field1-field7 keys and mapped sensor columns.
        """
        if not entries:
            cols = ["entry_id", "timestamp", "source"] + list(SENSOR_FIELDS.keys())
            if include_mapped_columns:
                cols += list(FIELD_NAME_MAP.values())
            return pd.DataFrame(columns=cols)

        records = [e.to_dict(include_mapped=include_mapped_columns) for e in entries]
        df = pd.DataFrame(records)

        # Standardize types
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
            df = df.sort_values("timestamp").reset_index(drop=True)

        for fid in SENSOR_FIELDS.keys():
            if fid in df.columns:
                df[fid] = pd.to_numeric(df[fid], errors="coerce")

        if include_mapped_columns:
            for mapped_name in FIELD_NAME_MAP.values():
                if mapped_name in df.columns:
                    df[mapped_name] = pd.to_numeric(df[mapped_name], errors="coerce")

        return df

    def fetch_historical_dataframe(
        self,
        results: int = 100,
        minutes: Optional[int] = None,
        days: Optional[int] = None,
        include_mapped_columns: bool = True,
    ) -> Tuple[pd.DataFrame, ChannelStatus]:
        """Fetch historical readings and return directly as a clean Pandas DataFrame."""
        entries, _, status = self.fetch_historical(results=results, minutes=minutes, days=days)
        df = self.entries_to_dataframe(entries, include_mapped_columns=include_mapped_columns)
        return df, status

    def fetch_latest_dataframe(
        self,
        include_mapped_columns: bool = True,
    ) -> Tuple[pd.DataFrame, ChannelStatus]:
        """Fetch latest reading and return as a single-row Pandas DataFrame."""
        entry, status = self.fetch_latest()
        if entry:
            df = self.entries_to_dataframe([entry], include_mapped_columns=include_mapped_columns)
        else:
            df = self.entries_to_dataframe([], include_mapped_columns=include_mapped_columns)
        return df, status

    def fetch_paginated_historical(
        self,
        start: Optional[str] = None,
        end: Optional[str] = None,
        max_batches: int = 10,
        batch_results: int = 8000,
    ) -> Tuple[List[TelemetryEntry], Optional[Dict[str, Any]], ChannelStatus]:
        """
        Paginate backwards across ThingSpeak historical feeds (>8000 rows limit per request).
        Stops when empty or reached start bound or max_batches.
        """
        collected: List[TelemetryEntry] = []
        seen_keys = set()
        cursor_end = end
        last_meta: Optional[Dict[str, Any]] = None
        last_status: Optional[ChannelStatus] = None

        for _ in range(max(1, int(max_batches))):
            entries, meta, status = self.fetch_historical(
                results=batch_results,
                start=start,
                end=cursor_end,
                use_cache=False,
            )
            last_meta = meta or last_meta
            last_status = status
            if not entries:
                break

            batch_added = 0
            for item in entries:
                dedupe_key = (item.entry_id, item.timestamp.isoformat())
                if dedupe_key not in seen_keys:
                    seen_keys.add(dedupe_key)
                    collected.append(item)
                    batch_added += 1

            if batch_added == 0 or len(entries) < min(batch_results, 8000):
                break

            earliest_ts = min(e.timestamp for e in entries)
            cursor_end = (earliest_ts - timedelta(seconds=1)).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        collected.sort(key=lambda e: e.timestamp)
        if last_status is None:
            last_status = ChannelStatus(
                state="OFFLINE",
                status_label="OFFLINE",
                status_color="#EF4444",
                api_connected=False,
                sensor_active=False,
                error_message="No historical batches executed.",
            )
        return collected, last_meta, last_status

    @staticmethod
    def get_field_mapping() -> Dict[str, Dict[str, str]]:
        """Return full mapping information between fields and sensor identities."""
        res: Dict[str, Dict[str, str]] = {}
        for fid, cfg in SENSOR_FIELDS.items():
            res[fid] = {
                "field_id": fid,
                "mapped_name": FIELD_NAME_MAP.get(fid, fid),
                "friendly_name": FRIENDLY_NAME_MAP.get(fid, cfg.get("name", fid)),
                "display_name": cfg.get("name", fid),
                "unit": cfg.get("default_unit", ""),
                "description": cfg.get("description", ""),
            }
        return res
