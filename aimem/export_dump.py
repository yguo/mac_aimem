from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from aimem.db import connect, ensure_schema


def _esc_fence(s: str | None) -> str:
    if not s:
        return ""
    t = s.replace("\r\n", "\n").replace("\r", "\n")
    if "```" in t:
        return "~~~\n" + t + "\n~~~"
    return "```text\n" + t + "\n```"


def export_full_markdown() -> str:
    lines: list[str] = []
    now = datetime.now(timezone.utc).isoformat()
    lines.append("# aimem — 收集到的 Session 与 Prompt 链\n")
    lines.append(f"_导出时间（UTC）: {now}_\n")

    with connect() as conn:
        ensure_schema(conn)
        tc = conn.execute("SELECT COUNT(*) AS c FROM topics").fetchone()["c"]
        sc = conn.execute("SELECT COUNT(*) AS c FROM sessions").fetchone()["c"]
        trc = conn.execute("SELECT COUNT(*) AS c FROM turns").fetchone()["c"]
        lines.append("## 汇总\n")
        lines.append(f"- 主题数: **{tc}**\n")
        lines.append(f"- Session 数: **{sc}**\n")
        lines.append(f"- Turn 数: **{trc}**\n")
        lines.append("\n---\n")

        topics = conn.execute(
            "SELECT id, display_name, created_at FROM topics ORDER BY datetime(created_at) DESC"
        ).fetchall()

        for ti, top in enumerate(topics, start=1):
            tid = top["id"]
            lines.append(f"\n## 主题 {ti}: {top['display_name']}\n")
            lines.append(f"- `topic_id`: `{tid}`\n")
            lines.append(f"- `created_at`: {top['created_at']}\n")

            sessions = conn.execute(
                """
                SELECT id, source, external_id, title, cwd, raw_path, started_at
                FROM sessions WHERE topic_id=?
                ORDER BY started_at IS NULL, started_at DESC
                """,
                (tid,),
            ).fetchall()

            for sj, sess in enumerate(sessions, start=1):
                lines.append(f"\n### Session {sj} — `{sess['source']}` / `{sess['external_id']}`\n")
                lines.append(f"- **内部 id**: `{sess['id']}`\n")
                if sess["title"]:
                    lines.append(f"- **title**: {sess['title']}\n")
                if sess["cwd"]:
                    lines.append(f"- **cwd**: `{sess['cwd']}`\n")
                if sess["started_at"]:
                    lines.append(f"- **started_at**: {sess['started_at']}\n")
                lines.append(f"- **raw_path**: `{sess['raw_path']}`\n")
                lines.append("\n#### Prompt 链（按 turn 顺序）\n")

                turns = conn.execute(
                    """
                    SELECT turn_index, role, user_text, assistant_summary, source_ref
                    FROM turns WHERE session_id=?
                    ORDER BY turn_index ASC
                    """,
                    (sess["id"],),
                ).fetchall()

                for tr in turns:
                    idx = tr["turn_index"]
                    role = tr["role"]
                    ref = tr["source_ref"]
                    if role == "user" and tr["user_text"]:
                        lines.append(f"\n**Turn {idx} — user**  \n_ref: `{ref}`_\n\n")
                        lines.append(_esc_fence(tr["user_text"]) + "\n")
                    elif role == "assistant" and tr["assistant_summary"]:
                        lines.append(f"\n**Turn {idx} — assistant（≤100 字摘要）**  \n_ref: `{ref}`_\n\n")
                        lines.append(f"> {tr['assistant_summary']}\n")

    return "".join(lines)


def write_full_markdown(path: Path) -> Path:
    path = path.resolve()
    path.write_text(export_full_markdown(), encoding="utf-8")
    return path
