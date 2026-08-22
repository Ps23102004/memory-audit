"""Source registry. Each module exposes collect() -> list[MemoryItem] and describe() -> str.
Adding a source is one module + one line here; core (pipeline/classify/flags) never changes."""
from . import claude_code, claude_md, cursor_rules, chatgpt_export, claude_export, fixture

REGISTRY = {
    "claude_code": claude_code,
    "claude_md": claude_md,
    "cursor_rules": cursor_rules,
    "chatgpt_export": chatgpt_export,
    "claude_export": claude_export,
    "fixture": fixture,
}
