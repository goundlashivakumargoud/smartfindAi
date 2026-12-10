"""
Dual-dialect SQLAlchemy database manager for SmartFind AI.
Supports PostgreSQL in production (via DATABASE_URL) and SQLite locally,
providing both ORM sessions (get_db_session) and backward-compatible
SQL execution (get_db_connection) with safe transaction management.
"""
import json
import re
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from config import Config
from .models import Base, Role


def _build_engine():
    db_url = Config.DATABASE_URL
    if db_url.startswith("sqlite:///"):
        db_file = Path(db_url.replace("sqlite:///", "", 1))
        db_file.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(db_url, connect_args={"check_same_thread": False}, future=True)
    return create_engine(db_url, pool_pre_ping=True, future=True)


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db_session():
    """Return a SQLAlchemy ORM Session."""
    return SessionLocal()


class _RowDict(dict):
    """Dict subclass supporting both mapping access row['col'] and sqlite3.Row-like keys()."""
    pass


class _ResultCursor:
    """Adapter mimicking sqlite3.Cursor fetchone/fetchall/lastrowid over SQLAlchemy results."""

    def __init__(self, rows=None, lastrowid=None):
        self._rows = rows or []
        self.lastrowid = lastrowid

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows


class DualDialectConnection:
    """
    SQLAlchemy-backed connection adapter supporting SQLite and PostgreSQL.
    Translates '?' positional parameters and SQLite's datetime('now') to
    dialect-safe named parameters and CURRENT_TIMESTAMP.
    """

    def __init__(self):
        self._conn = engine.connect()
        self._tx = self._conn.begin()
        self.dialect = engine.dialect.name  # 'sqlite' or 'postgresql'

    def _translate_sql(self, sql: str, params):
        # Replace datetime('now') with standard SQL CURRENT_TIMESTAMP
        cleaned = re.sub(r"datetime\(['\"]now['\"]\)", "CURRENT_TIMESTAMP", sql, flags=re.IGNORECASE)
        if not params:
            return cleaned, {}

        # Convert positional ? placeholders into :p0, :p1, ...
        idx = 0
        out = []
        in_single_quote = False
        for ch in cleaned:
            if ch == "'":
                in_single_quote = not in_single_quote
                out.append(ch)
            elif ch == "?" and not in_single_quote:
                out.append(f":p{idx}")
                idx += 1
            else:
                out.append(ch)
        param_dict = {f"p{i}": val for i, val in enumerate(params)}
        return "".join(out), param_dict

    def execute(self, sql: str, params=()):
        if not self._tx or not self._tx.is_active:
            self._tx = self._conn.begin()

        translated, param_dict = self._translate_sql(sql, params)
        stripped = translated.strip()
        is_insert = stripped.upper().startswith("INSERT ")

        if is_insert and self.dialect == "postgresql" and "RETURNING" not in stripped.upper():
            # Append RETURNING id only if table has id column (all our tables do)
            translated = translated.rstrip().rstrip(";") + " RETURNING id"

        result = self._conn.execute(text(translated), param_dict)

        lastrowid = None
        if is_insert:
            if self.dialect == "postgresql":
                try:
                    lastrowid = result.scalar()
                except Exception:
                    lastrowid = None
            else:
                lastrowid = getattr(result, "lastrowid", None)
            return _ResultCursor([], lastrowid=lastrowid)

        if result.returns_rows:
            rows = [_RowDict(row._mapping) for row in result.fetchall()]
            return _ResultCursor(rows)
        return _ResultCursor([])

    def executemany(self, sql: str, seq_of_params):
        for params in seq_of_params:
            self.execute(sql, params)

    def commit(self):
        if self._tx and self._tx.is_active:
            self._tx.commit()
        self._tx = self._conn.begin()

    def rollback(self):
        if self._tx and self._tx.is_active:
            self._tx.rollback()
        self._tx = self._conn.begin()

    def close(self):
        try:
            if self._tx and self._tx.is_active:
                self._tx.rollback()
        finally:
            self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.rollback()
        else:
            self.commit()
        self.close()


def get_db_connection():
    """Return a dual-dialect connection (PostgreSQL or SQLite)."""
    return DualDialectConnection()


def _ensure_sqlite_column(conn, table: str, column: str, definition: str):
    if engine.dialect.name != "sqlite":
        return
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    existing = {r["name"] for r in rows}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition};")


def _seed_default_roles(session):
    default_roles = [
        ("student", "Standard student user", ["report:create", "claim:create", "chat:use"]),
        ("staff", "Campus desk staff", ["claim:review", "recovery:verify_qr", "match:review"]),
        ("admin", "System administrator", ["*"]),
    ]
    for name, desc, perms in default_roles:
        existing = session.query(Role).filter_by(name=name).first()
        if not existing:
            session.add(Role(name=name, description=desc, permissions_json=json.dumps(perms)))
    session.commit()


def init_db():
    """Create all ORM tables, run safe SQLite migrations, and seed RBAC roles."""
    if engine.dialect.name == "sqlite":
        with engine.begin() as raw_conn:
            raw_conn.execute(text("PRAGMA foreign_keys = ON;"))

    Base.metadata.create_all(bind=engine)

    if engine.dialect.name == "sqlite":
        conn = get_db_connection()
        try:
            _ensure_sqlite_column(conn, "users", "role_id", "INTEGER")
            _ensure_sqlite_column(conn, "users", "is_verified", "INTEGER NOT NULL DEFAULT 0")
            _ensure_sqlite_column(conn, "users", "is_active", "INTEGER NOT NULL DEFAULT 1")
            _ensure_sqlite_column(conn, "users", "consent_accepted", "INTEGER NOT NULL DEFAULT 1")
            _ensure_sqlite_column(conn, "users", "verification_code", "TEXT DEFAULT ''")
            _ensure_sqlite_column(conn, "users", "verification_sent_at", "TEXT DEFAULT ''")

            _ensure_sqlite_column(conn, "lost_items", "location_id", "TEXT DEFAULT ''")
            _ensure_sqlite_column(conn, "lost_items", "trust_score", "REAL NOT NULL DEFAULT 100.0")
            _ensure_sqlite_column(conn, "lost_items", "is_suspicious", "INTEGER NOT NULL DEFAULT 0")
            _ensure_sqlite_column(conn, "lost_items", "spam_flags_json", "TEXT DEFAULT '[]'")

            _ensure_sqlite_column(conn, "found_items", "location_id", "TEXT DEFAULT ''")
            _ensure_sqlite_column(conn, "found_items", "trust_score", "REAL NOT NULL DEFAULT 100.0")
            _ensure_sqlite_column(conn, "found_items", "is_suspicious", "INTEGER NOT NULL DEFAULT 0")
            _ensure_sqlite_column(conn, "found_items", "spam_flags_json", "TEXT DEFAULT '[]'")

            _ensure_sqlite_column(conn, "potential_matches", "location_score", "REAL NOT NULL DEFAULT 0.0")
            _ensure_sqlite_column(conn, "potential_matches", "time_score", "REAL NOT NULL DEFAULT 0.0")
            _ensure_sqlite_column(conn, "potential_matches", "reviewed_by", "INTEGER")
            _ensure_sqlite_column(conn, "potential_matches", "admin_review_note", "TEXT DEFAULT ''")

            _ensure_sqlite_column(conn, "recovery_records", "recovery_code", "TEXT DEFAULT ''")
            conn.commit()
        finally:
            conn.close()

    session = get_db_session()
    try:
        _seed_default_roles(session)
    finally:
        session.close()
