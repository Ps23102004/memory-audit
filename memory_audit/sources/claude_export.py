"""Stub: needs a user-supplied Claude.ai data export. Same reasoning as
chatgpt_export.py -- wire up the real parser once there's a real export file to check it
against."""
from __future__ import annotations
import os
from pathlib import Path
from ..models import MemoryItem

EXPORT_PATH = os.environ.get(
    "MEMORY_AUDIT_CLAUDE_EXPORT",
    os.path.expanduser("~/memory-audit-imports/claude/export.json"),
)


def collect() -> list[MemoryItem]:
    if not Path(EXPORT_PATH).is_file():
        return []
    raise NotImplementedError(
        f"found {EXPORT_PATH} but no parser is wired up yet -- supply a sample export "
        "and implement collect() against its real schema rather than a guessed one"
    )


def describe() -> str:
    return f"Claude.ai export (stub) -- place your export at {EXPORT_PATH}, or set MEMORY_AUDIT_CLAUDE_EXPORT"
