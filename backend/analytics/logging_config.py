"""
AEROsense Structured Logging Configuration
Produces structured log lines with timestamp, level, logger, and redacted credentials/API keys.
"""

import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

_SECRET_PATTERN = re.compile(
    r"(authorization\s*[:=]\s*(?:bearer|basic)\s+|(?:api_key|apikey|token|password|secret|authorization|bearer)[=:\s'\"]+)([^\s&,'\"]+)",
    re.IGNORECASE,
)


def redact_sensitive_text(text: str) -> str:
    """Redact API keys, secrets, tokens, and passwords from log strings."""
    if not text:
        return text
    return _SECRET_PATTERN.sub(r"\1[REDACTED]", str(text))


class RedactingJsonFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON with credential redaction."""

    def format(self, record: logging.LogRecord) -> str:
        msg = redact_sensitive_text(record.getMessage())
        payload: Dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": msg,
        }
        if record.exc_info:
            payload["exc"] = redact_sensitive_text(self.formatException(record.exc_info))
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            for k, v in record.extra_fields.items():
                payload[k] = redact_sensitive_text(str(v)) if isinstance(v, str) else v
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: Optional[str] = None) -> None:
    """Initialize root logger once with structured redacting formatting."""
    log_level_name = (level or os.environ.get("AEROSENSE_LOG_LEVEL", "INFO")).upper()
    log_level = getattr(logging, log_level_name, logging.INFO)

    root = logging.getLogger()
    if getattr(root, "_aerosense_configured", False):
        root.setLevel(log_level)
        return

    handler = logging.StreamHandler()
    handler.setFormatter(RedactingJsonFormatter())
    root.handlers = [handler]
    root.setLevel(log_level)
    root._aerosense_configured = True
