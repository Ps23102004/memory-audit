"""Common MemoryItem shape every source module returns. Plain dataclass -- no ORM,
no schema library, this is stdlib-first per SPEC.md."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional, List
import hashlib

TAXONOMY = ("fact", "preference", "inference-about-user", "user-recorded-conclusion",
            "project", "credential-adjacent", "sensitive")


def make_id(*parts: str) -> str:
    h = hashlib.sha1("::".join(parts).encode("utf-8", "replace")).hexdigest()
    return h[:16]


@dataclass
class MemoryItem:
    id: str
    source: str            # "claude_code" | "claude_md" | "cursor_rules" | "chatgpt_export" | "claude_export" | "fixture"
    path: str               # where it lives on disk (or a synthetic label for fixtures)
    raw_text: str            # verbatim text -- credential values are redacted in place before this is ever stored
    created_at: Optional[str] = None            # ISO date, best-effort (file mtime); None if unknown
    category: Optional[str] = None               # set by classify.py: one of TAXONOMY, or "unclassified"
    flags: List[str] = field(default_factory=list)               # set by flags.py, e.g. ["stale", "overshare"]
    credential_locations: List[str] = field(default_factory=list)  # e.g. ["line 4"] -- never the value itself
    decision: Optional[str] = None                # injected from overlay.json: keep/correct/redact/delete-requested
    note: Optional[str] = None                      # user's note from the overlay, if any
    corrected_text: Optional[str] = None            # user's correction, if any

    def to_dict(self, redacted: bool = False) -> dict:
        d = asdict(self)
        if redacted and (self.category in ("credential-adjacent", "sensitive") or "overshare" in self.flags):
            d["raw_text"] = "[withheld in redacted export]"
            d["corrected_text"] = None
        return d
