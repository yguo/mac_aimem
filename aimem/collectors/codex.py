from __future__ import annotations

import json
from pathlib import Path

from aimem.models import ParsedSession, ParsedTurn
from aimem.text_extract import codex_assistant_from_response_item, codex_user_text_from_event


def _home() -> Path:
    return Path.home()


def discover_files() -> list[Path]:
    base = _home() / ".codex" / "sessions"
    if not base.is_dir():
        return []
    return sorted(base.rglob("rollout-*.jsonl"))


def parse_rollout(path: Path) -> ParsedSession | None:
    turns: list[ParsedTurn] = []
    session_external: str | None = None
    cwd: str | None = None
    title: str | None = None
    started_at: str | None = None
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
                typ = obj.get("type")
                if typ == "session_meta":
                    payload = obj.get("payload") or {}
                    if isinstance(payload, dict):
                        session_external = str(payload.get("id") or session_external)
                        cwd = payload.get("cwd") or cwd
                        started_at = payload.get("timestamp") or started_at
                elif typ == "event_msg":
                    payload = obj.get("payload") or {}
                    if not isinstance(payload, dict):
                        continue
                    ut = codex_user_text_from_event(payload)
                    if ut:
                        turns.append(
                            ParsedTurn(
                                role="user",
                                text=ut,
                                source_ref=f"{path}:{i}",
                                line_no=i,
                            )
                        )
                elif typ == "response_item":
                    payload = obj.get("payload") or {}
                    if not isinstance(payload, dict):
                        continue
                    at = codex_assistant_from_response_item(payload)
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
    if not session_external:
        session_external = path.stem
    if not turns:
        return None
    return ParsedSession(
        source="codex",
        external_id=session_external,
        title=title,
        cwd=cwd,
        raw_path=str(path),
        started_at=started_at,
        turns=turns,
    )


def collect() -> list[ParsedSession]:
    out: list[ParsedSession] = []
    for f in discover_files():
        ps = parse_rollout(f)
        if ps:
            out.append(ps)
    return out
