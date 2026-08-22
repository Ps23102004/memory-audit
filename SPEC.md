# memory-audit — spec

**See everything AI has stored about you. Correct it. Own it.**

Your assistants remember you. ChatGPT has a memory list. Claude has project
memory. Claude Code writes memory files. Cursor keeps rules. Each is a separate
walled box, most are hard to review, and none let you see the whole picture of
what machines believe about you.

`memory-audit` reads them all, shows you one unified profile, flags what's stale
or wrong or more personal than you realised, and lets you correct and export.
Entirely on your machine.

## Why this doesn't exist

mem0 (63.7k★) and Letta (24.3k★) own AI memory — **for developers building
agents**. They are infrastructure. Nobody built the consumer-facing question:
*what does the AI think it knows about me, and is any of it wrong?*

Searching for it returns nothing. It sits directly adjacent to an 88k-star
category, and it's unclaimed.

## The emotional hook

The demo is scrolling through your own machine-held profile and finding
something you didn't expect. Surprise is the product. Design for that moment —
it should feel like opening a file someone else kept on you.

## Sources (v1)

Read-only. Never mutate the originals; corrections write to an overlay.

| Source | Where |
|---|---|
| Claude Code memory | `~/.claude/projects/*/memory/*.md` + `MEMORY.md` |
| CLAUDE.md files | `~/.claude/CLAUDE.md`, per-project `CLAUDE.md` |
| ChatGPT export | user-supplied `conversations.json` / memory export |
| Claude export | user-supplied data export |
| Cursor rules | `.cursorrules`, `.cursor/rules/*` |
| Local vaults | opt-in directory (e.g. an Obsidian folder) |

Sources are pluggable — one small module per source, each returning a common
`MemoryItem`. Adding a source must never require touching the core.

## What it does with them

**Classify** each item (local model, fixed taxonomy — never free-form):
`fact` · `preference` · `inference-about-user` · `user-recorded-conclusion` · `project` ·
`credential-adjacent` · `sensitive`

The interesting one is **`inference-about-user`** — something the AI concluded
*about you* that you never stated: a read on your skill level, habits, mood,
circumstances, or relationships, pieced together from indirect evidence. That's
the category people react to — "wait, it thinks *that* about me?"

That's a different thing from **`user-recorded-conclusion`**: a finding, law,
lesson, or decision *you* reached and asked to have written down. It's your own
thinking in your own voice — still a conclusion, not a bare fact, but not
something the assistant worked out about you either. Conflating the two turns
the headline feature into a mislabel on any corpus that's mostly the user's own
notes (engineering laws, project retros, decisions) rather than a personal
profile.

**Flag**, deterministically where possible:
- `stale` — superseded by a newer item (date-aware, not guessed)
- `contradicted` — two items disagree; show both, let the user judge
- `overshare` — health, finances, relationships, location, employment details
- `credential-adjacent` — anything resembling a key, token, or password.
  **Never render the value.** Show only that it exists and where.
- `unverifiable` — an `inference-about-user` with no stated source. (Doesn't
  apply to `user-recorded-conclusion`: the user is the source, by definition.)

**Let the user act**: keep · correct · redact · delete-from-source (with an
explicit confirmation naming the file). Corrections live in an overlay file, so
a bad call is always reversible and the source of truth stays intact.

## Architecture

```
sources/*  →  normalize  →  classify (local 2B)  →  flag (deterministic)  →  UI
                                                          ↓
                                              overlay.json (user decisions)
```

**Classification is the only model call.** Staleness, contradiction and
credential detection are date math, string comparison, and regex — never a model
call for something a rule does reliably.

**Runs on `gemma4:e2b-mlx`.** Short input per item, fixed label set, hundreds of
tiny calls — the shape a 2B is good at.

## Privacy (a feature, enforced in code)

- No network calls except localhost Ollama. Verifiably offline.
- Credential-adjacent values are never displayed, never logged, never sent to the
  model — only their location is shown.
- Nothing is written outside the overlay unless the user explicitly deletes from
  a source, and that action names the exact file first.
- `--no-llm` works with rules alone: fewer classifications, still useful.

## Frontend — Apple Glass

Local web UI, single page, served from the backend on localhost.

- **Liquid glass**: layered translucency, backdrop blur, depth through
  z-stacking and shadow rather than borders. Specular edge highlights.
- Continuous rounded corners, generous spacing, restrained type.
- **Dark-first**, light supported.
- The profile reads as a stack of glass cards over a soft gradient. Flags are
  colour-coded but never shouty — this is a document about you, not a dashboard.
- Motion: subtle, spring-based, never decorative. Cards settle; they don't bounce.

Accessibility is not optional: real contrast against the blur, keyboard
navigation, honour `prefers-reduced-motion` and `prefers-reduced-transparency`.

## Deliverables

- `memory-audit scan` → terminal summary
- `memory-audit serve` → the glass UI at localhost
- `--json` export, `--redacted` export (safe to share)
- Ships a synthetic fixture profile so it is demoable without real data

## Honesty requirements

- Never claim completeness. It reads the sources it knows about; others exist.
- An `inference-about-user` is the model's reading of the text, not proof the
  assistant "believes" it or ever acted on it. Word it that way in the UI —
  overclaiming here is the failure mode that would make this tool untrustworthy.
- Show the raw source text behind every item. The user must be able to check the
  tool, not just trust it.
