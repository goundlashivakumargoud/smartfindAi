"""
SQLite database connection and schema initialization for SmartFind AI.
Creates all required tables: Users, Lost Items, Found Items, Potential Matches,
Ownership Claims, Notifications, and Recovery Records.
"""
import sqlite3
from pathlib import Path
from config import Config


def get_db_connection():
    """Return a SQLite connection configured with row dict access and foreign keys."""
    db_path = Path(Config.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Create database tables and indexes if they do not already exist."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()

        # 1. Users table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )

        # 2. Lost Items table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS lost_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                item_name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                image_path TEXT DEFAULT '',
                visual_features_json TEXT DEFAULT '{}',
                lost_date TEXT NOT NULL,
                lost_location TEXT NOT NULL,
                contact_email TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'matched', 'recovered', 'removed')),
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
            );
            """
        )

        # 3. Found Items table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS found_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                item_name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                image_path TEXT DEFAULT '',
                visual_features_json TEXT DEFAULT '{}',
                found_date TEXT NOT NULL,
                found_location TEXT NOT NULL,
                finder_contact TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'matched', 'recovered', 'removed')),
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
            );
            """
        )

        # 4. Potential Matches table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS potential_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lost_item_id INTEGER NOT NULL,
                found_item_id INTEGER NOT NULL,
                confidence_score REAL NOT NULL,
                image_score REAL NOT NULL DEFAULT 0.0,
                text_score REAL NOT NULL DEFAULT 0.0,
                location_time_score REAL NOT NULL DEFAULT 0.0,
                reasons_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'claimed', 'dismissed', 'verified')),
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE (lost_item_id, found_item_id),
                FOREIGN KEY (lost_item_id) REFERENCES lost_items (id) ON DELETE CASCADE,
                FOREIGN KEY (found_item_id) REFERENCES found_items (id) ON DELETE CASCADE
            );
            """
        )

        # 5. Ownership Claims table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS ownership_claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_id INTEGER NOT NULL,
                lost_item_id INTEGER NOT NULL,
                found_item_id INTEGER NOT NULL,
                claimant_user_id INTEGER NOT NULL,
                questions_json TEXT NOT NULL DEFAULT '[]',
                answers_json TEXT NOT NULL DEFAULT '[]',
                ai_review_notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
                reviewed_by INTEGER,
                reviewed_at TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (match_id) REFERENCES potential_matches (id) ON DELETE CASCADE,
                FOREIGN KEY (lost_item_id) REFERENCES lost_items (id) ON DELETE CASCADE,
                FOREIGN KEY (found_item_id) REFERENCES found_items (id) ON DELETE CASCADE,
                FOREIGN KEY (claimant_user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (reviewed_by) REFERENCES users (id) ON DELETE SET NULL
            );
            """
        )

        # 6. Notifications table (user_id NULL means campus-wide announcement)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                match_id INTEGER,
                claim_id INTEGER,
                type TEXT NOT NULL DEFAULT 'match' CHECK (type IN ('match', 'claim', 'recovery', 'announcement')),
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (match_id) REFERENCES potential_matches (id) ON DELETE SET NULL,
                FOREIGN KEY (claim_id) REFERENCES ownership_claims (id) ON DELETE SET NULL
            );
            """
        )

        # 7. Recovery Records table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS recovery_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                claim_id INTEGER NOT NULL UNIQUE,
                lost_item_id INTEGER NOT NULL,
                found_item_id INTEGER NOT NULL,
                claimant_user_id INTEGER NOT NULL,
                finder_user_id INTEGER,
                status TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'handed_over', 'completed')),
                handover_notes TEXT DEFAULT '',
                completed_at TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (claim_id) REFERENCES ownership_claims (id) ON DELETE CASCADE,
                FOREIGN KEY (lost_item_id) REFERENCES lost_items (id) ON DELETE CASCADE,
                FOREIGN KEY (found_item_id) REFERENCES found_items (id) ON DELETE CASCADE,
                FOREIGN KEY (claimant_user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (finder_user_id) REFERENCES users (id) ON DELETE SET NULL
            );
            """
        )

        # Helpful indexes for search and filtering
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_lost_status ON lost_items (status);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_found_status ON found_items (status);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_matches_score ON potential_matches (confidence_score DESC);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications (user_id, is_read);")

        conn.commit()
    finally:
        conn.close()
