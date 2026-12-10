"""
Database backup and JSON snapshot export utility for SmartFind AI.
Never exports password hashes or verification codes.
"""
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from config import Config


SAFE_EXPORT_TABLES = [
    "roles",
    "lost_items",
    "found_items",
    "images",
    "potential_matches",
    "ownership_claims",
    "notifications",
    "recovery_records",
    "audit_logs",
    "agent_tasks",
    "support_tickets",
]


def export_safe_backup_dict(conn) -> dict:
    """Create a sanitized JSON backup payload across tables (excluding sensitive secrets)."""
    users = conn.execute(
        "SELECT id, name, email, role, is_verified, is_active, consent_accepted, created_at FROM users ORDER BY id"
    ).fetchall()

    snapshot = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dialect": getattr(conn, "dialect", "sqlite"),
        "tables": {
            "users": [dict(u) for u in users],
        },
    }

    for table in SAFE_EXPORT_TABLES:
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
        snapshot["tables"][table] = [dict(r) for r in rows]

    return snapshot


def write_local_backup_file(conn) -> str:
    """Write a timestamped JSON snapshot (and SQLite .db copy when using SQLite) to backups/."""
    backup_dir = Path(Config.BACKEND_DIR) / "database" / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    json_path = backup_dir / f"smartfind_backup_{ts}.json"
    payload = export_safe_backup_dict(conn)
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if Config.DATABASE_URL.startswith("sqlite:///"):
        db_file = Path(Config.DATABASE_PATH)
        if db_file.exists():
            shutil.copy2(db_file, backup_dir / f"smartfind_{ts}.db")

    return str(json_path)
