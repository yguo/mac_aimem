from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from aimem.config import icloud_root, load_config
from aimem.db import connect, ensure_schema, set_sync_state


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def export_to_icloud(conn: sqlite3.Connection, root: Path | None = None) -> Path:
    cfg = load_config()
    root = root or icloud_root(cfg)
    (root / "sessions").mkdir(parents=True, exist_ok=True)

    topics = conn.execute("SELECT id, display_name, normalized_key, created_at FROM topics").fetchall()
    topics_path = root / "topics.jsonl"
    with topics_path.open("w", encoding="utf-8") as f:
        for row in topics:
            f.write(
                json.dumps(
                    {
                        "id": row["id"],
                        "display_name": row["display_name"],
                        "normalized_key": row["normalized_key"],
                        "created_at": row["created_at"],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    sessions = conn.execute(
        "SELECT id, source, external_id, title, cwd, raw_path, started_at, topic_id FROM sessions"
    ).fetchall()
    for s in sessions:
        turns = conn.execute(
            """
            SELECT turn_index, role, user_text, assistant_summary, source_ref
            FROM turns WHERE session_id=? ORDER BY turn_index ASC
            """,
            (s["id"],),
        ).fetchall()
        doc = {
            "session": {k: s[k] for k in s.keys()},
            "turns": [dict(r) for r in turns],
        }
        out = root / "sessions" / f"{s['id']}.json"
        with out.open("w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
            f.write("\n")

    manifest = {
        "exported_at": _now_iso(),
        "topic_count": len(topics),
        "session_count": len(sessions),
        "icloud_root": str(root),
    }
    with (root / "manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")

    set_sync_state(conn, "last_icloud_export", manifest)
    return root


def run_sync() -> Path:
    with connect() as conn:
        ensure_schema(conn)
        return export_to_icloud(conn)
