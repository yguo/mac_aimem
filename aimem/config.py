from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_SUMMARY_MAX_CHARS = 100
DEFAULT_ICLOUD_RELATIVE = "Aimem"


def state_dir() -> Path:
    base = Path.home() / "Library" / "Application Support" / "aimem"
    base.mkdir(parents=True, exist_ok=True)
    return base


def config_path() -> Path:
    return state_dir() / "config.json"


def db_path() -> Path:
    return state_dir() / "store.db"


def load_config() -> dict[str, Any]:
    p = config_path()
    if not p.exists():
        return {
            "summary.max_chars": DEFAULT_SUMMARY_MAX_CHARS,
            "icloud.relative_dir": DEFAULT_ICLOUD_RELATIVE,
            "watch.debounce_seconds": 0.9,
        }
    with p.open(encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("summary.max_chars", DEFAULT_SUMMARY_MAX_CHARS)
    data.setdefault("icloud.relative_dir", DEFAULT_ICLOUD_RELATIVE)
    data.setdefault("watch.debounce_seconds", 0.9)
    return data


def save_config(cfg: dict[str, Any]) -> None:
    with config_path().open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")


def icloud_root(cfg: dict[str, Any] | None = None) -> Path:
    cfg = cfg or load_config()
    rel = cfg.get("icloud.relative_dir", DEFAULT_ICLOUD_RELATIVE).strip("/ ")
    root = (
        Path.home()
        / "Library"
        / "Mobile Documents"
        / "com~apple~CloudDocs"
        / rel
    )
    root.mkdir(parents=True, exist_ok=True)
    return root


def set_kv(key: str, value: str) -> None:
    cfg = load_config()
    if key == "summary.max_chars":
        cfg[key] = int(value)
    elif key == "watch.debounce_seconds":
        cfg[key] = float(value)
    else:
        cfg[key] = value
    save_config(cfg)
