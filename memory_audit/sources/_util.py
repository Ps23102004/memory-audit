"""Shared helper -- not a source itself, just avoids repeating mtime-to-ISO-date in
every source module."""
from __future__ import annotations
import datetime
from pathlib import Path


def mtime_iso(p: Path) -> str | None:
    try:
        return datetime.date.fromtimestamp(p.stat().st_mtime).isoformat()
    except OSError:
        return None
