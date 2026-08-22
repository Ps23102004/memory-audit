# memory-audit

**See everything AI has stored about you. Correct it. Own it.**

Your assistants remember you. ChatGPT has a memory list. Claude has project memory.
Claude Code writes memory files. Cursor keeps rules. Each is a separate walled box,
most are hard to review, and none let you see the whole picture of what machines
believe about you. `memory-audit` reads them all, shows you one unified profile,
flags what's stale, contradicted, or more personal than you realized, and lets you
correct or delete — entirely on your machine.

## The problem

Every AI tool that "remembers" you keeps that memory in its own product, in its own
format, reviewable (if at all) only through its own UI. There is no single place to
ask "what does the sum of these tools think it knows about me, and is any of it
wrong, stale, or something I'd rather it forgot?"

## Why this doesn't already exist

mem0 (63.7k★) and Letta (24.3k★) own the "AI memory" space — but as **infrastructure
for developers building agents**, not a consumer-facing audit of what's already been
recorded. Searching for the consumer angle turns up nothing. It sits directly
adjacent to an ~88k-star category and is unclaimed.

## How it works

```
sources/*  ->  normalize  ->  classify (local 2B)  ->  flag (deterministic)  ->  UI
                                                            |
                                                overlay.json (user decisions)
```

- **Sources are read-only and pluggable.** v1 ships readers for Claude Code memory
  (`~/.claude/projects/*/memory/*.md`, `MEMORY.md`), `CLAUDE.md` files, Cursor rules,
  and user-supplied ChatGPT/Claude exports. Originals are never mutated.
- **Classification is the only model call** — a fixed taxonomy (`fact`,
  `preference`, `inference-about-user`, `user-recorded-conclusion`, `project`,
  `credential-adjacent`, `sensitive`), run locally on `gemma4:e2b-mlx`. Short input
  per item, hundreds of tiny calls — the shape a 2B is good at.
- **Flagging is deterministic** — staleness, contradiction, and credential detection
  are date math, string comparison, and regex, never a model call for something a
  rule does reliably.
- **Corrections write to an overlay, never the source.** `keep` / `correct` /
  `redact` / `delete-from-source` (the last requires typing the exact file path back
  to confirm) — a bad call is always reversible.

The one taxonomy split worth calling out: `inference-about-user` (the assistant
concluded something about you, unprompted) is a distinct category from
`user-recorded-conclusion` (you reached a conclusion yourself and wrote it down).
Conflating them turns the tool's headline feature into a mislabel on any corpus
that's mostly the user's own notes rather than a personal profile.

## Install

No dependencies to install — the backend is pure Python standard library. You need:

- Python 3.10+
- A local [Ollama](https://ollama.com) server (`ollama pull gemma4:e2b-mlx`, or any
  compatible small model) for classification — optional if you run `--no-llm`

```bash
git clone <this-repo>
cd memory-audit
./memory-audit scan          # or: python3 -m memory_audit.cli scan
```

## Usage

```bash
./memory-audit scan                    # terminal summary of every source
./memory-audit scan --json             # structured export
./memory-audit scan --redacted         # export with sensitive/overshare/credential text stripped
./memory-audit scan --no-llm           # rule-based flags only, no model call, no Ollama needed
./memory-audit scan --fixture          # run against the shipped synthetic demo profile, not real data
./memory-audit scan --only credential-adjacent
./memory-audit serve                   # local web UI at http://127.0.0.1:8765
```

## Measured results

Run against the author's own real 233-item corpus (`gemma4:e2b-mlx`, `think: false`,
live scan): **233 items classified in 306.1 seconds, 0 classify errors.**

- `inference-about-user`: **0 items.** That's a truthful zero, not a tuned-until-it-
  hits miss — this particular corpus is engineering notes, not a personal profile,
  and nothing in it is the assistant reading something indirect about the person. A
  tool that always finds *something* in this category on every corpus would be the
  one to distrust.
- **Known limitation:** ~13% of the user's own recorded conclusions land in
  `project` instead of `user-recorded-conclusion` (confirmed on one file family: 10
  of 69 similarly-styled files misclassified). Hand inspection found this correlates
  almost perfectly with the source file's own YAML frontmatter `type:` field — the
  2B appears to echo that field rather than judging the item's actual content.
  Flagged as a follow-up, not silently patched.
- `contradicted`: 23 items, unchanged from the deterministic-pass baseline (that
  detector never touches the model).

## Limitations

- Reads the sources it knows about; others (Cursor's newer memory formats, other
  assistants) exist and aren't covered.
- Classification quality depends entirely on the local model you point it at; the
  numbers above are for `gemma4:e2b-mlx` specifically, not a general claim.
- `--no-llm` mode gets you staleness/contradiction/credential flags but no category
  classification — useful, but a smaller tool than the full pipeline.

## Honesty

An `inference-about-user` flag is the model's reading of the text — it is not proof
the assistant "believes" it or ever acted on it, and the UI says so rather than
implying otherwise. Credential-adjacent values are never displayed, logged, or sent
to the model; only their location is shown. Every flagged item shows its raw source
text so you can check the tool's judgment yourself rather than just trust it.

## License

MIT — see [LICENSE](LICENSE).
