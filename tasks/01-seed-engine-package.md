# Task 01 - Seed the engine package from the verified POC baseline

Status: COMPLETE - 2026-10-27. All required seed acceptance checks passed;
independent review findings resolved. Inventory approved 2026-10-26; brief
amended after review for resource roots, dependencies, content boundary and
test discovery.
Milestone: M1 (seed). Lead: one agent, authorized to create sub-agents as
needed for bounded independent subtasks. Follow the shared delegation rules:
at most two workers under the lead, one level of delegation, clear file
ownership and separate branches/worktrees for parallel writing. Every
sub-agent must use `gpt-6.1-sol` with `medium` reasoning only. The lead owns
integration and final validation.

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

Completed 2026-10-27 (Australia/Melbourne). This completes task 01 only,
not the remaining M1 regression, recording or control-run work.

### Dependencies and boundary

- Approved migration inventory and fixture decision confirmed before seeding.
- Created a separate product venv with Python 3.11.15 from
  `/Users/nikhil/.local/share/uv/python/cpython-3.11-macos-aarch64-none/bin/python3.11`.
- Recomputed the POC baseline from exact Git objects at `5eb5699`, and
  compared all 39 implementation inputs with the current read-only tree:
  `43120761b0b181ad94dcf2e0fde239ff0de554975dbd814252b5b9a42104a1f2`.
- Verified all 199 reference files and 32 intake documents against
  `reference/qv3_reference.json` in place. POC HEAD stayed
  `b4194044e9045a61265def9fe49661f130ef6416`; its Git working tree stayed clean.
- No model, paid control, fixture retrieval, remote creation, push or deployment.

### Implementation and scope notes

- Seeded the 18 package files (including the package marker), 13 runtime
  prompts, prompt registry, locked taxonomy, dependency lock and approved
  unit tests; added the four common/resource helpers and product setup files.
  Full original source hashes for 54 copied files and six extracted-source
  mappings are in `SEED_PROVENANCE.md`.
- The unit model-matrix test lives at `tests/unit/test_model_matrix.py`, as
  required by the task's package layout. Every seeded stage retains its
  defaults; deferred-tool assertions were removed.
- Both document-derived word-box cases, the source excerpt, saved-run rescore
  and POC source-list dependencies were replaced with synthetic inputs.
  No excluded fixture was copied and no test needed a skip. The stale fixture
  decision in `AGENTS.md` was aligned with the existing plan section 4 decision.
- Scope conflict resolved: baseline `REGISTRY.md` contained a historical run
  path forbidden by the required source scan. As a non-runtime catalog, it
  received the inventory-required product note and a descriptive replacement
  for that one local link. Original and product catalog hashes are recorded;
  all 13 runtime prompts and the taxonomy remain byte-identical. Independent
  review approved this catalog-only adjustment.
- The locked CSV retains its original CRLF bytes. `.gitattributes` preserves
  those bytes and permits their existing line endings in whitespace checks.
- Relative operational paths use the invocation directory; prompt/taxonomy
  resources and provenance use the package directory, including wheel installs.

### Commands and results

All commands ran from the product root unless stated otherwise.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pip install -e '.[dev]'` | PASS: full editable test install, including every required runtime dependency and Playwright as dev-only; pins match the POC lock. Dependency downloads required network access and completed. |
| `.venv/bin/python -m pip check` | PASS: no broken requirements. |
| `.venv/bin/python -m pytest` | PASS: 478 tests; zero failures and zero skips. Default discovery collected `tests/unit` only. |
| `.venv/bin/python -m pytest -q` | PASS: `478 passed, 460 subtests passed in 2.31s`. |
| `.venv/bin/python -m pytest tests/unit/test_model_matrix.py tests/unit/test_export.py` | PASS: 19 tests. Shared-evidence defaults are also asserted in `test_sharedevidence.py`. |
| `.venv/bin/python -m pytest tests/unit/test_provenance.py tests/unit/test_agent_policy.py` | PASS: 18 tests, independently repeated by reviewer. |
| `.venv/bin/python scripts/check_seed_assets.py` | PASS: 13 runtime prompts and taxonomy match full POC hashes and inventory prefixes; documented product catalog hash matches. Output prefixes listed below. |
| `env -u MR_POC_ROOT .venv/bin/python -m pytest tests/regression` | PASS (expected failure): exit 4, `ERROR: qv3 reference unavailable: set MR_POC_ROOT to the unchanged POC checkout`. |
| `.venv/bin/python /private/tmp/marketsrecon-task01-verify-source.py` | PASS: 199 reference hashes, 32 intake-document hashes, POC HEAD/clean tree and all 39 implementation inputs unchanged. Temporary read-only verifier, using the recorded reference manifest and baseline hashes; no artifact copying. |
| `git grep -n "client-runs\|prev-excel\|runs/pilot" -- src tests` | PASS: no output, exit 1 (no matches), checked after staging. |
| `git diff --cached --check` | PASS after preserving locked CSV bytes with its file attribute. |
| `git worktree list` and `git branch --show-current` | PASS: only the primary product worktree remains, on `main`, before committing. |

Asset-check output (full hashes are retained in `SEED_PROVENANCE.md`):

```text
analyze_chunk.md            1faffe062f07
brain.md                    5876c7fbc94b
conventions.md              fc69767516a9
check_candidates.md         6d42503db516
arbitrate_conflict.md       b02afcd431ab
resolve_groups.md           ca2268a008b4
verify_quote_visual.md      688f250aab09
select_evidence_leaf.md     c0b3c2fdfccb
reconcile_scope.md          c61cfb85b346
reconcile_nearleaf.md       e02a39930cf2
summarize_digest.md         dea12d537123
summarize_firm_page.md      3e9ddaf80853
preflight_content_check.md  62fac276451c
locked taxonomy            96d04db61b7d
product REGISTRY.md         0be4de285f02
PASS: 13 runtime prompts and locked taxonomy are hash-identical; product catalog hash matches
```

Installed-wheel acceptance used temporary directory
`/private/tmp/marketsrecon-task01-install.JzXBUZ`, outside both repositories:

```sh
TASK01_INSTALL_DIR=/private/tmp/marketsrecon-task01-install.JzXBUZ
.venv/bin/python -m pip wheel . --wheel-dir "$TASK01_INSTALL_DIR/wheels"
.venv/bin/python -m venv "$TASK01_INSTALL_DIR/.venv"
"$TASK01_INSTALL_DIR/.venv/bin/python" -m pip install --no-index --find-links "$TASK01_INSTALL_DIR/wheels" marketsrecon
```

After final review/formatting, rebuilt and force-reinstalled the final wheel:

```sh
.venv/bin/python -m pip wheel . --no-deps --wheel-dir "$TASK01_INSTALL_DIR/wheels" --quiet
"$TASK01_INSTALL_DIR/.venv/bin/python" -m pip install --no-index --no-deps --force-reinstall "$TASK01_INSTALL_DIR/wheels/marketsrecon-0.1.0-py3-none-any.whl" --quiet
```

From working directory `/private/tmp`:

```sh
env -u PYTHONPATH "$TASK01_INSTALL_DIR/.venv/bin/python" /Users/nikhil/Documents/nik-coding/marketsRecon/product/scripts/check_installed_package.py
"$TASK01_INSTALL_DIR/.venv/bin/python" -m pip check
```

Result: `PASS: 7 CLI help entry points; 396 leaves; 14 asset constants; 36
provenance inputs; no deferred modules`; no broken requirements. Also compared
all 37 package code/asset files with the final wheel bytes: exact match.
Temporary wheel/venv and verification scratch were removed after validation.

### Review and integration

- One test-porting worker wrote only `tests/unit` and the approved synthetic
  PDF in a separate `task01-tests` worktree. Lead integrated those files;
  no worker commit or parallel write to shared engine contracts.
- Independent second-agent review compared the extraction with exact POC
  Git objects and inspected packaging, hooks, synthetic inputs and resource
  boundaries. Review found two issues: repository-relative Git status paths
  broke the registry exclusion from a package subdirectory, and shell wrappers
  or `deactivate` could bypass the venv hook. Both were fixed with targeted
  tests. Re-review approved the integrated code and catalog adjustment with
  no remaining findings.
- Lead reviewed the integrated source-versus-baseline diff and staged file
  list. Corrected staged-content secret scanning and commit-message scanning
  passed. No venv, generated build output, client input or private artifact was
  staged. The original task-brief delegation amendment was preserved.
- Integrated test worktree removed and its temporary branch deleted; only
  `main` remained before either commit.
- Seed implementation commit: `072071620e34cc71dafa7744244470eb78eb1256`. Completion documentation
  is recorded in the following task-evidence commit. Product implementation
  SHA-256: `e51e744a8cad707428bebd9c6b6e72302cfd412ed2c789024f64312923551125` (36 hashed package inputs; registry excluded).

### Remaining issues and next work

No required seed check is failing or unavailable. The explicit regression
suite is intentionally only a guard until task 02; this seed does not claim
qv3 extraction replay or complete M1. Model artifact recording and any real
control run remain separate work. Recommended next task:
`tasks/02-deterministic-regression-checks.md`.
