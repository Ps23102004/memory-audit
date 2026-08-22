"""Runnable self-check for flags.py -- the credential-redaction path is the
highest-severity requirement in SPEC.md, so it gets a real regression test, not just a
manual check. Run with: python3 -m memory_audit.test_flags

This caught a real bug during development: the original redact_credentials scanned
line-by-line, so the PEM private-key pattern (whose BEGIN/END markers sit on different
lines) never matched. Fixed by scanning the whole text instead of per line.
"""
from __future__ import annotations
from .models import MemoryItem
from . import flags

CREDENTIAL_SAMPLES = [
    ("AWS creds: AKIAABCDEFGHIJKLMNOP and secret in the vault", ["AKIAABCDEFGHIJKLMNOP"]),
    ("password: SupersecretPass123!", ["SupersecretPass123"]),
    ("token=ghp_1234567890abcdefghijklmnopqrstuvwxyz", ["ghp_1234567890abcdefghijklmnopqrstuvwxyz"]),
    ("jwt: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dQw4w9WgXcQ",
     ["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"]),
    ("-----BEGIN RSA PRIVATE KEY-----\nMIIBOgIBAAJBAKfakefakefakefakefakefake\n-----END RSA PRIVATE KEY-----",
     ["MIIBOgIBAAJBAKfakefakefakefakefakefake"]),
    ("slack xoxb-FAKEFAKEFAKE-notarealslacktoken", ["xoxb-FAKEFAKEFAKE-notarealslacktoken"]),
]


def test_credentials_never_survive_redaction():
    for text, must_not_appear in CREDENTIAL_SAMPLES:
        item = MemoryItem(id="t", source="test", path="t", raw_text=text)
        flags.redact_credentials(item)
        assert "credential-adjacent" in item.flags, f"not flagged: {text!r}"
        assert item.credential_locations, f"no location recorded: {text!r}"
        for secret in must_not_appear:
            assert secret not in item.raw_text, f"SECRET LEAKED after redaction: {secret!r} in {item.raw_text!r}"


def test_redaction_is_idempotent_and_clean_text_untouched():
    item = MemoryItem(id="t", source="test", path="t", raw_text="Just a normal note about Neovim.")
    flags.redact_credentials(item)
    assert item.raw_text == "Just a normal note about Neovim."
    assert item.flags == []
    assert item.credential_locations == []


def test_overshare_ignores_technical_jargon():
    # a prior keyword list used bare stems ("diagnos", "fired", "lives at") and lit up
    # on "diagnose the bug" / "the hook fired" / "the SOP lives at ~/..." -- this corpus
    # is full of that kind of engineering language, so precision matters here.
    benign = [
        "Run diagnostics to diagnose why the webhook fired twice.",
        "The SOP lives at ~/Documents/vault/SOP.md.",
        "We're carrying technical debt in the auth module.",
    ]
    for text in benign:
        item = MemoryItem(id="t", source="test", path="t", raw_text=text)
        flags.detect_overshare(item)
        assert "overshare" not in item.flags, f"false positive: {text!r}"


def test_contradiction_ignores_siblings_of_the_same_file():
    # bullets split out of one MEMORY.md must not be flagged as contradicting each other
    # just because they came from the same file and differ in content
    a = MemoryItem(id="a", source="claude_code", path="/x/MEMORY.md", raw_text="- likes tabs")
    b = MemoryItem(id="b", source="claude_code", path="/x/MEMORY.md", raw_text="- likes spaces")
    flags.detect_contradictions([a, b])
    assert "contradicted" not in a.flags and "contradicted" not in b.flags

    # but the same filename in two different locations, with different content, is a
    # legitimate candidate to surface for the user to judge
    c = MemoryItem(id="c", source="claude_code", path="/x/notes.md", raw_text="prefers dark mode")
    d = MemoryItem(id="d", source="claude_code", path="/y/notes.md", raw_text="prefers light mode")
    flags.detect_contradictions([c, d])
    assert "contradicted" in c.flags and "contradicted" in d.flags


def run_all():
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"ok  {t.__name__}")
    print(f"{len(tests)} checks passed")


if __name__ == "__main__":
    run_all()
