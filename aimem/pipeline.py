from __future__ import annotations

import hashlib
import re
import uuid

import sqlite3

from aimem.collectors import claude_code, codex, cursor
from aimem.config import load_config
from aimem.db import connect, ensure_schema, insert_turn, upsert_session, upsert_topic
from aimem.models import ParsedSession, ParsedTurn
from aimem.summary import summarize_text, user_preview


def _session_uuid(source: str, external_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"aimem:session:{source}:{external_id}"))


def _topic_uuid(source: str, external_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"aimem:topic:{source}:{external_id}"))


def _norm_key(first_user: str) -> str:
    s = " ".join(first_user.split())[:500].lower()
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:32]


def _topic_display(first_user: str, fallback: str) -> str:
    s = first_user or ""
    s = re.sub(r"</?user_query>", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"</?timestamp>", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]{1,120}>", " ", s)
    s = " ".join(s.split()).strip()
    preview = user_preview(s, 80) if s else ""
    return preview if preview.strip() else fallback


def _content_hash(session_id: str, turn: ParsedTurn) -> str:
    h = hashlib.sha256()
    h.update(session_id.encode("utf-8"))
    h.update(turn.role.encode("utf-8"))
    h.update(str(turn.line_no).encode("utf-8"))
    h.update(turn.text.encode("utf-8"))
    return h.hexdigest()


def _turn_uuid(session_id: str, content_hash: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"aimem:turn:{session_id}:{content_hash}"))


def ingest_sessions(conn: sqlite3.Connection, sessions: list[ParsedSession]) -> tuple[int, int]:
    """Returns (sessions_count, turns_inserted)."""
    cfg = load_config()
    max_chars = int(cfg.get("summary.max_chars", 100))
    sessions_touched = 0
    turns_inserted = 0

    for ps in sessions:
        if not ps.turns:
            continue
        sid = _session_uuid(ps.source, ps.external_id)
        first_user = next((t.text for t in ps.turns if t.role == "user"), "") or ""
        topic_id = _topic_uuid(ps.source, ps.external_id)
        display = _topic_display(first_user, f"{ps.source}:{ps.external_id[:8]}")
        upsert_topic(
            conn,
            topic_id=topic_id,
            display_name=display,
            normalized_key=_norm_key(first_user or ps.external_id),
        )
        upsert_session(
            conn,
            session_id=sid,
            source=ps.source,
            external_id=ps.external_id,
            title=ps.title,
            cwd=ps.cwd,
            raw_path=ps.raw_path,
            started_at=ps.started_at,
            topic_id=topic_id,
        )
        sessions_touched += 1
        for idx, turn in enumerate(ps.turns):
            ch = _content_hash(sid, turn)
            tid = _turn_uuid(sid, ch)
            user_text = turn.text if turn.role == "user" else None
            asst_summary = summarize_text(turn.text, max_chars) if turn.role == "assistant" else None
            if insert_turn(
                conn,
                turn_id=tid,
                session_id=sid,
                turn_index=idx,
                role=turn.role,
                user_text=user_text,
                assistant_summary=asst_summary,
                source_ref=turn.source_ref,
                content_hash=ch,
            ):
                turns_inserted += 1
    return sessions_touched, turns_inserted


def collect_source(source: str) -> tuple[int, int]:
    collectors = {
        "cursor": cursor.collect,
        "codex": codex.collect,
        "claude-code": claude_code.collect,
    }
    if source == "all":
        acc_s, acc_t = 0, 0
        for name in ("cursor", "codex", "claude-code"):
            s, t = collect_source(name)
            acc_s += s
            acc_t += t
        return acc_s, acc_t
    fn = collectors.get(source)
    if not fn:
        raise ValueError(f"unknown source: {source}")
    sessions = fn()
    with connect() as conn:
        ensure_schema(conn)
        return ingest_sessions(conn, sessions)
