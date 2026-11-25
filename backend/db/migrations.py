import os
import sqlite3

def apply_database_migrations(db_path: str):
    """Applies schema migrations tracking version with PRAGMA user_version."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("PRAGMA user_version;")
    row = cursor.fetchone()
    current_version = row[0] if row else 0

    if current_version < 1:
        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                created_at REAL,
                window_title TEXT,
                selected_text TEXT,
                classification TEXT,
                mode TEXT,
                plan TEXT,
                full_explanation TEXT,
                search_queries TEXT,
                is_favorite INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                sender TEXT,
                content TEXT,
                timestamp REAL,
                FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );
            PRAGMA user_version = 1;
        """)

    if current_version < 2:
        try:
            cursor.execute("ALTER TABLE sessions ADD COLUMN metadata JSON;")
        except Exception:
            pass
        cursor.execute("PRAGMA user_version = 2;")

    conn.commit()
    conn.close()
