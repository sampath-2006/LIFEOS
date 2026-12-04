"""Phase 4 backup & restore integrity drill test (NFR-10, OD-12)."""

import sqlite3
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "infra" / "scripts"))

from backup_restore_drill import run_sqlite_backup_restore_drill  # noqa: E402


def test_backup_restore_drill_preserves_schema_and_user_records(tmp_path: Path) -> None:
    """Verify backup -> restore preserves schema, checksums, and seeded data (NFR-10)."""
    db_file = tmp_path / "source.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    backend_dir = ROOT / "backend"
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    alembic_cfg.cmd_opts = type("CmdOpts", (), {"x": [f"db_url={db_url}"]})()
    command.upgrade(alembic_cfg, "head")

    with sqlite3.connect(db_file) as conn:
        conn.execute(
            """
            INSERT INTO users (
                id, email, password_hash, full_name, timezone,
                quiet_hours_urgent_bypass, is_active, created_at, updated_at
            ) VALUES (
                '00000000-0000-0000-0000-000000000001',
                'drill@example.com', 'hash', 'Drill User', 'UTC',
                1, 1, '2026-12-04T00:00:00Z', '2026-12-04T00:00:00Z'
            )
            """
        )
        conn.commit()

    drill_dir = tmp_path / "drill"
    report = run_sqlite_backup_restore_drill(db_file, drill_dir)

    assert report["backup_hash"] == report["restored_hash"]
    assert report["integrity"] == "ok"
    assert int(report["table_count"]) >= 13

    with sqlite3.connect(drill_dir / "lifeos_restored.db") as restored:
        row = restored.execute("SELECT email FROM users").fetchone()
        assert row == ("drill@example.com",)
