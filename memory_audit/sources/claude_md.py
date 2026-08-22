"""CLAUDE.md files: the global one, plus one level of per-project ones under
~/Developer. Scope is intentionally bounded -- widen GLOBS below if projects live
somewhere else; scanning the whole filesystem for a maybe-there file isn't worth a slow
scan for everyone else."""
from __future__ import annotations
import glob, os
from pathlib import Path
from ..models import MemoryItem, make_id
from ._util import mtime_iso

PATHS = [os.path.expanduser("~/.claude/CLAUDE.md")]
GLOBS = [os.path.expanduser("~/Developer/*/CLAUDE.md")]


def collect() -> list[MemoryItem]:
    items: list[MemoryItem] = []
    paths = list(PATHS)
    for g in GLOBS:
        paths.extend(glob.glob(g))
    for fp in sorted({Path(p) for p in paths if os.path.isfile(p)}):
        try:
            text = fp.read_text(errors="replace").strip()
        except OSError as e:
            print(f"[claude_md] could not read {fp}: {e}", flush=True)
            continue
        if not text:
            continue
        items.append(MemoryItem(
            id=make_id("claude_md", str(fp)), source="claude_md", path=str(fp),
            raw_text=text, created_at=mtime_iso(fp),
        ))
    return items


def describe() -> str:
    return "~/.claude/CLAUDE.md plus ~/Developer/*/CLAUDE.md (read-only)"
