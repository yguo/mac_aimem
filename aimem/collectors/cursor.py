from __future__ import annotations

import json
from pathlib import Path

from aimem.models import ParsedSession, ParsedTurn
from aimem.text_extract import cursor_line_assistant_text, cursor_line_user_text


def _home() -> Path:
    return Path.home()


def discover_files() -> list[Path]:
    root = _home() / ".cursor" / "projects"
    if not root.is_dir():
        return []
    out: list[Path] = []
    for p in root.glob("**/agent-transcripts/*/*.jsonl"):
        if "subagents" in p.parts:
            continue
        if p.name.endswith(".jsonl") and p.parent.name == p.stem:
            out.append(p)
    return sorted(set(out))


def parse_file(path: Path) -> ParsedSession | None:
    external_id = path.parent.name
    turns: list[ParsedTurn] = []
    title = None
    cwd = None
    started_at = None
    try:
        with path.open(encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                ut = cursor_line_user_text(obj)
                if ut:
                    turns.append(
                        ParsedTurn(
                            role="user",
                            text=ut,
                            source_ref=f"{path}:{i}",
                            line_no=i,
                        )
                    )
                at = cursor_line_assistant_text(obj)
                if at:
                    turns.append(
                        ParsedTurn(
                            role="assistant",
                            text=at,
                            source_ref=f"{path}:{i}",
                            line_no=i,
                        )
                    )
    except OSError:
        return None
    if not turns:
        return None
    proj = path.parent.parent.parent.name if len(path.parts) > 4 else None
    title = proj.replace("Users-", "").replace("-", "/") if proj else None
    return ParsedSession(
        source="cursor",
        external_id=external_id,
        title=title,
        cwd=None,
        raw_path=str(path),
        started_at=started_at,
        turns=turns,
    )


def collect() -> list[ParsedSession]:
    sessions: list[ParsedSession] = []
    for f in discover_files():
        ps = parse_file(f)
        if ps:
            sessions.append(ps)
    return sessions
