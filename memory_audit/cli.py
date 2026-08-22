"""memory-audit scan | serve, with --no-llm / --json / --redacted / --fixture / --port."""
from __future__ import annotations
import argparse
import json
import sys
import urllib.error
import urllib.request
from collections import Counter

from .models import TAXONOMY
from .pipeline import collect_and_process


def _print_summary(items) -> None:
    print(f"{len(items)} items")
    by_source = Counter(it.source for it in items)
    by_category = Counter(it.category for it in items)
    flag_counts = Counter(f for it in items for f in it.flags)
    print("by source:   " + ", ".join(f"{k}={v}" for k, v in sorted(by_source.items())))
    print("by category: " + ", ".join(f"{k}={v}" for k, v in sorted(by_category.items())))
    if flag_counts:
        print("flags:       " + ", ".join(f"{k}={v}" for k, v in sorted(flag_counts.items())))
    cred = sum(1 for it in items if it.credential_locations)
    if cred:
        print(f"credential-adjacent values found (never shown): {cred} item(s)")


def _ollama_reachable() -> bool:
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2)
        return True
    except (urllib.error.URLError, OSError):
        return False


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="memory-audit")
    sub = p.add_subparsers(dest="command", required=True)

    for name in ("scan", "serve"):
        sp = sub.add_parser(name)
        sp.add_argument("--no-llm", action="store_true", help="skip classification; rule-based flags only")
        sp.add_argument("--fixture", action="store_true", help="use the synthetic demo profile instead of real sources")
        sp.add_argument("--only", choices=TAXONOMY, metavar="CATEGORY",
                         help=f"show only one category ({', '.join(TAXONOMY)})")
        if name == "scan":
            sp.add_argument("--json", action="store_true")
            sp.add_argument("--redacted", action="store_true", help="drop raw text for sensitive/overshare/credential items")
        if name == "serve":
            sp.add_argument("--port", type=int, default=8765)

    args = p.parse_args(argv)

    if not args.no_llm and not _ollama_reachable():
        print("Ollama isn't reachable at 127.0.0.1:11434 -- rerun with --no-llm, "
              "or start Ollama first. Continuing with items unclassified.", file=sys.stderr)

    items = collect_and_process(no_llm=args.no_llm, fixture=args.fixture)
    if args.only:
        items = [it for it in items if it.category == args.only]

    if args.command == "scan":
        if getattr(args, "json", False) or getattr(args, "redacted", False):
            print(json.dumps([it.to_dict(redacted=args.redacted) for it in items], indent=2))
        else:
            _print_summary(items)
    else:
        from .server import serve
        serve(items, port=args.port)


if __name__ == "__main__":
    main()
