from __future__ import annotations

import json
from typing import Any


def _cursor_blocks_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        t = block.get("type")
        if t == "text" and "text" in block:
            parts.append(str(block.get("text") or ""))
        elif t == "tool_use":
            name = block.get("name") or ""
            parts.append(f"[tool:{name}]")
    return "\n".join(p for p in parts if p).strip()


def cursor_line_user_text(obj: dict[str, Any]) -> str | None:
    if obj.get("role") != "user":
        return None
    msg = obj.get("message") or {}
    content = msg.get("content")
    return _cursor_blocks_to_text(content) or None


def cursor_line_assistant_text(obj: dict[str, Any]) -> str | None:
    if obj.get("role") != "assistant":
        return None
    msg = obj.get("message") or {}
    content = msg.get("content")
    return _cursor_blocks_to_text(content) or None


def claude_content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        t = block.get("type")
        if t == "text":
            parts.append(str(block.get("text") or ""))
        elif t == "tool_use":
            parts.append(f"[tool:{block.get('name')}]")
        elif t == "tool_result":
            inner = block.get("content")
            if isinstance(inner, str):
                parts.append(inner[:500])
    return "\n".join(p for p in parts if p).strip()


def claude_user_text(obj: dict[str, Any]) -> str | None:
    if obj.get("type") != "user":
        return None
    msg = obj.get("message")
    if not isinstance(msg, dict):
        return None
    if msg.get("role") != "user":
        return None
    return claude_content_to_text(msg.get("content")) or None


def claude_assistant_text(obj: dict[str, Any]) -> str | None:
    if obj.get("type") != "assistant":
        return None
    msg = obj.get("message")
    if not isinstance(msg, dict):
        return None
    if msg.get("role") != "assistant":
        return None
    return claude_content_to_text(msg.get("content")) or None


def codex_user_text_from_event(payload: dict[str, Any]) -> str | None:
    if payload.get("type") == "user_message":
        m = payload.get("message")
        if isinstance(m, str) and m.strip():
            return m.strip()
    return None


def codex_assistant_from_response_item(payload: dict[str, Any]) -> str | None:
    if payload.get("type") != "message":
        return None
    if payload.get("role") != "assistant":
        return None
    content = payload.get("content")
    if not isinstance(content, list):
        return None
    parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "output_text":
            parts.append(str(block.get("text") or ""))
        elif block.get("type") == "input_text":
            parts.append(str(block.get("text") or ""))
    return "\n".join(p for p in parts if p).strip() or None


def codex_user_from_response_item(payload: dict[str, Any]) -> str | None:
    if payload.get("type") != "message":
        return None
    if payload.get("role") != "user":
        return None
    content = payload.get("content")
    if not isinstance(content, list):
        return None
    parts: list[str] = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "input_text":
            parts.append(str(block.get("text") or ""))
    text = "\n".join(p for p in parts if p).strip()
    if not text:
        return None
    if "<user_query>" in text:
        return text
    return text
