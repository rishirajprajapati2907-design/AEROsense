"""
AEROsense - Database Backup and Recovery Service
=================================================
Provides online, consistent SQLite database snapshots, integrity verification,
and disaster recovery procedures without locking active application readers.
"""

import os
import shutil
import sqlite3
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)


class DatabaseBackupService:
    """Manages online snapshots and recovery for AEROsense SQLite database."""

    def __init__(self, db_path: str = "data/aerosense.db", backup_dir: str = "data/backups"):
        self.db_path = db_path
        self.backup_dir = backup_dir
        os.makedirs(self.backup_dir, exist_ok=True)

    def create_backup(self, label: Optional[str] = None) -> Dict[str, Any]:
        """
        Creates an online, atomic snapshot using SQLite's native backup API.
        
        Args:
            label: Optional tag for the backup filename (e.g. 'pre_migration').
            
        Returns:
            Dictionary containing backup path, timestamp, size_bytes, and status.
        """
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Source database file not found at: {self.db_path}")

        timestamp_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        suffix = f"_{label}" if label else ""
        backup_filename = f"aerosense_backup_{timestamp_str}{suffix}.db"
        backup_filepath = os.path.join(self.backup_dir, backup_filename)

        try:
            # Native SQLite online backup safely copies pages while active
            src_conn = sqlite3.connect(self.db_path)
            dst_conn = sqlite3.connect(backup_filepath)
            with dst_conn:
                src_conn.backup(dst_conn, pages=100)
            dst_conn.close()
            src_conn.close()

            # Verify integrity of the created snapshot
            integrity_result = self.verify_integrity(backup_filepath)
            file_size = os.path.getsize(backup_filepath)

            logger.info("Created valid database backup: %s (%d bytes)", backup_filepath, file_size)
            return {
                "status": "SUCCESS",
                "backup_path": backup_filepath,
                "backup_filename": backup_filename,
                "created_at_utc": timestamp_str,
                "size_bytes": file_size,
                "integrity": integrity_result,
            }
        except Exception as e:
            logger.error("Failed to create database backup: %s", e)
            if os.path.exists(backup_filepath):
                try:
                    os.remove(backup_filepath)
                except OSError:
                    pass
            return {
                "status": "ERROR",
                "error": str(e),
                "backup_path": None,
            }

    def verify_integrity(self, target_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Runs PRAGMA integrity_check and quick count summaries on the target database.
        """
        path = target_path or self.db_path
        if not os.path.exists(path):
            return {"healthy": False, "error": "File does not exist"}

        try:
            conn = sqlite3.connect(path)
            cursor = conn.cursor()
            cursor.execute("PRAGMA integrity_check;")
            check_rows = cursor.fetchall()
            status = check_rows[0][0] if check_rows else "Unknown"

            counts = {}
            for table in ("sensor_readings", "anomaly_logs", "prediction_logs", "devices", "notifications"):
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table};")
                    counts[table] = cursor.fetchone()[0]
                except sqlite3.OperationalError:
                    counts[table] = 0

            conn.close()
            return {
                "healthy": (status == "ok"),
                "pragma_status": status,
                "table_counts": counts,
            }
        except Exception as e:
            return {"healthy": False, "error": str(e)}

    def restore_backup(self, backup_filepath: str) -> Dict[str, Any]:
        """
        Restores a verified backup into the active database location.
        Creates a fallback snapshot of current database before restoring.
        """
        if not os.path.exists(backup_filepath):
            raise FileNotFoundError(f"Backup file not found: {backup_filepath}")

        # Check backup file integrity prior to restoring
        backup_check = self.verify_integrity(backup_filepath)
        if not backup_check.get("healthy"):
            return {
                "status": "ABORTED",
                "reason": f"Corrupt backup file: {backup_check.get('pragma_status', backup_check.get('error'))}",
            }

        # Create temporary safety copy of active db if it exists
        safety_path = None
        if os.path.exists(self.db_path):
            safety_path = f"{self.db_path}.safety_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(self.db_path, safety_path)

        try:
            shutil.copy2(backup_filepath, self.db_path)
            logger.info("Successfully restored database from %s", backup_filepath)
            return {
                "status": "RESTORED",
                "source": backup_filepath,
                "safety_copy": safety_path,
                "table_counts": backup_check.get("table_counts", {}),
            }
        except Exception as e:
            logger.error("Failed restoring database: %s", e)
            if safety_path and os.path.exists(safety_path):
                shutil.copy2(safety_path, self.db_path)
            return {"status": "ERROR", "error": str(e)}

    def list_backups(self) -> List[Dict[str, Any]]:
        """Returns sorted list of available backups with timestamps and sizes."""
        if not os.path.exists(self.backup_dir):
            return []
        
        backups = []
        for fname in sorted(os.listdir(self.backup_dir), reverse=True):
            if fname.endswith(".db"):
                fpath = os.path.join(self.backup_dir, fname)
                try:
                    stat = os.stat(fpath)
                    backups.append({
                        "filename": fname,
                        "filepath": fpath,
                        "size_bytes": stat.st_size,
                        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    })
                except OSError:
                    continue
        return backups
