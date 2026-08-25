"""SQLite storage for Glance research history and conversations."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from glance.config import CONFIG_DIR

DB_PATH = CONFIG_DIR / "glance_history.db"


class GlanceDatabase:
    """Manages session logs, research artifacts, and conversation history."""

    _instance: Optional[GlanceDatabase] = None

    def __new__(cls) -> GlanceDatabase:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._get_connection() as conn:
            conn.execute("""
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
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    sender TEXT,
                    content TEXT,
                    timestamp REAL,
                    FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
                )
            """)
            conn.commit()

    def save_session(
        self,
        session_id: str,
        window_title: str,
        selected_text: str,
        classification: str,
        mode: str,
        plan: str,
        full_explanation: str,
        search_queries: Optional[List[str]] = None,
    ) -> None:
        """Inserts or updates a research session."""
        queries_json = json.dumps(search_queries or [])
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO sessions (
                    id, created_at, window_title, selected_text, classification,
                    mode, plan, full_explanation, search_queries, is_favorite
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                ON CONFLICT(id) DO UPDATE SET
                    classification=excluded.classification,
                    mode=excluded.mode,
                    plan=excluded.plan,
                    full_explanation=excluded.full_explanation,
                    search_queries=excluded.search_queries
            """, (
                session_id,
                time.time(),
                window_title,
                selected_text,
                classification,
                mode,
                plan,
                full_explanation,
                queries_json
            ))
            conn.commit()

    def add_message(self, session_id: str, sender: str, content: str) -> None:
        """Appends a message to session chat history."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO messages (session_id, sender, content, timestamp)
                VALUES (?, ?, ?, ?)
            """, (session_id, sender, content, time.time()))
            conn.commit()

    def get_sessions(self, query: str = "", limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves recent sessions, optionally filtered by search text."""
        with self._get_connection() as conn:
            if query:
                cursor = conn.execute("""
                    SELECT * FROM sessions
                    WHERE selected_text LIKE ? OR full_explanation LIKE ? OR window_title LIKE ?
                    ORDER BY created_at DESC LIMIT ?
                """, (f"%{query}%", f"%{query}%", f"%{query}%", limit))
            else:
                cursor = conn.execute("""
                    SELECT * FROM sessions
                    ORDER BY created_at DESC LIMIT ?
                """, (limit,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single session and its messages."""
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                return None
            session_data = dict(row)
            msg_rows = conn.execute(
                "SELECT sender, content, timestamp FROM messages WHERE session_id = ? ORDER BY timestamp ASC",
                (session_id,)
            ).fetchall()
            session_data["messages"] = [dict(m) for m in msg_rows]
            return session_data

    def toggle_favorite(self, session_id: str) -> bool:
        """Toggles the favorite state of a session."""
        with self._get_connection() as conn:
            row = conn.execute("SELECT is_favorite FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if row:
                new_state = 0 if row["is_favorite"] else 1
                conn.execute("UPDATE sessions SET is_favorite = ? WHERE id = ?", (new_state, session_id))
                conn.commit()
                return bool(new_state)
            return False

    def delete_session(self, session_id: str) -> None:
        """Deletes a session and its associated messages."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()


def get_database() -> GlanceDatabase:
    return GlanceDatabase()
