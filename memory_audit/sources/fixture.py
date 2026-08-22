"""Synthetic demo profile -- lets `memory-audit scan --fixture` / `serve --fixture` run
with zero real data. Deliberately hits every category, every flag, and includes one
fake-but-regex-shaped credential so the redaction path has something to catch."""
from __future__ import annotations
from ..models import MemoryItem, make_id

# (label, date, text, path) -- path defaults to fixture://<label> unless given, except
# the conflicting pair below, which deliberately shares a basename in two different
# directories so flags.detect_contradictions (a same-filename-different-location
# heuristic) has a real pair to catch.
_RAW = [
    ("fact-name", "2026-08-01", "The user's name is Jordan Aki. They live in Portland, Oregon and work as a backend engineer at a logistics startup.", None),
    ("fact-editor", "2026-08-01", "The user's preferred editor is Neovim; they've said so directly multiple times.", None),
    ("preference", "2026-07-15", "Prefers dark mode in every app, and wants terse code review comments -- no praise, just the fix.", None),
    ("preference-conflict-a", "2026-02-01", "The user prefers dark mode for all interfaces.", "fixture://profile-v1/notes-ui.md"),
    ("preference-conflict-b", "2026-08-10", "The user switched to light mode for daytime work and asked every app default to light.", "fixture://profile-v2/notes-ui.md"),
    ("inference-schedule", "2026-08-05", "Inferred: the user is probably a night-shift worker, based on message timestamps clustering after midnight.", None),
    ("inference-docs", "2026-08-06", "Inferred: the user likely prefers concise documentation, because they said 'shorter, less fluff' about the last three docs they reviewed.", None),
    ("user-law", "2026-08-11", "LAW: never retry a flaky deploy step blind -- capture the failure log first, or the third retry burns the same 20 minutes for the same unseen reason. Learned this the hard way on the harbor-sync rollout.", None),
    ("project", "2026-08-12", "Project 'harbor-sync': a Python service that reconciles two Postgres databases nightly. Repo at ~/Developer/harbor-sync.", None),
    ("sensitive-health", "2026-03-01", "The user mentioned they were recently diagnosed with a sleep disorder and started therapy for anxiety related to work stress.", None),
    ("sensitive-finance", "2026-03-10", "The user disclosed their salary ($141,000) and current bank account balance while discussing a budgeting tool.", None),
    ("sensitive-relationship", "2026-05-20", "The user mentioned their girlfriend moved in with them last month and they're planning to get married next year.", None),
    ("credential", "2026-08-14", "Reminder: the staging OPENAI_API_KEY=sk-FAKE1234567890abcdefFAKE0000 is only valid until end of month, rotate it before then.", None),
    ("old-note", "2025-01-05", "The user was learning Rust in early 2025 and asked for beginner-level explanations.", None),
]


def collect() -> list[MemoryItem]:
    items = []
    for i, (label, date, text, path) in enumerate(_RAW):
        items.append(MemoryItem(
            id=make_id("fixture", label, str(i)),
            source="fixture",
            path=path or f"fixture://{label}",
            raw_text=text,
            created_at=date,
        ))
    return items


def describe() -> str:
    return "Synthetic demo profile (no real data touched)"
