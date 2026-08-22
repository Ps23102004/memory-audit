"""User decisions (keep/correct/redact/delete-requested), stored separately from every
source so a bad call is always reversible and the real sources -- especially ~/.claude --
stay untouched."""
from __future__ import annotations
import datetime
import json
import os
from pathlib import Path
from typing import Iterable, Optional

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "overlay.json"
PROTECTED_PREFIXES = [os.path.expanduser("~/.claude")]  # this tool never deletes here, full stop
VALID_DECISIONS = {"keep", "correct", "redact", "delete-requested"}


def load(path: Path = DEFAULT_PATH) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        print(f"[overlay] {path} is corrupt ({e}); treating as empty rather than guessing", flush=True)
        return {}


def save_decision(item_id: str, decision: str, note: Optional[str] = None,
                   corrected_text: Optional[str] = None, path: Path = DEFAULT_PATH) -> dict:
    if decision not in VALID_DECISIONS:
        raise ValueError(f"unknown decision {decision!r}, expected one of {sorted(VALID_DECISIONS)}")
    data = load(path)
    data[item_id] = {
        "decision": decision,
        "note": note,
        "corrected_text": corrected_text,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(data, indent=2))
    return data[item_id]


def apply(items: Iterable, path: Path = DEFAULT_PATH) -> None:
    data = load(path)
    for it in items:
        entry = data.get(it.id)
        if entry:
            it.decision = entry.get("decision")
            it.note = entry.get("note")
            it.corrected_text = entry.get("corrected_text")


def delete_from_source(file_path: str, confirm_path: str) -> None:
    """Only reachable from an explicit user confirmation that names the exact file.
    Refuses anything under a protected prefix -- the real dev corpus this tool reads is
    read-only, full stop -- and refuses if the confirmation string doesn't match the
    target (guards against acting on a stale or substituted id)."""
    if confirm_path != file_path:
        raise PermissionError(f"confirmation {confirm_path!r} does not match target {file_path!r}; refusing")
    abspath = os.path.abspath(file_path)
    for prefix in PROTECTED_PREFIXES:
        prefix_abs = os.path.abspath(prefix)
        if abspath == prefix_abs or abspath.startswith(prefix_abs + os.sep):
            raise PermissionError(f"{abspath} is under a protected source ({prefix}); this tool never deletes there")
    os.remove(abspath)
