# Task 01 - Seed the engine package from the verified POC baseline

Status: NOT STARTED. Ready once the user approves `MIGRATION_INVENTORY.md`.
Milestone: M1 (seed). Lead: one agent; at most one worker for test porting.

## Objective

Create the product's Python package from the POC at commit `5eb5699`
(implementation hash `43120761b0b181ad94dcf2e0fde239ff0de554975dbd814252b5b9a42104a1f2`),
following the COPY, COPY-REDUCE and EXTRACT dispositions, with the copied
unit tests passing and seed provenance recorded. No behavior change inside the
regression boundary.

## Dependencies

- User approval of `MIGRATION_INVENTORY.md` (decision 1 in `STATE.md`).
- Decision on the three client-derived test fixtures (decision 2). Until
  decided, exclude them: skip `JanusHendersonQuoteGateFixtureTest` and the two
  word-box tests with a visible skip reason, and do not copy the JSON files.
- Python 3.11 available for the product venv (POC uses 3.11.15; system
  `python3` is 3.9 and is not acceptable).

## Scope

1. Repository layout: `src/marketsrecon/` package (or keep `src/` flat if the
   user prefers; record the choice), `prompts/`, `taxonomy/`, `tests/`,
   `requirements.txt` pinned from `requirements.remote-lock.txt`, optional
   extras for playwright, URL ingestion and python-docx, `README.md` with
   setup and test commands.
2. Copy the COPY and COPY-REDUCE modules listed in `MIGRATION_INVENTORY.md`
   section 1 (`schemas`, `taxonomy`, `csvio`, `commentary`, `confidence`,
   `provenance`, `ingest`, `pdfinventory`, `pagecheck`, `llm`,
   `sharedevidence`, `assemble`, `run`, `reconcile`, `export`, `summarize`,
   `preflight`), fixing import paths only.
3. Extract the shared helpers into new common modules: `normalize`
   (`normalize_firm`, `leaf_key`, `leaf_tokens`, `token_overlap`), `rows`
   (`Row`, `load_rows`), `engine_settings` (`resolve_engine_settings`, one
   `resolve_model`, public `extract_json`). Update every consumer. Do not
   copy `eval.py`, `crosscheck.py`, `scout.py` or `datefill.py`.
4. Reduce `run.py` and `preflight.py` only as far as removing references to
   POC-only files (`prev-excel/pilot.csv`, `Target Ingestion List.csv`,
   `pilot`/`target` aliases). Keep every default model, threshold and prompt.
5. Copy the 13 COPY prompts plus `REGISTRY.md`; copy the locked taxonomy.
   Verify each copied prompt and the taxonomy against the 12-hex prefixes in
   `MIGRATION_INVENTORY.md` section 2 and record the check output.
6. Copy the COPY tests and the modified tests listed in section 4, plus
   `printed_page.pdf`. Replace the POC-file-dependent inputs in
   `test_preflight.py` and `test_ingest.py` with synthetic CSVs.
7. Add `SEED_PROVENANCE.md`: POC commit, implementation hash, per-file POC
   hashes of everything copied, the date, and the list of files deliberately
   not copied with their dispositions.
8. Re-create the two POC hooks as product settings: block AI self-attribution
   in commit messages; require the venv for Python commands.

## Acceptance checks

- `.venv/bin/python -m pytest` passes with zero failures; skipped tests are
  listed with reasons in the completion evidence.
- `tests/test_model_matrix.py` still asserts the qv3 model matrix for every
  seeded tool (analyze codex/gpt-6.1-sol/high, checker claude/claude-opus-5-5/high,
  arbiter claude/claude-haiku-5-5/high, visual codex/gpt-6-luna/high,
  shared-evidence claude/claude-opus-5-5/medium, reconcile claude/claude-opus-5-5/medium,
  preflight claude/claude-sonnet-5-5/low, digest and firm pages pinned sonnet).
- A hash script shows every copied prompt and the taxonomy match the POC
  prefixes; `SEED_PROVENANCE.md` contains the full hashes.
- `python -m <package>.run --help`, `.reconcile --help`, `.export --help`,
  `.pagecheck --help`, `.pdfinventory --help`, `.summarize --help` run without
  importing deferred modules.
- `git grep -n "client-runs\|prev-excel\|runs/pilot"` returns nothing in
  the source tree.
- Independent review by the other tool of the extraction diff (pure move,
  no logic change).

## Excluded

- Any model call, control run or fixture retrieval.
- Behavior changes, prompt edits, threshold or model changes.
- The API adapter, job state, usage capture (tasks 03 and M3).
- Porting `scout`, `datefill`, `crosscheck` report, `eval` CLI.
- Remote repository creation, pushing, CI configuration.

## Completion evidence

(to be filled by the executing agent: commands run, test summary, review
findings and resolution, commit hashes)
