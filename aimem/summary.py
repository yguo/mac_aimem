from __future__ import annotations


def summarize_text(text: str, max_chars: int) -> str:
    """Reduce model (or long) text to at most max_chars Unicode characters."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars + 1]
    for sep in ("。", "！", "？", ".", "!", "?", "\n", "；", ";", "，", ","):
        idx = cut.rfind(sep, 0, max_chars)
        if idx >= max(1, max_chars // 3):
            return cut[: idx + 1].strip()
    return text[:max_chars].rstrip()


def user_preview(text: str, limit: int = 200) -> str:
    t = (text or "").strip()
    if len(t) <= limit:
        return t
    return t[:limit].rstrip() + "…"
