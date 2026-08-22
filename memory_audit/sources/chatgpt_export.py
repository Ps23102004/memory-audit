"""Stub: needs a user-supplied export file. ChatGPT's export schema (conversations.json
from Settings -> Data Controls -> Export Data) changes across versions -- faking it here
would silently misparse a real export later, so this waits for a real file to build the
parser against instead of guessing the shape."""
from __future__ import annotations
import os
from pathlib import Path
from ..models import MemoryItem

EXPORT_PATH = os.environ.get(
    "MEMORY_AUDIT_CHATGPT_EXPORT",
    os.path.expanduser("~/memory-audit-imports/chatgpt/conversations.json"),
)


def collect() -> list[MemoryItem]:
    if not Path(EXPORT_PATH).is_file():
        return []
    raise NotImplementedError(
        f"found {EXPORT_PATH} but no parser is wired up yet -- supply a sample export "
        "and implement collect() against its real schema rather than a guessed one"
    )


def describe() -> str:
    return f"ChatGPT export (stub) -- place your export at {EXPORT_PATH}, or set MEMORY_AUDIT_CHATGPT_EXPORT"
