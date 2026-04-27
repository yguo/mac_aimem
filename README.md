# aimem

macOS CLI to **collect prompt chains** from **Cursor**, **Codex**, and **Claude Code**, index them **by task topic**, optionally **sync** normalized artifacts into **iCloud Drive**, and **pack context** for reuse before new prompts.

## Privacy

- By default, **everything stays on your machine** (local SQLite + optional iCloud folder you control).
- No network calls are made by this tool unless you explicitly add such features later.
- You are copying **your own** session files into a normalized store; treat the store like sensitive data.

## iCloud note

`aimem sync` writes into an iCloud-backed folder on **this Mac**. **Cross-device visibility** still depends on Apple’s iCloud sync latency; the tool targets **local, second-scale** freshness for file writes and indexing.

## Install

```bash
cd ai_memory
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Quick start

```bash
aimem doctor
aimem collect all
aimem export markdown -o output.md
aimem sync
aimem topics list
aimem sessions search parlant
aimem ctx find --topic "parlant"
aimem ctx pack --topic <topic_id> --format markdown
```

## Configuration

```bash
aimem config set summary.max_chars 100
aimem config set icloud.relative_dir Aimem
```

Data locations (defaults):

- State dir: `~/Library/Application Support/aimem/`
- DB: `~/Library/Application Support/aimem/store.db`
- iCloud root: `~/Library/Mobile Documents/com~apple~CloudDocs/<relative_dir>/`

## Watch mode (incremental)

After a successful full `collect`:

```bash
aimem watch
```

Uses filesystem events with a short debounce (about 1 second) to re-ingest changed sources and re-run `sync`.

## Skills / hooks

Emit a markdown context bundle for another tool to read:

```bash
aimem ctx pack --topic <topic_id> --format markdown --output ~/Library/Mobile\ Documents/com~apple~CloudDocs/Aimem/last_pack.md
```

Point a Cursor rule or Codex skill at that file path, or run the command from a hook before composing a new prompt.

## License

MIT. See [LICENSE](LICENSE).
