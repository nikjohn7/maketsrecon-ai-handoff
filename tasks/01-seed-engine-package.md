# Task 01 - Seed the engine package from the verified POC baseline

Status: READY. Inventory approved 2026-10-26; brief amended 2026-10-26 after
independent review (resource roots, dependencies, content boundary, test
discovery).
Milestone: M1 (seed). Lead: one agent; at most one worker for test porting.

## Objective

Create the product's Python package from the POC at commit `5eb5699`
(implementation hash `43120761b0b181ad94dcf2e0fde239ff0de554975dbd814252b5b9a42104a1f2`),
following the COPY, COPY-REDUCE and EXTRACT dispositions, with the copied
unit tests passing and seed provenance recorded. No behavior change inside the
regression boundary.

## Dependencies

- `MIGRATION_INVENTORY.md` approved (done 2026-10-26).
- Fixture decision (done): do not copy the two word-box JSON files or the
  Janus Henderson excerpt. Rewrite those tests with synthetic data where
  practical; otherwise skip them with a visible reason naming the excluded
  fixture.
- Python 3.11 available for the product venv (POC uses 3.11.15; system
  `python3` is 3.9 and is not acceptable).

## Scope

1. Repository layout: `src/marketsrecon/` package with `prompts/` and
   `taxonomy/` as package data, `tests/unit/`, `tests/regression/` (empty
   until task 02), a `pyproject.toml` that installs the package in editable
   mode (`pip install -e .[dev]`), `requirements.txt` pinned from
   `requirements.remote-lock.txt`, `README.md` with setup and test commands.
   Dependencies: keep every POC runtime dependency required at seed
   (pdfplumber, requests, trafilatura, htmldate, python-docx, openpyxl);
   `ingest.py` imports the URL stack at module load, so optional extras and
   lazy imports are deferred to the ingest reduction task. Playwright is a
   dev extra only. The test install is the full set.
2. Copy the COPY and COPY-REDUCE modules listed in `MIGRATION_INVENTORY.md`
   section 1 (`schemas`, `taxonomy`, `csvio`, `commentary`, `confidence`,
   `provenance`, `ingest`, `pdfinventory`, `pagecheck`, `llm`,
   `sharedevidence`, `assemble`, `run`, `reconcile`, `export`, `summarize`,
   `preflight`). Permitted changes: import paths; the twelve
   `PROJECT_ROOT = Path(__file__).resolve().parents[1]` resource roots and
   the prompt/taxonomy path constants (run, summarize, reconcile, preflight,
   sharedevidence, taxonomy, ingest, provenance and the extracted modules)
   must be re-pointed through one `resources` helper that resolves the
   package's `prompts/` and `taxonomy/` directories; `provenance.TRACKED_GLOBS`
   and its taxonomy path follow the new layout. No other logic changes.
3. Extract the shared helpers into new common modules: `normalize`
   (`normalize_firm`, `leaf_key`, `leaf_tokens`, `token_overlap`), `rows`
   (`Row`, `load_rows`), `engine_settings` (`resolve_engine_settings`,
   `resolve_model`, public `extract_json`). Update every consumer. The
   private `_resolve_model` copies differ in signature and defaults per
   stage: preserve each stage's default behavior (covered by
   `test_model_matrix.py`), do not unify defaults. Do not copy `eval.py`,
   `crosscheck.py`, `scout.py` or `datefill.py`.
4. Reduce `run.py` and `preflight.py` only as far as removing references to
   POC-only files (`prev-excel/pilot.csv`, `Target Ingestion List.csv`,
   `pilot`/`target` aliases). Keep every default model, threshold and prompt.
5. Copy the 13 COPY prompts plus `REGISTRY.md`; copy the locked taxonomy.
   Verify each copied prompt and the taxonomy against the 12-hex prefixes in
   `MIGRATION_INVENTORY.md` section 2 and record the check output.
6. Copy the COPY tests and the modified tests listed in section 4, plus
   `printed_page.pdf`. Replace the POC-file-dependent inputs in
   `test_preflight.py` and `test_ingest.py` with synthetic CSVs.
   Content boundary (decided 2026-10-26): tests built from documents or run
   outputs are not copied as they stand. That covers
   `JanusHendersonQuoteGateFixtureTest`, `Pilot05RescoreTest` (values
   reconstructed from `runs/pilot-05/output.csv`) and the two word-box JSON
   fixtures. Rewrite each with synthetic text that exercises the same code
   path, or skip with a reason naming the excluded source. `prompts/brain.md`
   is an approved engine asset under plan section 4 ("copy the agreed
   modules, prompts, taxonomy") and is copied hash-identical; any future
   change to its examples is a prompt-policy change handled in its own task.
7. Pytest configuration: `pytest` with no arguments collects `tests/unit`
   only. `tests/regression` runs only when named explicitly and errors (never
   skips) when `MR_POC_ROOT` is unset.
8. Add `SEED_PROVENANCE.md`: POC commit, implementation hash, per-file POC
   hashes of everything copied, the date, and the list of files deliberately
   not copied with their dispositions.
9. Re-create the two POC hooks as product settings: block AI self-attribution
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
- `python -m marketsrecon.run --help` and the reconcile, export, pagecheck,
  pdfinventory, preflight and summarize entry points run from an installed
  package in a fresh venv outside the repo directory, without importing
  deferred modules.
- Resource loading test: from that installed package, `Taxonomy` loads 396
  leaves, every prompt path constant resolves to an existing file, and
  `provenance.collect()` hashes the package's prompts and taxonomy.
- `git grep -n "client-runs\|prev-excel\|runs/pilot" -- src tests` returns
  nothing.
- `pytest` (unit only) passes; `pytest tests/regression` with `MR_POC_ROOT`
  unset exits non-zero with the unavailable message (empty suite at this
  point, so the guard is a conftest check).
- Independent review by the other tool of the extraction diff (pure move,
  no logic change).

## Excluded

- Any model call, control run or fixture retrieval.
- Behavior changes, prompt edits, threshold or model changes.
- The API adapter, job state, usage capture (tasks 03 and M3).
- Packaging, Dockerfile, dashboard (later milestones).
- Porting `scout`, `datefill`, `crosscheck` report, `eval` CLI.
- Remote repository creation, pushing, CI configuration.

## Completion evidence

(to be filled by the executing agent: commands run, test summary, review
findings and resolution, commit hashes)
