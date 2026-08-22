"""Runs sources -> credential redaction -> classify -> deterministic flags -> overlay,
in that exact order (redaction before classify is the one order-dependency that must
never move). One function so `scan` and `serve` do exactly the same thing."""
from __future__ import annotations
import sys
import time
from typing import List, Optional

from . import flags, overlay
from .models import MemoryItem
from .sources import REGISTRY


def collect_and_process(no_llm: bool = False, fixture: bool = False,
                         sources: Optional[List[str]] = None) -> List[MemoryItem]:
    names = ["fixture"] if fixture else (sources or [n for n in REGISTRY if n != "fixture"])
    items: List[MemoryItem] = []
    for name in names:
        mod = REGISTRY[name]
        try:
            got = mod.collect()
        except NotImplementedError as e:
            print(f"[{name}] {e}", file=sys.stderr)
            continue
        items.extend(got)

    flags.redact_pass(items)  # must happen before any item can reach the model

    if not no_llm:
        from . import classify
        t0 = time.time()
        classify.classify_all(items)
        print(f"[classify] {len(items)} items in {time.time() - t0:.1f}s", file=sys.stderr)
    else:
        for it in items:
            if it.category is None:
                it.category = "unclassified"

    flags.deterministic_pass(items)
    overlay.apply(items)
    return items
