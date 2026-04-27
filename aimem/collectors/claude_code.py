from __future__ import annotations

import json
from pathlib import Path

from aimem.models import ParsedSession, ParsedTurn
from aimem.text_extract import claude_assistant_text, claude_user_text


def _home() -> Path:
    return Path.home()


def discover_files() -> list[Path]:
    root = _home() / ".claude" / "projects"
    if not root.is_dir():
        return []
    files: list[Path] = []
    for p in root.rglob("*.jsonl"):
        if "subagents" in p.parts:
            continue
        files.append(p)
    return sorted(set(files))


def parse_transcript(path: Path) -> ParsedSession | None:
    external_id = path.stem
    turns: list[ParsedTurn] = []
    cwd: str | None = None
    session_id_meta: str | None = None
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
                if obj.get("sessionId"):
                    session_id_meta = str(obj.get("sessionId"))
                if obj.get("cwd"):
                    cwd = str(obj.get("cwd"))
                ut = claude_user_text(obj)
                if ut:
                    turns.append(
                        ParsedTurn(
                            role="user",
                            text=ut,
                            source_ref=f"{path}:{i}",
                            line_no=i,
                        )
                    )
                at = claude_assistant_text(obj)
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
    ext = session_id_meta or external_id
    if not turns:
        return None
    return ParsedSession(
        source="claude-code",
        external_id=ext,
        title=path.parent.name.replace("-", "/"),
        cwd=cwd,
        raw_path=str(path),
        started_at=None,
        turns=turns,
    )


def collect() -> list[ParsedSession]:
    out: list[ParsedSession] = []
    for f in discover_files():
        ps = parse_transcript(f)
        if ps:
            out.append(ps)
    return out
