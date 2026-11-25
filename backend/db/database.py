"""SQLite storage for Glance research history and conversations."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from config import CONFIG_DIR
from db.embeddings import get_embedding, serialize_f32
from db.migrations import apply_database_migrations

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
        try:
            apply_database_migrations(str(DB_PATH))
        except Exception as e:
            print(f"[Glance Database Migration Warning]: {e}")
        self._init_schema()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB_PATH, timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA busy_timeout=30000")
        except Exception:
            pass
        try:
            import sqlite_vec
            conn.enable_load_extension(True)
            sqlite_vec.load(conn)
            conn.enable_load_extension(False)
        except Exception:
            pass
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
            try:
                conn.execute("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS vec_sessions USING vec0(
                        session_id TEXT PRIMARY KEY,
                        embedding float[384]
                    )
                """)
            except Exception:
                pass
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
        """Inserts or updates a research session and stores vector embedding."""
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
            # Store dense vector embedding in vec_sessions table
            try:
                search_text = f"{window_title} {selected_text} {classification} {full_explanation[:300]}"
                emb_bytes = serialize_f32(get_embedding(search_text))
                conn.execute("DELETE FROM vec_sessions WHERE session_id = ?", (session_id,))
                conn.execute("""
                    INSERT INTO vec_sessions (session_id, embedding)
                    VALUES (?, ?)
                """, (session_id, emb_bytes))
            except Exception:
                pass
            conn.commit()

    def add_message(self, session_id: str, sender: str, content: str) -> None:
        """Appends a message to session chat history."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO messages (session_id, sender, content, timestamp)
                VALUES (?, ?, ?, ?)
            """, (session_id, sender, content, time.time()))
            conn.commit()

    def search_semantic(self, query: str = "", limit: int = 30) -> List[Dict[str, Any]]:
        """Performs vector similarity search using sqlite-vec, falling back gracefully to text search."""
        clean_q = query.strip()
        if not clean_q:
            return self.get_recent_sessions(limit=limit)

        try:
            emb_bytes = serialize_f32(get_embedding(clean_q))
            with self._get_connection() as conn:
                rows = conn.execute("""
                    SELECT s.*, s.id AS session_id, v.distance
                    FROM vec_sessions v
                    JOIN sessions s ON s.id = v.session_id
                    WHERE v.embedding MATCH ? AND k = ?
                    ORDER BY v.distance ASC
                """, (emb_bytes, limit)).fetchall()
                if rows:
                    return [dict(r) for r in rows]
        except Exception:
            pass

        return self.get_sessions(query=clean_q, limit=limit)

    def get_recent_sessions(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Retrieves most recent sessions."""
        return self.get_sessions(query="", limit=limit)

    def get_sessions(self, query: str = "", limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves recent sessions, optionally filtered by search text."""
        with self._get_connection() as conn:
            if query:
                cursor = conn.execute("""
                    SELECT *, id AS session_id FROM sessions
                    WHERE selected_text LIKE ? OR full_explanation LIKE ? OR window_title LIKE ?
                    ORDER BY created_at DESC LIMIT ?
                """, (f"%{query}%", f"%{query}%", f"%{query}%", limit))
            else:
                cursor = conn.execute("""
                    SELECT *, id AS session_id FROM sessions
                    ORDER BY created_at DESC LIMIT ?
                """, (limit,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single session and its messages."""
        with self._get_connection() as conn:
            row = conn.execute("SELECT *, id AS session_id FROM sessions WHERE id = ?", (session_id,)).fetchone()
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
            try:
                conn.execute("DELETE FROM vec_sessions WHERE session_id = ?", (session_id,))
            except Exception:
                pass
            conn.commit()

    def clear_all_sessions(self) -> int:
        """Deletes all stored sessions, messages, and vector embeddings."""
        with self._get_connection() as conn:
            cur = conn.execute("SELECT COUNT(*) FROM sessions")
            count = cur.fetchone()[0] if cur else 0
            conn.execute("DELETE FROM messages")
            conn.execute("DELETE FROM sessions")
            try:
                conn.execute("DELETE FROM vec_sessions")
            except Exception:
                pass
            conn.commit()
            return int(count)


def get_database() -> GlanceDatabase:
    return GlanceDatabase()
