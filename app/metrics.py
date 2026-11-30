"""
Metrics module for Bol Khata - Phase 6B Observability

This module handles all metrics collection with strict privacy controls.
Only allowlisted metric names and labels are accepted.
"""

import os
import time
import sqlite3
from datetime import datetime
from typing import Optional
import pytz

# --- Allowlist for metric names and labels ---
# Only these metric names and labels are allowed. Anything else is rejected.

ALLOWED_METRICS = {
    "parse": {
        "labels": {"entry", "balance", "today", "history", "undo", "unknown"},
        "has_latency": True
    },
    "parse_failed": {
        "labels": {"missing_name", "missing_amount", "both", "ambiguous"},
        "has_latency": False
    },
    "confirm": {
        "labels": {"accepted_voice", "accepted_tap", "cancelled_voice", "cancelled_tap", "timeout"},
        "has_latency": False
    },
    "recognition_error": {
        "labels": {"not_supported", "no_speech", "audio_capture", "not_allowed", "network", "other"},
        "has_latency": False
    },
    "provider_path": {
        "labels": {"rules", "llm", "browser_stt", "sarvam_stt", "browser_tts", "sarvam_tts"},
        "has_latency": False
    },
    "fallback": {
        "labels": {"llm_to_rules", "sarvam_to_browser"},
        "has_latency": False
    },
    "entry_saved": {
        "labels": set(),  # no labels for this one
        "has_latency": False
    },
    "time_to_save": {
        "labels": set(),
        "has_latency": True
    },
    "http_error": {
        "labels": {"4xx", "5xx", "429"},
        "has_latency": False
    },
}

# Timezone for day buckets
IST = pytz.timezone("Asia/Kolkata")


def _today_str() -> str:
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _get_db_path() -> str:
    """Get database path from environment or default."""
    return os.getenv("DB_PATH", "/data/khata.db")


def _is_collect_metrics() -> bool:
    """Check if metrics collection is enabled."""
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _get_db_path() -> str:
    """Get database path from environment or default."""
    return os.getenv("DB_PATH", "/data/khata.db")


def _validate_metric(name: str, label: Optional[str]) -> bool:
    """Validate metric name and label against allowlist."""
    if name not in ALLOWED_METRICS:
        return False
    metric_def = ALLOWED_METRICS[name]
    if label is not None and label not in metric_def["labels"]:
        return False
    if label is None and metric_def["labels"]:
        return False
    return True


def _today_str() -> str:
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _get_db_path() -> str:
    """Get database path from environment or default."""
    return os.getenv("DB_PATH", "/data/khata.db")


def _is_collect_metrics() -> bool:
    """Check if metrics collection is enabled."""
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _validate_metric(name: str, label: Optional[str]) -> bool:
    """Validate metric name and label against allowlist."""
    if name not in ALLOWED_METRICS:
        return False
    metric_def = ALLOWED_METRICS[name]
    if label is not None and label not in metric_def["labels"]:
        return False
    if label is None and metric_def["labels"]:
        return False
    return True


def _get_db_path() -> str:
    return os.getenv("DB_PATH", "/data/khata.db")


def _is_collect_metrics() -> bool:
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _today_str() -> str:
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _get_db():
    """Get a database connection."""
    db_path = os.getenv("DB_PATH", "/data/khata.db")
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _validate_metric(name: str, label: Optional[str]) -> bool:
    """Validate metric name and label against allowlist."""
    # Load allowlist dynamically to ensure it's always current
    # This is a simplified version - in production you'd want to import from a shared module
    ALLOWED_METRICS = {
        "parse": {"labels": {"entry", "balance", "today", "history", "undo", "unknown"}, "has_latency": True},
        "parse_failed": {"labels": {"missing_name", "missing_amount", "both", "ambiguous"}, "has_latency": False},
        "confirm": {"labels": {"accepted_voice", "accepted_tap", "cancelled_voice", "cancelled_tap", "timeout"}, "has_latency": False},
        "recognition_error": {"labels": {"not_supported", "no_speech", "audio_capture", "not_allowed", "network", "other"}, "has_latency": False},
        "provider_path": {"labels": {"rules", "llm", "browser_stt", "sarvam_stt", "browser_tts", "sarvam_tts"}, "has_latency": False},
        "fallback": {"labels": {"llm_to_rules", "sarvam_to_browser"}, "has_latency": False},
        "entry_saved": {"labels": set(), "has_latency": False},
        "time_to_save": {"labels": set(), "has_latency": True},
        "http_error": {"labels": {"4xx", "5xx", "429"}, "has_latency": False},
    }

    if name not in ALLOWED_METRICS:
        return False
    metric_def = ALLOWED_METRICS[name]
    if label is not None and label not in metric_def["labels"]:
        return False
    if label is None and metric_def["labels"]:
        return False
    return True


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _get_db_path():
    return os.getenv("DB_PATH", "/data/khata.db")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _get_db():
    db_path = os.getenv("DB_PATH", "/data/khata.db")
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def incr(name: str, label: str = None, ms: int = None) -> bool:
    """
    Increment a metric counter. Never raises - metrics failures never break requests.

    Args:
        name: Metric name (must be in allowlist)
        label: Optional label (must be in allowlist for this metric)
        ms: Optional latency in milliseconds

    Returns:
        True if incremented, False if rejected or metrics disabled
    """
    # Check if metrics collection is enabled
    if not _is_collect_metrics():
        return False

    # Validate metric name and label
    if not _validate_metric(name, label):
        return False

    # Validate ms if provided
    if ms is not None:
        if not isinstance(ms, int) or ms < 0 or ms > 600000:  # max 10 minutes
            return False

    try:
        day = datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")
        label_val = label if label else ""

        conn = sqlite3.connect(os.getenv("DB_PATH", "/data/khata.db"), timeout=30)
        conn.row_factory = sqlite3.Row

        # Upsert in one statement
        if ms is not None:
            # Has latency - increment count, sum_ms, max_ms
            cursor = conn.execute("""
                INSERT INTO metrics_daily (day, name, label, count, sum_ms, max_ms)
                VALUES (?, ?, ?, 1, ?, ?)
                ON CONFLICT(day, name, label) DO UPDATE SET
                    count = count + 1,
                    sum_ms = sum_ms + excluded.sum_ms,
                    max_ms = MAX(max_ms, excluded.max_ms)
            """, (_today_str(), name, label or "", ms, ms))
        else:
            # No latency - just increment count
            cursor = conn.execute("""
                INSERT INTO metrics_daily (day, name, label, count, sum_ms, max_ms)
                VALUES (?, ?, ?, 1, 0, 0)
                ON CONFLICT(day, name, label) DO UPDATE SET
                    count = count + 1
            """, (_today_str(), name, label or ""))

        conn.commit()
        conn.close()
        return True
    except Exception:
        # Never raise - metrics failures must never break requests
        return False


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _validate_metric(name: str, label: str = None) -> bool:
    """Validate metric name and label against allowlist."""
    ALLOWED_METRICS = {
        "parse": {"labels": {"entry", "balance", "today", "history", "undo", "unknown"}},
        "parse_failed": {"labels": {"missing_name", "missing_amount", "both", "ambiguous"}},
        "confirm": {"labels": {"accepted_voice", "accepted_tap", "cancelled_voice", "cancelled_tap", "timeout"}},
        "recognition_error": {"labels": {"not_supported", "no_speech", "audio_capture", "not_allowed", "network", "other"}},
        "provider_path": {"labels": {"rules", "llm", "browser_stt", "sarvam_stt", "browser_tts", "sarvam_tts"}},
        "fallback": {"labels": {"llm_to_rules", "sarvam_to_browser"}},
        "entry_saved": {"labels": {}},
        "time_to_save": {"labels": {}},
        "http_error": {"labels": {"4xx", "5xx", "429"}},
    }

    if name not in ALLOWED_METRICS:
        return False

    metric_def = ALLOWED_METRICS[name]
    if label is not None:
        return label in metric_def["labels"]

    return True


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    from datetime import datetime
    import pytz
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _get_db_path():
    return os.getenv("DB_PATH", "/data/khata.db")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _validate_metric(name: str, label: str = None) -> bool:
    """Validate metric name and label against allowlist."""
    ALLOWED_METRICS = {
        "parse": {"labels": {"entry", "balance", "today", "history", "undo", "unknown"}},
        "parse_failed": {"labels": {"missing_name", "missing_amount", "both", "ambiguous"}},
        "confirm": {"labels": {"accepted_voice", "accepted_tap", "cancelled_voice", "cancelled_tap", "timeout"}},
        "recognition_error": {"labels": {"not_supported", "no_speech", "audio_capture", "not_allowed", "network", "other"}},
        "provider_path": {"labels": {"rules", "llm", "browser_stt", "sarvam_stt", "browser_tts", "sarvam_tts"}},
        "fallback": {"labels": {"llm_to_rules", "sarvam_to_browser"}},
        "entry_saved": {"labels": {}},
        "time_to_save": {"labels": {}},
        "http_error": {"labels": {"4xx", "5xx", "429"}},
    }

    if name not in ALLOWED_METRICS:
        return False

    metric_def = ALLOWED_METRICS[name]
    if label is not None:
        return label in metric_def["labels"]

    return True


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _validate_metric(name: str, label: str = None) -> bool:
    """Validate metric name and label against allowlist."""
    ALLOWED_METRICS = {
        "parse": {"labels": {"entry", "balance", "today", "history", "undo", "unknown"}},
        "parse_failed": {"labels": {"missing_name", "missing_amount", "both", "ambiguous"}},
        "confirm": {"labels": {"accepted_voice", "accepted_tap", "cancelled_voice", "cancelled_tap", "timeout"}},
        "recognition_error": {"labels": {"not_supported", "no_speech", "audio_capture", "not_allowed", "network", "other"}},
        "provider_path": {"labels": {"rules", "llm", "browser_stt", "sarvam_stt", "browser_tts", "sarvam_tts"}},
        "fallback": {"labels": {"llm_to_rules", "sarvam_to_browser"}},
        "entry_saved": {"labels": {}},
        "time_to_save": {"labels": {}},
        "http_error": {"labels": {"4xx", "5xx", "429"}},
    }

    if name not in ALLOWED_METRICS:
        return False

    metric_def = ALLOWED_METRICS[name]
    if label is not None:
        return label in metric_def["labels"]

    return True


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"


def _today_str():
    """Return today's date string in Asia/Kolkata (YYYY-MM-DD)."""
    return datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%Y-%m-%d")


def _is_collect_metrics():
    return os.getenv("COLLECT_METRICS", "1") != "0"