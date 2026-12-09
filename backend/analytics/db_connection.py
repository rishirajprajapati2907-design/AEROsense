"""
AEROsense Database Connection Manager
Provides robust SQLite connection management, transaction contexts,
parameterized execution, WAL journaling, and thread safety.
"""

import os
import sqlite3
import logging
import threading
from contextlib import contextmanager
from typing import Generator, Optional, Set

logger = logging.getLogger(__name__)

# Default persistent database location under data/
DEFAULT_DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
DEFAULT_DB_PATH = os.path.join(DEFAULT_DB_DIR, "aerosense.db")

_WAL_LOCK = threading.Lock()
_WAL_INITIALIZED_PATHS: Set[str] = set()


class DatabaseConnectionManager:
    """Manages SQLite connections and transactional lifecycles."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.environ.get("AEROSENSE_DB_PATH", DEFAULT_DB_PATH)
        self._ensure_directory()

    def _ensure_directory(self):
        """Ensure parent directory exists for file-based SQLite databases."""
        if self.db_path != ":memory:" and not self.db_path.startswith("file:"):
            parent_dir = os.path.dirname(os.path.abspath(self.db_path))
            if parent_dir and not os.path.exists(parent_dir):
                os.makedirs(parent_dir, exist_ok=True)

    def create_connection(self) -> sqlite3.Connection:
        """Create a new SQLite connection with configured PRAGMAs."""
        conn = sqlite3.connect(
            self.db_path,
            timeout=20.0,
            check_same_thread=False,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        conn.row_factory = sqlite3.Row

        # Fast per-connection session pragmas (no write transaction wrapper needed)
        conn.execute("PRAGMA foreign_keys = ON;")
        if self.db_path != ":memory:":
            conn.execute("PRAGMA busy_timeout = 5000;")
            norm_path = os.path.abspath(self.db_path) if not self.db_path.startswith("file:") else self.db_path
            with _WAL_LOCK:
                if norm_path not in _WAL_INITIALIZED_PATHS:
                    conn.execute("PRAGMA journal_mode = WAL;")
                    conn.execute("PRAGMA synchronous = NORMAL;")
                    _WAL_INITIALIZED_PATHS.add(norm_path)
            # synchronous=NORMAL is per-connection in SQLite; set cleanly without WAL header probe
            conn.execute("PRAGMA synchronous = NORMAL;")

        return conn

    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager yielding an active SQLite connection."""
        conn = self.create_connection()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        """
        Transactional context manager.
        Automatically commits on successful completion, rolls back on error.
        """
        conn = self.create_connection()
        try:
            conn.execute("BEGIN;")
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Transaction rolled back due to error: {e}")
            raise
        finally:
            conn.close()


# Global default connection manager instance
default_db_manager = DatabaseConnectionManager()


def get_db_connection(db_path: Optional[str] = None) -> Generator[sqlite3.Connection, None, None]:
    """Helper context manager yielding a database connection."""
    mgr = DatabaseConnectionManager(db_path) if db_path else default_db_manager
    return mgr.get_connection()


def get_db_transaction(db_path: Optional[str] = None) -> Generator[sqlite3.Connection, None, None]:
    """Helper context manager yielding a transactional database connection."""
    mgr = DatabaseConnectionManager(db_path) if db_path else default_db_manager
    return mgr.transaction()
