"""Persistent SQLite memory for notes, reminders, timers, custom shortcuts & conversation logs."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class JarvisMemory:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA synchronous=NORMAL;")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    lang TEXT NOT NULL DEFAULT 'en',
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    due_ts REAL,
                    done INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_text TEXT NOT NULL,
                    reply_text TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    lang TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS macros (
                    phrase TEXT PRIMARY KEY,
                    target_command TEXT NOT NULL
                );
                """
            )
            self._conn.commit()

    def add_note(self, content: str, lang: str = "en") -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO notes (content, lang, created_at) VALUES (?, ?, ?)",
                (content.strip(), lang, time.time()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def list_notes(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, content, lang, created_at FROM notes ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_reminder(self, text: str, due_ts: float | None = None) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO reminders (text, due_ts, done, created_at) VALUES (?, ?, 0, ?)",
                (text.strip(), due_ts, time.time()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def list_reminders(self, include_done: bool = False) -> list[dict[str, Any]]:
        q = "SELECT id, text, due_ts, done, created_at FROM reminders"
        if not include_done:
            q += " WHERE done = 0"
        q += " ORDER BY id DESC LIMIT 20"
        with self._lock:
            rows = self._conn.execute(q).fetchall()
        return [dict(r) for r in rows]

    def log_turn(self, user_text: str, reply_text: str, intent: str, lang: str) -> None:
        import re

        # Local privacy hygiene: redact common secrets/emails/keys before writing SQLite history
        def _scrub(s: str) -> str:
            s = re.sub(r"\bsk-[A-Za-z0-9]{16,}\b", "[REDACTED_KEY]", s)
            s = re.sub(r"\bghp_[A-Za-z0-9]{20,}\b", "[REDACTED_TOKEN]", s)
            s = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[REDACTED_SSN]", s)
            s = re.sub(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", "[REDACTED_EMAIL]", s)
            return s

        with self._lock:
            self._conn.execute(
                "INSERT INTO history (user_text, reply_text, intent, lang, created_at) VALUES (?, ?, ?, ?, ?)",
                (_scrub(user_text), _scrub(reply_text), intent, lang, time.time()),
            )
            self._conn.commit()

    def recent_history(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, user_text, reply_text, intent, lang, created_at FROM history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def set_macro(self, phrase: str, target_command: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO macros (phrase, target_command) VALUES (?, ?) ON CONFLICT(phrase) DO UPDATE SET target_command=excluded.target_command",
                (phrase.strip().lower(), target_command.strip()),
            )
            self._conn.commit()

    def find_macro(self, text: str) -> str | None:
        key = text.strip().lower()
        with self._lock:
            row = self._conn.execute(
                "SELECT target_command FROM macros WHERE phrase = ?", (key,)
            ).fetchone()
        return str(row["target_command"]) if row else None

    def close(self) -> None:
        with self._lock:
            self._conn.close()
