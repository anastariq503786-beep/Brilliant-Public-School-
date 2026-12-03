import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.config import BACKUP_DIR, DB_PATH, ensure_directories
from backend.database import get_connection


def log_audit(
    conn: sqlite3.Connection,
    user: Optional[Dict[str, Any]],
    action: str,
    entity: str,
    entity_id: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    """Record an audit trail entry inside the active transaction."""
    conn.execute(
        """
        INSERT INTO audit_logs (user_id, username, action, entity, entity_id, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            user.get("uid") if user else None,
            user.get("username") if user else "system",
            action,
            entity,
            str(entity_id) if entity_id is not None else None,
            details,
        ),
    )


def create_backup(user: Optional[Dict[str, Any]], backup_type: str = "Manual") -> Dict[str, Any]:
    """Create a consistent hot SQLite backup snapshot in the backups directory."""
    ensure_directories()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"bps_backup_{timestamp}.db"
    dest_path = os.path.join(BACKUP_DIR, filename)

    src_conn = sqlite3.connect(DB_PATH, timeout=15.0)
    dst_conn = sqlite3.connect(dest_path)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    size_bytes = os.path.getsize(dest_path)
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO backup_history (filename, size_bytes, backup_type, created_by)
            VALUES (?, ?, ?, ?)
            """,
            (filename, size_bytes, backup_type, user.get("uid") if user else None),
        )
        log_audit(conn, user, "BACKUP_CREATE", "backup", cur.lastrowid, f"Created {filename} ({size_bytes} bytes)")

    return {
        "filename": filename,
        "size_bytes": size_bytes,
        "backup_type": backup_type,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def list_backups() -> List[Dict[str, Any]]:
    """Return available backup files on disk merged with metadata."""
    ensure_directories()
    files = {}
    for fname in os.listdir(BACKUP_DIR):
        if fname.endswith(".db"):
            fpath = os.path.join(BACKUP_DIR, fname)
            stat = os.stat(fpath)
            files[fname] = {
                "filename": fname,
                "size_bytes": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "backup_type": "Snapshot",
                "created_by_name": "System",
            }
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT bh.filename, bh.size_bytes, bh.backup_type, bh.created_at, u.full_name AS created_by_name
            FROM backup_history bh
            LEFT JOIN users u ON u.id = bh.created_by
            ORDER BY bh.created_at DESC
            """
        ).fetchall()
        for r in rows:
            if r["filename"] in files:
                files[r["filename"]]["backup_type"] = r["backup_type"]
                files[r["filename"]]["created_by_name"] = r["created_by_name"] or "System"
                files[r["filename"]]["created_at"] = r["created_at"]
    return sorted(files.values(), key=lambda x: x["created_at"], reverse=True)


def get_backup_path(filename: str) -> str:
    """Safely resolve a backup filename inside BACKUP_DIR."""
    safe_name = os.path.basename(filename)
    if not safe_name.endswith(".db") or safe_name != filename:
        raise ValueError("Invalid backup filename.")
    path = os.path.join(BACKUP_DIR, safe_name)
    if not os.path.exists(path):
        raise FileNotFoundError("Backup file not found.")
    return path


def restore_backup(filename: str, user: Dict[str, Any]) -> Dict[str, Any]:
    """Safely validate and restore the database from a backup file."""
    backup_path = get_backup_path(filename)
    with open(backup_path, "rb") as fh:
        header = fh.read(16)
    if not header.startswith(b"SQLite format 3"):
        raise ValueError("Selected file is not a valid SQLite database.")

    # Auto-save a safety pre-restore snapshot first
    create_backup(user, backup_type="Pre-Restore Safety")

    src_conn = sqlite3.connect(backup_path)
    try:
        tables = {
            r[0]
            for r in src_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if not {"users", "students", "classes"}.issubset(tables):
            raise ValueError("Backup file is missing core school tables.")
        dst_conn = sqlite3.connect(DB_PATH, timeout=15.0)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
    finally:
        src_conn.close()

    with get_connection() as conn:
        log_audit(conn, user, "BACKUP_RESTORE", "backup", filename, f"Restored database from {filename}")
    return {"restored_from": filename}
