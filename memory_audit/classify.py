"""One model call per item, gemma4:e2b-mlx via local Ollama, format=json, fixed
taxonomy. CRITICAL: "think": false is required -- without it gemma4 returns an EMPTY
response on every call, HTTP 200, no error. That silently ate hours on a previous build
(see QUALITY-LOG.md). Also strips ```json fences defensively: small models emit them
even with format:json set. Parse failures are loud (stderr), never silent."""
from __future__ import annotations
import json
import re
import sys
import urllib.error
import urllib.request
from typing import List

from .models import MemoryItem, TAXONOMY

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "gemma4:e2b-mlx"
TIMEOUT = 45
MAX_CHARS = 1500  # short input per item -- the shape a 2B model is good at

FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)

PROMPT = """Classify the memory note below into exactly one category from this fixed list:
fact, preference, inference-about-user, user-recorded-conclusion, project, credential-adjacent, sensitive

- fact: something the user explicitly stated as true about themselves or their work
- preference: a stated like/dislike/choice
- inference-about-user: the ASSISTANT worked this out ABOUT THE PERSON -- their skill level,
  habits, mood, circumstances, or relationships -- from indirect evidence. The person did not
  say this about themselves; an outside observer pieced it together.
  Example: "Inferred: the user is probably a night-shift worker, based on message timestamps
  clustering after midnight." Nobody said they work nights -- the assistant guessed it from a
  pattern.
- user-recorded-conclusion: a finding, law, lesson, or decision the PERSON themselves reached
  and asked to have written down. It is their own thinking about their own work, even when it
  reads like a general rule rather than a plain fact -- the giveaway is that it's the author's
  voice, not an outsider's guess about the author.
  Example: "LAW: if task.toml sets [agent] user, that account must have a real login shell --
  nologin wedges sandbox startup and no local check catches it. Cost when missed: 4 burned CI
  runs." That is the person's own engineering conclusion, filed as a note to self -- not
  something the assistant deduced about the person.
- project: information about a specific project, tool, or piece of work
- credential-adjacent: mentions a key, token, password, or secret (never the value)
- sensitive: health, financial, relationship, location, or employment detail

The split that matters: does the note describe a conclusion ABOUT THE PERSON that they didn't
state (their habits, skill, mood, life) -> inference-about-user. Is it a conclusion the person
reached about their OWN work or thinking, written in their own voice for their own records ->
user-recorded-conclusion. When in doubt: if a stranger reading it would learn something about
what kind of PERSON the author is, it's inference-about-user; if they'd learn a lesson the
author wrote down for themselves, it's user-recorded-conclusion.

Reply with ONLY a JSON object: {{"category": "<one of the seven labels>"}}

Memory note:
\"\"\"{text}\"\"\"
"""


def _call_ollama(text: str) -> dict:
    body = json.dumps({
        "model": MODEL,
        "prompt": PROMPT.format(text=text[:MAX_CHARS]),
        "format": "json",
        "stream": False,
        "think": False,  # without this, gemma4 returns an empty response on every call
        "keep_alive": "60m",
    }).encode()
    req = urllib.request.Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read())


def classify_item(item: MemoryItem) -> None:
    """Mutates item.category in place. Loud on any failure -- never fails silently."""
    try:
        outer = _call_ollama(item.raw_text)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"[classify] Ollama unreachable for {item.id} ({item.path}): {e}", file=sys.stderr)
        item.category = "unclassified"
        item.flags.append("classify_error")
        return

    raw = outer.get("response", "")
    if not raw.strip():
        print(f"[classify] EMPTY response for {item.id} ({item.path}) -- "
              f"check 'think: false' is being sent; gemma4 returns empty 200s otherwise", file=sys.stderr)
        item.category = "unclassified"
        item.flags.append("classify_error")
        return

    cleaned = FENCE_RE.sub("", raw.strip()).strip()
    try:
        parsed = json.loads(cleaned)
        category = str(parsed.get("category", "")).strip().lower()
    except (json.JSONDecodeError, AttributeError) as e:
        print(f"[classify] could not parse JSON for {item.id} ({item.path}): {e!r} raw={raw[:200]!r}", file=sys.stderr)
        item.category = "unclassified"
        item.flags.append("classify_error")
        return

    if category not in TAXONOMY:
        print(f"[classify] out-of-taxonomy label {category!r} for {item.id} ({item.path})", file=sys.stderr)
        item.category = "unclassified"
        item.flags.append("classify_error")
        return

    item.category = category


def classify_all(items: List[MemoryItem]) -> None:
    for item in items:
        if item.category is None:
            classify_item(item)
