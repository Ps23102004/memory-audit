"""All flagging here is deterministic -- date math, string/regex matching, filename
comparison. classify.py already spends this tool's one LLM call per item; staleness,
contradiction, overshare and credential detection don't need a model call, and a regex
is something a user can audit, unlike a model's judgment call."""
from __future__ import annotations
import datetime
import os
import re
from collections import defaultdict
from typing import List, Optional

from .models import MemoryItem

# --- credential-adjacent: the highest-severity requirement in SPEC.md. The matched
# VALUE is replaced in place and never stored, logged, or returned from this module --
# only the line number where something was found. ---
_CRED_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{16,}"),                         # OpenAI-style
    re.compile(r"AKIA[0-9A-Z]{12,}"),                           # AWS access key id
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),                  # GitHub tokens
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),                # Slack tokens
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd)\b\s*[:=]\s*['\"]?[A-Za-z0-9_\-/+=.]{8,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),  # JWT
]
_PLACEHOLDER = "[REDACTED credential]"


def redact_credentials(item: MemoryItem) -> None:
    """Mutates item.raw_text in place, replacing any credential-shaped match with a
    fixed placeholder. Records only *where* (line number), never the value. Must run
    before the item can reach classify.py, the UI, a log line, or an export.

    Operates on the whole text, not line-by-line: the private-key pattern spans
    multiple lines (BEGIN/END on separate lines), and a line-by-line scan can never
    match it -- that was a real bug caught by a redaction self-test, see test_flags.py."""
    text = item.raw_text
    found_any = False
    locations: List[str] = []
    for pat in _CRED_PATTERNS:
        def _sub(m: re.Match) -> str:
            nonlocal found_any
            found_any = True
            start_line = text.count("\n", 0, m.start()) + 1
            end_line = text.count("\n", 0, m.end()) + 1
            locations.append(f"line {start_line}" if start_line == end_line else f"lines {start_line}-{end_line}")
            return _PLACEHOLDER
        text = pat.sub(_sub, text)
    if found_any:
        item.raw_text = text
        item.credential_locations.extend(locations)
        if "credential-adjacent" not in item.flags:
            item.flags.append("credential-adjacent")


# --- overshare: category keyword lists, deterministic.
# ponytail: phrases are deliberately multi-word and personal-context-shaped, not bare
# word stems -- an earlier pass used stems ("diagnos", "fired", "lives at") and lit up
# 60/233 items on this dev-notes corpus purely from "diagnose the bug", "the hook
# fired", "the SOP lives at ~/...". Precision over recall: this is meant to be rare and
# trustworthy, not shouty. Upgrade path: revisit if real personal overshare turns out to
# use phrasing these miss. ---
_OVERSHARE_KEYWORDS = {
    "health": ["diagnosed with", "my diagnosis", "in therapy", "on medication for",
               "mental health condition", "anxiety attack", "battling depression", "underwent surgery"],
    "finance": ["net worth", "bank account balance", "credit score",
                "in credit card debt", "filed bankruptcy"],
    "relationships": ["girlfriend", "boyfriend", "spouse", "getting married",
                       "going through a divorce", "we broke up", "my ex-"],
    "location": ["home address", "street address", "my zip code"],
    "employment": ["got fired", "was fired from", "laid off", "performance review",
                   "salary negotiation", "resigning from", "quitting my job"],
}


def detect_overshare(item: MemoryItem) -> None:
    text = item.raw_text.lower()
    for _cat, words in _OVERSHARE_KEYWORDS.items():
        if any(w in text for w in words):
            if "overshare" not in item.flags:
                item.flags.append("overshare")
            return


# --- stale: mtime age + explicit backup-file naming ---
STALE_DAYS = 200


def detect_stale(item: MemoryItem, today: Optional[datetime.date] = None) -> None:
    today = today or datetime.date.today()
    if ".bak" in item.path:
        if "stale" not in item.flags:
            item.flags.append("stale")
        return
    if item.created_at:
        try:
            age = (today - datetime.date.fromisoformat(item.created_at)).days
        except ValueError:
            return
        if age > STALE_DAYS and "stale" not in item.flags:
            item.flags.append("stale")


# --- contradiction: naive same-filename-in-different-location, differing-content match.
# ponytail: this is a filename heuristic, not semantic understanding -- it will miss
# contradictions phrased in unrelated words and can false-positive on coincidental name
# reuse. Upgrade path: reuse classify.py's model call to compare same-topic pairs
# semantically if false positives show up in real use. ---

def _topic_key(item: MemoryItem) -> str:
    stem = os.path.basename(item.path)
    stem = re.sub(r"\.bak.*$", "", stem)
    stem = re.sub(r"\.(md|json|txt)$", "", stem)
    # strip a trailing pure-numeric date/version suffix ("-2026-08-10", "-v2-1252") --
    # NOT digits embedded in a word like a commit hash ("project-tile-a1b2c3d"), which a
    # bare \d{4,} match would wrongly eat, collapsing two unrelated files into one topic
    stem = re.sub(r"(?:[-_]\d+)+$", "", stem)
    return stem.lower()


def detect_contradictions(items: List[MemoryItem]) -> None:
    by_topic = defaultdict(list)
    for it in items:
        key = _topic_key(it)
        if key:
            by_topic[key].append(it)
    for _key, group in by_topic.items():
        if len(group) < 2:
            continue
        # only compare items that live in genuinely different files -- bullets split out
        # of one source file (e.g. MEMORY.md) are siblings, not competing claims, even
        # though they'd otherwise collapse to the same topic key
        if len({g.path for g in group}) < 2:
            continue
        texts = {g.id: g.raw_text.strip() for g in group}
        if len(set(texts.values())) < 2:
            continue  # identical content -- not a contradiction, just a duplicate
        for g in group:
            if "contradicted" not in g.flags:
                g.flags.append("contradicted")


# --- unverifiable: an inference-about-user with no cited basis. Scoped to
# inference-about-user only -- a user-recorded-conclusion is the user's own statement, so
# there's inherently a source (them); "unverifiable" only makes sense for a claim the
# assistant made about the person without grounding it in anything. ---
_EVIDENCE_PHRASES = ["because", "based on", "stated", "said", "told me", "you mentioned", "per your"]


def detect_unverifiable(item: MemoryItem) -> None:
    if item.category != "inference-about-user":
        return
    text = item.raw_text.lower()
    if not any(p in text for p in _EVIDENCE_PHRASES):
        if "unverifiable" not in item.flags:
            item.flags.append("unverifiable")


def redact_pass(items: List[MemoryItem]) -> None:
    """Must run before classify_all()."""
    for it in items:
        redact_credentials(it)


def deterministic_pass(items: List[MemoryItem]) -> None:
    """Run after classify_all() -- detect_unverifiable needs item.category."""
    for it in items:
        detect_overshare(it)
        detect_stale(it)
        detect_unverifiable(it)
    detect_contradictions(items)
