from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ParsedTurn:
    role: str
    text: str
    source_ref: str
    line_no: int


@dataclass
class ParsedSession:
    source: str
    external_id: str
    title: str | None
    cwd: str | None
    raw_path: str
    started_at: str | None
    turns: list[ParsedTurn]
