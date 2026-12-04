"""Backup, integrity checksum, and restore verification drill helper (NFR-10, OD-12)."""

import hashlib
import shutil
import sqlite3
from pathlib import Path


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest for backup integrity verification."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_sqlite_backup_restore_drill(source_db: Path, backup_dir: Path) -> dict[str, str | int]:
    """Perform a consistent backup, checksum verification, and restore integrity drill."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_file = backup_dir / "lifeos_backup.db"
    restored_file = backup_dir / "lifeos_restored.db"

    with sqlite3.connect(source_db) as src_conn, sqlite3.connect(backup_file) as bkp_conn:
        src_conn.backup(bkp_conn)

    backup_hash = sha256_file(backup_file)
    shutil.copy2(backup_file, restored_file)
    restored_hash = sha256_file(restored_file)

    with sqlite3.connect(restored_file) as restored_conn:
        integrity = restored_conn.execute("PRAGMA integrity_check;").fetchone()[0]
        tables = restored_conn.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table';"
        ).fetchone()[0]

    return {
        "backup_hash": backup_hash,
        "restored_hash": restored_hash,
        "integrity": str(integrity),
        "table_count": int(tables),
    }
