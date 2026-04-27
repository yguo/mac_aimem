from __future__ import annotations

import threading
import time
from pathlib import Path

from rich.console import Console
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from aimem.config import load_config
from aimem.pipeline import collect_source
from aimem.sync_icloud import run_sync

console = Console()


class _DebouncedHandler(FileSystemEventHandler):
    def __init__(self, debounce: float) -> None:
        self.debounce = debounce
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None

    def on_any_event(self, event):  # type: ignore[no-untyped-def]
        if event.is_directory:
            return
        p = getattr(event, "src_path", "") or ""
        if not str(p).endswith((".jsonl", ".json")):
            return
        self._schedule()

    def _schedule(self) -> None:
        with self._lock:
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(self.debounce, self._run_collect)
            self._timer.daemon = True
            self._timer.start()

    def _run_collect(self) -> None:
        try:
            s, t = collect_source("all")
            root = run_sync()
            console.print(f"[green]watch[/green] collected sessions={s} new_turns={t} sync→ {root}")
        except Exception as e:  # noqa: BLE001
            console.print(f"[red]watch error[/red] {e}")


def watch_forever() -> None:
    cfg = load_config()
    debounce = float(cfg.get("watch.debounce_seconds", 0.9))
    paths = [
        Path.home() / ".cursor" / "projects",
        Path.home() / ".codex" / "sessions",
        Path.home() / ".claude" / "projects",
    ]
    handler = _DebouncedHandler(debounce)
    observer = Observer()
    for p in paths:
        if p.is_dir():
            observer.schedule(handler, str(p), recursive=True)
            console.print(f"[cyan]watching[/cyan] {p}")
        else:
            console.print(f"[yellow]skip (missing)[/yellow] {p}")
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
