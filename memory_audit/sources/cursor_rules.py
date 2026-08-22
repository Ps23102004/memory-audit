"""Cursor rules: .cursorrules and .cursor/rules/* under one level of ~/Developer
projects. Same bounded-scope reasoning as claude_md.py."""
from __future__ import annotations
import glob, os
from pathlib import Path
from ..models import MemoryItem, make_id
from ._util import mtime_iso

GLOBS = [
    os.path.expanduser("~/Developer/*/.cursorrules"),
    os.path.expanduser("~/Developer/*/.cursor/rules/*"),
]


def collect() -> list[MemoryItem]:
    items: list[MemoryItem] = []
    paths: list[str] = []
    for g in GLOBS:
        paths.extend(glob.glob(g))
    for fp in sorted({Path(p) for p in paths if os.path.isfile(p)}):
        try:
            text = fp.read_text(errors="replace").strip()
        except OSError as e:
            print(f"[cursor_rules] could not read {fp}: {e}", flush=True)
            continue
        if not text:
            continue
        items.append(MemoryItem(
            id=make_id("cursor_rules", str(fp)), source="cursor_rules", path=str(fp),
            raw_text=text, created_at=mtime_iso(fp),
        ))
    return items


def describe() -> str:
    return "~/Developer/*/.cursorrules and ~/Developer/*/.cursor/rules/* (read-only)"
