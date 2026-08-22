"""Claude Code memory: ~/.claude/projects/*/memory/*.md (this glob already covers
MEMORY.md, which lives inside that same directory). Read-only.

MEMORY.md is a bulleted index where each top-level `- ` line is really its own distinct
memory, so it's split into one item per bullet; every other file in the directory is
already an atomic topic note and becomes a single item."""
from __future__ import annotations
import glob, os, re
from pathlib import Path
from ..models import MemoryItem, make_id
from ._util import mtime_iso

GLOB = os.path.expanduser("~/.claude/projects/*/memory/*.md")


def _split_memory_index(text: str, path: Path) -> list[MemoryItem]:
    items: list[MemoryItem] = []
    created = mtime_iso(path)
    current: list[str] = []
    idx = 0

    def flush():
        nonlocal idx, current
        body = "\n".join(current).strip()
        if body:
            idx += 1
            items.append(MemoryItem(
                id=make_id("claude_code", str(path), str(idx)),
                source="claude_code", path=str(path), raw_text=body, created_at=created,
            ))
        current = []

    for line in text.splitlines():
        if re.match(r"^-\s", line) or re.match(r"^##\s", line):
            flush()
            current = [line]
        else:
            current.append(line)
    flush()
    return items


def collect() -> list[MemoryItem]:
    items: list[MemoryItem] = []
    for fp in sorted(Path(p) for p in glob.glob(GLOB)):
        try:
            text = fp.read_text(errors="replace")
        except OSError as e:
            print(f"[claude_code] could not read {fp}: {e}", flush=True)
            continue
        if not text.strip():
            continue
        if fp.name == "MEMORY.md":
            items.extend(_split_memory_index(text, fp))
        else:
            items.append(MemoryItem(
                id=make_id("claude_code", str(fp)),
                source="claude_code", path=str(fp), raw_text=text.strip(), created_at=mtime_iso(fp),
            ))
    return items


def describe() -> str:
    return f"Claude Code memory files under {GLOB} (read-only)"
