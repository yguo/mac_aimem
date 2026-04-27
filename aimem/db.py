from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from aimem.config import db_path


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    p = path or db_path()
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;

        CREATE TABLE IF NOT EXISTS topics (
          id TEXT PRIMARY KEY,
          display_name TEXT NOT NULL,
          normalized_key TEXT NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sessions (
          id TEXT PRIMARY KEY,
          source TEXT NOT NULL,
          external_id TEXT NOT NULL,
          title TEXT,
          cwd TEXT,
          raw_path TEXT,
          started_at TEXT,
          ended_at TEXT,
          topic_id TEXT REFERENCES topics(id),
          UNIQUE(source, external_id)
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_topic ON sessions(topic_id);
        CREATE INDEX IF NOT EXISTS idx_sessions_source ON sessions(source);

        CREATE TABLE IF NOT EXISTS turns (
          id TEXT PRIMARY KEY,
          session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
          turn_index INTEGER NOT NULL,
          role TEXT NOT NULL,
          user_text TEXT,
          assistant_summary TEXT,
          source_ref TEXT NOT NULL,
          content_hash TEXT NOT NULL,
          created_at TEXT NOT NULL,
          UNIQUE(session_id, content_hash)
        );
        CREATE INDEX IF NOT EXISTS idx_turns_session ON turns(session_id);

        CREATE TABLE IF NOT EXISTS sync_state (
          key TEXT PRIMARY KEY,
          value TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        """
    )


def ensure_schema(conn: sqlite3.Connection) -> None:
    init_db(conn)


def upsert_topic(
    conn: sqlite3.Connection,
    *,
    topic_id: str,
    display_name: str,
    normalized_key: str,
) -> None:
    now = _utc_now()
    conn.execute(
        """
        INSERT INTO topics (id, display_name, normalized_key, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
          display_name=excluded.display_name,
          normalized_key=excluded.normalized_key,
          updated_at=excluded.updated_at
        """,
        (topic_id, display_name, normalized_key, now, now),
    )


def upsert_session(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    source: str,
    external_id: str,
    title: str | None,
    cwd: str | None,
    raw_path: str | None,
    started_at: str | None,
    topic_id: str,
) -> None:
    conn.execute(
        """
        INSERT INTO sessions (id, source, external_id, title, cwd, raw_path, started_at, topic_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source, external_id) DO UPDATE SET
          title=COALESCE(excluded.title, sessions.title),
          cwd=COALESCE(excluded.cwd, sessions.cwd),
          raw_path=COALESCE(excluded.raw_path, sessions.raw_path),
          started_at=COALESCE(excluded.started_at, sessions.started_at),
          topic_id=excluded.topic_id
        """,
        (session_id, source, external_id, title, cwd, raw_path, started_at, topic_id),
    )


def insert_turn(
    conn: sqlite3.Connection,
    *,
    turn_id: str,
    session_id: str,
    turn_index: int,
    role: str,
    user_text: str | None,
    assistant_summary: str | None,
    source_ref: str,
    content_hash: str,
) -> bool:
    """Returns True if inserted."""
    try:
        conn.execute(
            """
            INSERT INTO turns (id, session_id, turn_index, role, user_text, assistant_summary, source_ref, content_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                turn_id,
                session_id,
                turn_index,
                role,
                user_text,
                assistant_summary,
                source_ref,
                content_hash,
                _utc_now(),
            ),
        )
        return True
    except sqlite3.IntegrityError:
        return False


def new_id() -> str:
    return str(uuid.uuid4())


def set_sync_state(conn: sqlite3.Connection, key: str, value: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO sync_state (key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
        """,
        (key, json.dumps(value, ensure_ascii=False), _utc_now()),
    )


def get_sync_state(conn: sqlite3.Connection, key: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT value FROM sync_state WHERE key=?", (key,)).fetchone()
    if not row:
        return None
    return json.loads(row["value"])
