# QUALITY-LOG

## Model routing for this build

Built by Sonnet 5, writing the backend and frontend directly rather than delegating
implementation to a local/cheaper model. Reasoning (fit-first, per routing rules): the
backend's hard parts are security- and correctness-critical (credential redaction --
the spec's highest-severity requirement, the documented `think:false` landmine, JSON
parsing off a small model, never-leave-127.0.0.1 networking) and the frontend is
explicitly the taste-critical piece ("this is the portfolio piece. Invest here."). The
full design was already worked out before any code was written, so handing it to a
local model as a spec would have cost more in round-trips than it saved -- there was no
genuinely independent, bulk, low-stakes slice of this build to delegate. The one place a
local model is actually "doing bulk work where it fits" is exactly where SPEC.md put it:
`classify.py` calling `gemma4:e2b-mlx` once per memory item at scan time. That is logged
below.

## gemma4:e2b-mlx classification quality -- BLOCKED, not run against real data

Ollama's `serve` process is up on 127.0.0.1:11434, but its configured `OLLAMA_MODELS`
directory points at an external volume that is not mounted on this machine right now
(`diskutil list external` shows nothing attached). Every call fails the same way:

```
$ curl :11434/api/tags       -> 500 {"error":"mkdir /Volumes/...: permission denied..."}
$ curl :11434/api/generate   -> 404 {"error":"model 'gemma4:e2b-mlx' not found"}
```

This is an environment/hardware condition (the drive isn't plugged in), not something to
fix by touching the Ollama LaunchAgent or running `brew services` -- both are off-limits
per standing instructions. **No real classification quality data exists yet.** To get
it: mount the external volume (or repoint `OLLAMA_MODELS` at a local path with the
model pulled), then run:

```
./memory-audit scan --json > /tmp/scan.json   # no --no-llm
```

and log here: category distribution, `[classify]` stderr line count (parse/empty-
response failures), wall time for 233 items, and a handful of spot-checked
classifications for sanity (especially whether `inference` vs `fact` looks right, since
that distinction is entirely the model's judgment call).

**What *was* verified without a live model** -- `classify.py`'s parsing/handling logic,
exercised with a monkeypatched `_call_ollama`:
- ` ```json ` fence stripping before `json.loads` -- works.
- Out-of-taxonomy label from the model -> `category="unclassified"`, `classify_error`
  flag, loud stderr line naming the item and the bad label -- works.
- Empty `"response"` field (the exact shape of the undocumented `think:false` bug) ->
  same loud-failure path, with a stderr message that names the fix -- works.
- `"think": false` is present in the actual outgoing request body (grepped, not assumed).

Also exercised for real against the live (but model-less) Ollama process: with Ollama
reachable but the model 404ing, `classify_all` correctly logged one stderr line per item
and marked all 13 fixture items `unclassified` / `classify_error` rather than hanging,
crashing, or silently mislabeling anything.

## Bugs a self-check caught before they reached the report

None of these were found by inspection -- all four came out of actually running the
pipeline against the fixture and the real 233-item corpus and looking hard at the
numbers before trusting them.

1. **Credential redaction missed multi-line secrets.** The first version of
   `redact_credentials` scanned line-by-line, so the PEM-private-key pattern (whose
   `BEGIN`/`END` markers sit on separate lines) could never match -- a real leak path for
   the single highest-severity requirement in the spec. Caught by
   `memory_audit/test_flags.py::test_credentials_never_survive_redaction`. Fixed by
   scanning the whole item text instead of per line. Now covered by a standing
   regression test (`python3 -m memory_audit.test_flags`).
2. **Overshare keywords collided with engineering jargon.** Stems like `"diagnos"`,
   `"fired"`, `"lives at"` lit up 60 of 233 real items -- all false positives ("diagnose
   the bug", "the hook fired", "the SOP lives at ~/..."), because this corpus is
   software-engineering notes, not personal chat. Narrowed every keyword to a
   multi-word, personal-disclosure-shaped phrase; real corpus now flags 0 overshare
   items (correctly -- these are work notes) and the fixture's 3 synthetic
   personal-disclosure items still trigger correctly.
3. **Contradiction topic-key over-stripped digits.** The original "strip trailing
   digits" regex ate any 4+ digit run anywhere in a filename, so
   `project-tile-a1b2c3d-shard-usage-restate.md` and
   `project-tile-e4f5g6h-puzzle-solving.md` (two unrelated tiles) collapsed to the same
   topic key and got falsely cross-flagged. Fixed to only strip a trailing pure-numeric
   `-digits` suffix (an actual date/version marker), not digits embedded in a token.
4. **Contradiction heuristic flagged a file's own bullets against each other.**
   `MEMORY.md` gets split into ~10 items (one per top-level bullet); before a fix, they
   all shared the same topic key (the shared file path) and any two with different text
   got flagged `contradicted` against each other -- 6/13 fixture items lit up. Fixed by
   requiring a contradiction pair to come from two *different* file paths sharing a
   basename (the real target: same-named files in different locations, e.g. two
   `MEMORY.md`s under different project namespaces, or global vs. per-project
   `CLAUDE.md`), not sibling bullets from one file.

All four are covered by `memory_audit/test_flags.py` (`python3 -m
memory_audit.test_flags`, 4/4 passing) so a regression shows up immediately rather than
as a silent trust erosion later.

## Known, accepted noise

`contradicted` still fires on every `CLAUDE.md` pair (global vs. per-project) purely
because they share a basename and differ in content -- structurally correct per the
heuristic's design (same filename, different location, different content -> let the user
judge), but expected to be a near-constant false alarm for that specific pair type since
global and per-project CLAUDE.md are *supposed* to differ. Left as-is: spec's own
language for this flag is "show both, let the user judge," and the alternative (special-
casing the string "CLAUDE.md") felt like overfitting one file name rather than fixing the
heuristic. Worth revisiting if it turns out to be annoying in practice.

## Taxonomy fix: `inference` split into `inference-about-user` / `user-recorded-conclusion`

`inference` (fixed 2026-08-22) conflated two very different things: "the assistant concluded
this about the user, unprompted" (the spec's emotional hook) vs. "the user reached this
conclusion themselves and wrote it down" (their own notes). Running the tool against the
author's real 233-item corpus made this obvious: all 13 `inference` items were law-style notes from one private project --
the user's own engineering conclusions -- not the AI reading anything about the person. Split
into `inference-about-user` and `user-recorded-conclusion` (`models.py` TAXONOMY,
`classify.py` PROMPT with one worked example per category, `flags.py::detect_unverifiable`
now scoped to `inference-about-user` only since a user-recorded-conclusion is inherently
self-sourced). `SPEC.md` and the UI's category CSS classes updated to match.

**Real-data verification (gemma4:e2b-mlx, `think: false`, live scan, 233 items, 306.1s, 0
classify errors):**

```
project=143, user-recorded-conclusion=89, credential-adjacent=1
flags: contradicted=23 (unchanged from baseline -- deterministic pass untouched)
```

- All 13 originally-flagged `inference` items (and the rest of the 69 `project-law-*` files)
  landed correctly: 59/69 in `user-recorded-conclusion`, matching the four items named in the
  bug report (`project-law-construction-trilemma`,
  `project-law-recognition-requires-costly-application`, `project-never-generalise-a-ceiling`,
  `feedback-example-delegate-ergonomics`) -- confirmed by direct lookup.
- `inference-about-user`: **0 items.** Legitimately zero -- this corpus is engineering notes,
  not a personal profile, and nothing in it is the assistant concluding something about the
  person from indirect evidence. A truthful zero, not a tuned-until-it-hits miss.
- 10/69 `project-law-*` files landed in `project` instead of `user-recorded-conclusion` -- hand
  inspection found this correlates almost perfectly with the source file's own YAML
  frontmatter `type:` field (8/10 mismatches have `type: project` or `type: reference`; every
  correctly-classified law file has `type: feedback`). Looks like frontmatter leakage into the
  classifier, independent of this taxonomy change -- flagged as a separate follow-up rather
  than fixed here (see spawned task: strip/de-emphasize YAML frontmatter before the
  classification prompt).
- One run mid-development hit `curl: Connection refused` on ~130/233 items when the Ollama
  daemon dropped mid-scan (not touched by this session -- came back on its own). Re-ran clean
  after confirming Ollama was healthy again; 0 errors on the reported run above.
