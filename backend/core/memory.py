"""SQLite persistence for ORVION sessions, messages, long-term memory, and action logs."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.core.config import DATA_DIR

DB_PATH = DATA_DIR / "orvion_memory.db"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    """Thread-safe SQLite store for ORVION state."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_traces TEXT DEFAULT '[]',
                    phase_summary TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS action_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tool_name TEXT NOT NULL,
                    arguments TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_ms INTEGER DEFAULT 0,
                    output_preview TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            count = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            if count == 0:
                now = _utc_now()
                conn.execute(
                    "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    ("default", "Primary Command Session", now, now),
                )

    # --- Sessions ---
    def ensure_session(self, session_id: str, title: str = "Command Session") -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if row:
                return dict(row)
            now = _utc_now()
            conn.execute(
                "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (session_id, title, now, now),
            )
            return {"id": session_id, "title": title, "created_at": now, "updated_at": now}

    def create_session(self, title: str = "New Command Session") -> dict[str, Any]:
        sid = f"sess_{uuid.uuid4().hex[:10]}"
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (sid, title.strip() or "New Command Session", now, now),
            )
        return {"id": sid, "title": title.strip() or "New Command Session", "created_at": now, "updated_at": now}

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.*, COUNT(m.id) AS message_count
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_session(self, session_id: str) -> bool:
        if session_id == "default":
            with self._connect() as conn:
                conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            return True
        with self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    def update_session_title_if_default(self, session_id: str, prompt_text: str) -> None:
        snippet = " ".join(prompt_text.strip().split())[:44]
        if not snippet:
            return
        with self._connect() as conn:
            row = conn.execute("SELECT title FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if row and row["title"] in {"New Command Session", "Command Session"}:
                conn.execute(
                    "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
                    (snippet, _utc_now(), session_id),
                )

    # --- Messages ---
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_traces: list[dict[str, Any]] | None = None,
        phase_summary: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.ensure_session(session_id)
        msg_id = f"msg_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        traces_json = json.dumps(tool_traces or [])
        phase_json = json.dumps(phase_summary or {})
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (id, session_id, role, content, tool_traces, phase_summary, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (msg_id, session_id, role, content, traces_json, phase_json, now),
            )
            conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
        return {
            "id": msg_id,
            "session_id": session_id,
            "role": role,
            "content": content,
            "tool_traces": tool_traces or [],
            "phase_summary": phase_summary or {},
            "created_at": now,
        }

    def get_messages(self, session_id: str, limit: int = 80) -> list[dict[str, Any]]:
        self.ensure_session(session_id)
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM messages
                WHERE session_id = ?
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            try:
                item["tool_traces"] = json.loads(item.get("tool_traces") or "[]")
            except Exception:
                item["tool_traces"] = []
            try:
                item["phase_summary"] = json.loads(item.get("phase_summary") or "{}")
            except Exception:
                item["phase_summary"] = {}
            results.append(item)
        return results

    # --- Long-term memories ---
    def add_memory(self, content: str, category: str = "general") -> dict[str, Any]:
        now = _utc_now()
        clean_content = content.strip()
        clean_cat = (category or "general").strip().lower()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO memories (category, content, created_at) VALUES (?, ?, ?)",
                (clean_cat, clean_content, now),
            )
            mem_id = cur.lastrowid
        return {"id": mem_id, "category": clean_cat, "content": clean_content, "created_at": now}

    def search_memories(self, query: str = "", limit: int = 50) -> list[dict[str, Any]]:
        q = query.strip()
        with self._connect() as conn:
            if q:
                pattern = f"%{q}%"
                rows = conn.execute(
                    """
                    SELECT * FROM memories
                    WHERE content LIKE ? OR category LIKE ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (pattern, pattern, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memories ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    def delete_memory(self, memory_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0

    # --- Action logs ---
    def log_action(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        status: str,
        duration_ms: int = 0,
        output_preview: str = "",
    ) -> None:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO action_logs (tool_name, arguments, status, duration_ms, output_preview, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    tool_name,
                    json.dumps(arguments, default=str)[:1000],
                    status,
                    duration_ms,
                    output_preview[:600],
                    now,
                ),
            )

    def get_action_logs(self, limit: int = 40) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM action_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            try:
                item["arguments"] = json.loads(item["arguments"])
            except Exception:
                pass
            results.append(item)
        return results


memory_store = MemoryStore()
