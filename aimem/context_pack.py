from __future__ import annotations

import json
from typing import Any

from aimem.db import connect, ensure_schema


def find_topics(query: str, limit: int = 20) -> list[dict[str, Any]]:
    q = f"%{query}%"
    with connect() as conn:
        ensure_schema(conn)
        rows = conn.execute(
            """
            SELECT id, display_name, normalized_key, created_at
            FROM topics
            WHERE display_name LIKE ? OR id LIKE ?
            ORDER BY datetime(updated_at) DESC
            LIMIT ?
            """,
            (q, q, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def pack_topic(topic_id: str, fmt: str, max_turns: int = 200) -> str:
    with connect() as conn:
        ensure_schema(conn)
        t = conn.execute("SELECT * FROM topics WHERE id=?", (topic_id,)).fetchone()
        if not t:
            raise SystemExit(f"topic not found: {topic_id}")
        sessions = conn.execute(
            "SELECT * FROM sessions WHERE topic_id=? ORDER BY started_at IS NULL, started_at DESC",
            (topic_id,),
        ).fetchall()
        blocks: list[str] = []
        blocks.append(f"# Topic: {t['display_name']}\n")
        blocks.append(f"- topic_id: `{t['id']}`\n")
        for s in sessions[:50]:
            blocks.append(f"\n## Session {s['source']} / {s['external_id'][:8]}…\n")
            if s["cwd"]:
                blocks.append(f"- cwd: `{s['cwd']}`\n")
            turns = conn.execute(
                """
                SELECT role, user_text, assistant_summary, source_ref
                FROM turns WHERE session_id=? ORDER BY turn_index ASC LIMIT ?
                """,
                (s["id"], max_turns),
            ).fetchall()
            for tr in turns:
                if tr["role"] == "user" and tr["user_text"]:
                    blocks.append(f"\n**User:** {tr['user_text'][:8000]}\n")
                elif tr["role"] == "assistant" and tr["assistant_summary"]:
                    blocks.append(f"\n**Assistant (≤100字摘要):** {tr['assistant_summary']}\n")
                    blocks.append(f"_ref: {tr['source_ref']}_\n")
        body = "".join(blocks)
        if fmt == "json":
            data = {
                "topic": dict(t),
                "markdown": body,
                "sessions": [dict(s) for s in sessions],
            }
            return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        return body
