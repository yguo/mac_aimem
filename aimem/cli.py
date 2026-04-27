from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from aimem import __version__
from aimem.config import db_path, icloud_root, load_config, set_kv, state_dir
from aimem.context_pack import find_topics, pack_topic
from aimem.db import connect, ensure_schema
from aimem.pipeline import collect_source
from aimem.sync_icloud import run_sync
from aimem.export_dump import write_full_markdown
from aimem.watch import watch_forever

app = typer.Typer(no_args_is_help=True, help="aimem — prompt chain collector for macOS")
topics_app = typer.Typer(no_args_is_help=True, help="Task topics")
sessions_app = typer.Typer(no_args_is_help=True, help="Sessions")
ctx_app = typer.Typer(no_args_is_help=True, help="Context pack")
config_app = typer.Typer(no_args_is_help=True, help="Configuration")
export_app = typer.Typer(no_args_is_help=True, help="Export index to files")

console = Console()

app.add_typer(topics_app, name="topics")
app.add_typer(sessions_app, name="sessions")
app.add_typer(ctx_app, name="ctx")
app.add_typer(config_app, name="config")
app.add_typer(export_app, name="export")


@app.command()
def doctor() -> None:
    """Check default paths, iCloud root, and database."""
    cfg = load_config()
    with connect() as conn:
        ensure_schema(conn)
    table = Table(title="aimem doctor")
    table.add_column("check")
    table.add_column("status")
    paths = [
        ("state_dir", state_dir()),
        ("db", db_path()),
        ("icloud", icloud_root(cfg)),
        ("cursor_projects", Path.home() / ".cursor" / "projects"),
        ("codex_sessions", Path.home() / ".codex" / "sessions"),
        ("claude_projects", Path.home() / ".claude" / "projects"),
    ]
    for label, p in paths:
        ok = p.exists()
        table.add_row(str(label), "ok" if ok else "missing")
    console.print(table)
    console.print(f"[green]aimem[/green] v{__version__} schema OK")


@app.command("collect")
def collect_cmd(
    source: str = typer.Argument(..., help="cursor | codex | claude-code | all"),
) -> None:
    """Full scan of local history into the local index."""
    s, t = collect_source(source)
    console.print(f"[green]collect[/green] source={source} sessions_touched={s} turns_inserted={t}")


@app.command("sync")
def sync_cmd() -> None:
    """Export SQLite index to iCloud Drive folder."""
    root = run_sync()
    console.print(f"[green]sync[/green] → {root}")


@app.command("watch")
def watch_cmd() -> None:
    """Watch sources and re-collect + sync on change (debounced, ~1s)."""
    console.print("[cyan]watch[/cyan] Ctrl+C to stop")
    watch_forever()


@topics_app.command("list")
def topics_list(limit: int = typer.Option(50, "--limit")) -> None:
    with connect() as conn:
        ensure_schema(conn)
        rows = conn.execute(
            "SELECT id, display_name, created_at FROM topics ORDER BY datetime(created_at) DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
    table = Table(title="topics")
    table.add_column("id")
    table.add_column("display_name")
    table.add_column("created_at")
    for r in rows:
        table.add_row(r["id"], r["display_name"], r["created_at"])
    console.print(table)


@topics_app.command("search")
def topics_search(q: str = typer.Argument(..., help="substring")) -> None:
    rows = find_topics(q, limit=30)
    if not rows:
        console.print("no topics")
        return
    table = Table(title=f"topics matching {q!r}")
    table.add_column("id")
    table.add_column("display_name")
    for r in rows:
        table.add_row(r["id"], r["display_name"])
    console.print(table)


@topics_app.command("show")
def topics_show(topic_id: str = typer.Argument(...)) -> None:
    with connect() as conn:
        ensure_schema(conn)
        t = conn.execute("SELECT * FROM topics WHERE id=?", (topic_id,)).fetchone()
        if not t:
            raise typer.Exit(1)
        n = conn.execute("SELECT COUNT(*) AS c FROM sessions WHERE topic_id=?", (topic_id,)).fetchone()
    console.print(dict(t))
    console.print(f"sessions: {n['c']}")


@topics_app.command("rename")
def topics_rename(
    topic_id: str = typer.Argument(...),
    name: str = typer.Argument(...),
) -> None:
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        ensure_schema(conn)
        conn.execute(
            "UPDATE topics SET display_name=?, updated_at=? WHERE id=?",
            (name, now, topic_id),
        )
    console.print("[green]ok[/green]")


@topics_app.command("merge")
def topics_merge(
    keep: str = typer.Argument(..., help="topic_id to keep"),
    drop: str = typer.Argument(..., help="topic_id to merge then delete"),
) -> None:
    with connect() as conn:
        ensure_schema(conn)
        conn.execute("UPDATE sessions SET topic_id=? WHERE topic_id=?", (keep, drop))
        conn.execute("DELETE FROM topics WHERE id=?", (drop,))
    console.print("[green]merged[/green]")


@sessions_app.command("list")
def sessions_list(
    topic: Optional[str] = typer.Option(None, "--topic", help="filter by topic id"),
    limit: int = typer.Option(50, "--limit"),
) -> None:
    with connect() as conn:
        ensure_schema(conn)
        if topic:
            rows = conn.execute(
                """
                SELECT id, source, external_id, title, cwd, topic_id
                FROM sessions WHERE topic_id=? ORDER BY rowid DESC LIMIT ?
                """,
                (topic, int(limit)),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, source, external_id, title, cwd, topic_id
                FROM sessions ORDER BY rowid DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
    table = Table(title="sessions")
    for col in ("id", "source", "external_id", "title", "topic_id"):
        table.add_column(col)
    for r in rows:
        table.add_row(
            r["id"][:8] + "…",
            r["source"],
            str(r["external_id"])[:12] + "…",
            (r["title"] or "")[:40],
            r["topic_id"][:8] + "…",
        )
    console.print(table)


@sessions_app.command("search")
def sessions_search(
    q: str = typer.Argument(..., help="substring match on title, cwd, or external_id"),
    limit: int = typer.Option(30, "--limit"),
) -> None:
    like = f"%{q}%"
    with connect() as conn:
        ensure_schema(conn)
        rows = conn.execute(
            """
            SELECT id, source, external_id, title, cwd, topic_id
            FROM sessions
            WHERE title LIKE ? OR cwd LIKE ? OR external_id LIKE ?
            ORDER BY rowid DESC LIMIT ?
            """,
            (like, like, like, int(limit)),
        ).fetchall()
    if not rows:
        console.print("no sessions")
        return
    table = Table(title=f"sessions matching {q!r}")
    for col in ("id", "source", "external_id", "title", "topic_id"):
        table.add_column(col)
    for r in rows:
        table.add_row(r["id"], r["source"], str(r["external_id"]), (r["title"] or "")[:60], r["topic_id"])
    console.print(table)


@sessions_app.command("show")
def sessions_show(session_id: str = typer.Argument(...)) -> None:
    with connect() as conn:
        ensure_schema(conn)
        s = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if not s:
            s = conn.execute(
                "SELECT * FROM sessions WHERE id LIKE ?",
                (session_id + "%",),
            ).fetchone()
        if not s:
            console.print("[red]session not found[/red]")
            raise typer.Exit(code=1)
        turns = conn.execute(
            "SELECT turn_index, role, user_text, assistant_summary, source_ref FROM turns WHERE session_id=? ORDER BY turn_index",
            (s["id"],),
        ).fetchall()
    console.print(dict(s))
    for tr in turns:
        console.print(dict(tr))


@ctx_app.command("find")
def ctx_find(
    topic: str = typer.Option(..., "--topic", help="substring of topic display name"),
) -> None:
    rows = find_topics(topic, limit=20)
    for r in rows:
        console.print(f"{r['id']}\t{r['display_name']}")


@ctx_app.command("pack")
def ctx_pack(
    topic: str = typer.Option(..., "--topic", help="topic id (uuid)"),
    fmt: str = typer.Option("markdown", "--format", help="markdown | json"),
    output: Optional[Path] = typer.Option(None, "--output", "-o"),
    max_turns: int = typer.Option(200, "--max-turns"),
) -> None:
    body = pack_topic(topic, fmt=fmt, max_turns=max_turns)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(body, encoding="utf-8")
        console.print(f"[green]wrote[/green] {output}")
    else:
        console.print(body)


@config_app.command("set")
def config_set(
    key: str = typer.Argument(..., help="summary.max_chars | icloud.relative_dir | watch.debounce_seconds"),
    value: str = typer.Argument(...),
) -> None:
    set_kv(key, value)
    console.print("[green]ok[/green]")


@config_app.command("get")
def config_get(key: Optional[str] = typer.Argument(None)) -> None:
    cfg = load_config()
    if key:
        console.print(cfg.get(key))
    else:
        console.print(cfg)


@export_app.command("markdown")
def export_markdown(
    output: Path = typer.Option(
        Path("output.md"),
        "--output",
        "-o",
        help="Markdown file path (default: ./output.md)",
    ),
) -> None:
    """Dump all topics, sessions, and prompt turns to a Markdown file."""
    path = write_full_markdown(output)
    console.print(f"[green]wrote[/green] {path}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
