# Migration inventory - POC to product

Status: approved 2026-10-26; working document for task 01. Once the seed
lands, `SEED_PROVENANCE.md` supersedes this file and it moves to `docs/`.
Source tree: `/Users/nikhil/Documents/nik-coding/marketsRecon/poc/` (read-only).
Baseline: POC commit `5eb569955efe7890b2b42d47b932c4f2bee6e76f` (merge of PR #7,
2026-10-25). POC `HEAD` is `b419404`, one docs-only commit later; `git diff
--stat 5eb5699 HEAD` touches only `STATE.md`, `output-guide.html` and
`output-guide.pdf`. The working tree is clean. The provenance implementation
hash recomputed over the current tree (22 `src/*.py`, 16 prompts, the
taxonomy; `prompts/REGISTRY.md` excluded) is
`43120761b0b181ad94dcf2e0fde239ff0de554975dbd814252b5b9a42104a1f2`, identical
to the hash in all three qv3 split manifests. Seeding from `HEAD` or from
`5eb5699` therefore yields the same code, prompts and taxonomy.

Dispositions (plan section 4):

| Code | Meaning |
| --- | --- |
| COPY | Copy now into the product package at seed time, unchanged except import paths |
| COPY-REDUCE | Copy now, then reduce in a named structural task (no behavior change inside the regression boundary) |
| EXTRACT | Shared helpers move into a common module at seed time; the remainder follows its own disposition |
| DEFER | Not seeded in M1; the POC implementation stays available for a later milestone |
| REMAIN | Stays in the POC, never copied (history, client material, superseded docs, launcher scripts) |

All line counts and import facts below were taken from the current POC tree.

## 1. Engine modules (`src/`)

| File | Lines | Role | Disposition | Imports from `src` | Third-party | Notes and dependencies |
| --- | ---: | --- | --- | --- | --- | --- |
| `src/__init__.py` | 1 | package marker | COPY | - | - | Docstring only. |
| `src/schemas.py` | 310 | `CandidateCall`, `CheckVerdict`, `SourceInfo`, `SchemaError` | COPY | - | - | Leaf module. The M2 result contract extends, not replaces, these types. |
| `src/taxonomy.py` | 178 | loads the locked taxonomy, exact label validation, 396 leaves | COPY | - | - | Reads `excel-file/Asset Class List - Locked.csv`; path constant must be re-pointed at the product copy. |
| `src/csvio.py` | 132 | single CSV writer (utf-8-sig BOM, cell cleaning) and xlsx twin | COPY | - | openpyxl (lazy) | Leaf module. |
| `src/commentary.py` | 376 | structured commentary columns and legacy-blob parser | COPY | - | - | Leaf module. Note: business logic must not infer status from these display strings (plan section 6). |
| `src/confidence.py` | 893 | deterministic evidence checks and Rubric v2 scoring | COPY | schemas, taxonomy | - | Thresholds are policy; do not change in structural tasks. |
| `src/provenance.py` | 98 | commit, dirty state, implementation and per-file hashes for manifests | COPY | - | git via subprocess | `PROJECT_ROOT`, `TRACKED_GLOBS` and the taxonomy path assume the POC layout; adjust at seed and record that the product hash is not comparable to the POC hash (file set and paths differ). |
| `src/ingest.py` | 1076 | snapshots, chunking, type detection, Markdown and PDF text, HTML fetch, OCR, date extraction | COPY-REDUCE | pdfinventory (lazy) | pdfplumber, requests, trafilatura, htmldate, playwright (lazy), `pdftoppm`/`tesseract` binaries | Markdown + paired PDF is the default path. HTML/URL fetching, browser fallback and OCR are retained but outside the default workflow (plan section 7); the reduction task may gate them behind explicit options, not delete them. `load_pilot_sources`/`load_target_sources` and `PILOT_CSV`/`TARGET_SOURCES_CSV` point at POC files that will not exist in the product. |
| `src/pdfinventory.py` | 237 | deterministic shortlist of PDF pages that lost graphics in Markdown | COPY | confidence, csvio, ingest | pdfplumber | Pure deterministic stage; candidate for a replay check (see `FIXTURE_INVENTORY.md`). |
| `src/pagecheck.py` | 384 | page check of Markdown quotes against the paired PDF text layer; shared page-reference parser | COPY | commentary, confidence, csvio, ingest; assemble and export (lazy) | pdfplumber | Deterministic; candidate for a replay check. Lazy cycle with assemble. |
| `src/llm.py` | 340 | headless CLI adapter (`claude -p`, `codex exec -c features.hooks=false`), repair loop, JSON parsers | COPY | schemas | - | Subprocess only, no API, no usage capture, no env vars. Retained as the development/control adapter; the M3 API adapter sits beside it behind a common interface. `_extract_json` is private but imported by seven modules: make it public in the common module at seed. |
| `src/sharedevidence.py` | 577 | shared-evidence gate (model picks, code applies) | COPY | llm, commentary, confidence, csvio; eval, assemble, export (lazy) | - | Depends on `eval.normalize_firm` (EXTRACT). |
| `src/assemble.py` | 1507 | dedup, sibling tripwire, page check, run output files, manifest | COPY | commentary, confidence, csvio, pagecheck, schemas, sharedevidence, taxonomy; export, provenance (lazy) | - | Owns `OUTPUT_COLUMNS`, `FAILURE_COLUMNS`, `CLIENT_FAILURE_COLUMNS` (duplicated in export). Core of the regression boundary. |
| `src/run.py` | 1298 | run orchestration: ingest, analyze, checker, arbiter, visual verify, gates, assemble | COPY-REDUCE | assemble, confidence, ingest, llm, provenance, sharedevidence, schemas, taxonomy | pdfplumber (lazy) | Reduction: drop `pilot`/`target` source aliases, keep `--group-notes`, keep the model-matrix defaults exactly. `resolve_engine_settings` is imported by preflight and scout and must move to a small common module so those tools stop importing the whole run stack. Raw model responses, full candidate sets and checker verdict JSON are not persisted by this module (M1 recording task). |
| `src/reconcile.py` | 1792 | firm-level exact-leaf and near-leaf reconciliation with audit | COPY | llm, assemble, commentary, csvio, eval, taxonomy; export (lazy) | - | Depends on `eval.normalize_firm`, `_leaf_key`, `_leaf_tokens`, `token_overlap` (EXTRACT). Owns the machine's final calls in M2. |
| `src/export.py` | 394 | client export (column split, one row per firm and asset, BOM CSV, xlsx) | COPY | commentary, csvio; eval, reconcile, assemble (lazy) | - | Currently re-resolves same-firm same-asset pairs itself; M2 moves that into reconciliation (plan section 6). Lazy cycles with assemble and reconcile. |
| `src/summarize.py` | 840 | `digest`, `firmpages`, `bind` (Word binder) | COPY | llm, crosscheck (`Row`, `load_rows`), eval, ingest (`slugify`) | python-docx (lazy) | Selectable deliverable. Depends on crosscheck row loader (EXTRACT) and eval helpers (EXTRACT). |
| `src/preflight.py` | 466 | source validation sweep; fetch and one batched content-sanity model call | COPY-REDUCE | ingest, csvio, llm, run (`resolve_engine_settings`) | - | The `--no-llm` deterministic path (file existence, typing, pairing) is the relevant preflight for Markdown/PDF packages. URL fetching stays non-default. |
| `src/eval.py` | 994 | deterministic ground-truth comparison, report, judgment worksheet | EXTRACT then DEFER | confidence, csvio, schemas, taxonomy | - | Extract now: `normalize_firm` (line 68), `_leaf_key` (82), `_leaf_tokens` (91), `token_overlap` (98) into a common normalization module. The evaluation CLI itself is deferred until approved ground truth exists (plan sections 7 and 10). |
| `src/crosscheck.py` | 576 | post-run firm cross-check report (diagnostic) | EXTRACT then DEFER | llm, csvio, eval | - | Extract now: `Row` dataclass (line 83) and `load_rows`/`_read_rows` (line 102) into a common row-loading module. The report is a diagnostic separate from reconciliation and is deferred. Its `_resolve_model` is re-implemented privately in five other modules: unify in the common engine-settings module. |
| `src/scout.py` | 429 | metadata-only companion-group proposals | DEFER | ingest, llm, run (`resolve_engine_settings`) | - | Companion grouping prefers explicit metadata (plan section 7). Wait for the client answer on group metadata. |
| `src/datefill.py` | 1150 | post-run document-date backfill with its own model runner | DEFER | csvio, ingest, llm, confidence, eval | pdfplumber, trafilatura | Publication-date enrichment needs an agreed date and provenance policy first. Builds its own CLI commands (`--allowed-tools WebSearch WebFetch Read`); do not port before the common model-call interface exists. |

Common modules to create at seed (EXTRACT targets):

| New module (name provisional) | Contents | Consumers |
| --- | --- | --- |
| `normalize` | `normalize_firm`, `leaf_key`, `leaf_tokens`, `token_overlap` from `eval.py` | crosscheck, datefill, export, reconcile, sharedevidence, summarize |
| `rows` | `Row`, `load_rows` from `crosscheck.py`; later the single CSV row loader that reconcile (line 163), summarize (111, 363) and datefill (312, 1013) each re-implement | summarize, reconcile, export, summaries |
| `engine_settings` | `resolve_engine_settings` from `run.py`; the private `_resolve_model` copies; `extract_json` (public) from `llm._extract_json` | preflight, scout, crosscheck, reconcile, sharedevidence, summarize, datefill |

Extraction must be a pure move with re-exports or updated imports and no behavior change; it is covered by the existing unit tests plus the deterministic checks in `FIXTURE_INVENTORY.md`.

## 2. Prompts (`prompts/`)

Each prompt's 12-hex SHA-256 prefix is recorded in the qv3 split manifests, so every copied file can be verified individually at seed time.

| File | Registry version | Read by | Disposition | Manifest hash prefix |
| --- | --- | --- | --- | --- |
| `prompts/analyze_chunk.md` | v1.8 | run | COPY | `1faffe062f07` |
| `prompts/brain.md` | v1.7 | run (`{{brain_examples}}`) | COPY | `5876c7fbc94b` |
| `prompts/conventions.md` | v1.5 | run (`{{conventions}}`) | COPY | `fc69767516a9` |
| `prompts/check_candidates.md` | v1.9 | run | COPY | `6d42503db516` |
| `prompts/arbitrate_conflict.md` | v1.2 | run | COPY | `b02afcd431ab` |
| `prompts/resolve_groups.md` | v1 | run | COPY | `ca2268a008b4` |
| `prompts/verify_quote_visual.md` | v1 | run | COPY | `688f250aab09` |
| `prompts/select_evidence_leaf.md` | v1 | sharedevidence | COPY | `c0b3c2fdfccb` |
| `prompts/reconcile_scope.md` | v1 | reconcile | COPY | `c61cfb85b346` |
| `prompts/reconcile_nearleaf.md` | v1 | reconcile | COPY | `e02a39930cf2` |
| `prompts/summarize_digest.md` | v1 | summarize | COPY | `dea12d537123` |
| `prompts/summarize_firm_page.md` | v1.1 | summarize | COPY | `3e9ddaf80853` |
| `prompts/preflight_content_check.md` | v1 | preflight | COPY | `62fac276451c` |
| `prompts/scout_groups.md` | v1 | scout | DEFER with scout | `4b8ac492d55e` |
| `prompts/find_date.md` | v1 | datefill | DEFER with datefill | `b548a9747e16` |
| `prompts/crosscheck_conflicts.md` | v1.1 | crosscheck | DEFER with crosscheck | `27b61313673a` |
| `prompts/REGISTRY.md` | catalog | nobody (hand-written changelog) | COPY | not hashed |

`brain.md` holds few-shot examples distilled from analyst-reviewed sources. It is an approved engine asset under plan section 4 and is copied hash-identical; changing its examples is a prompt-policy change for a separate task. Prompts carry no version field; versions exist only in `REGISTRY.md`, so the registry must travel with them and gain a product section.

## 3. Taxonomy and workbook (`excel-file/`)

| File | Bytes | Used by | Disposition | Notes |
| --- | ---: | --- | --- | --- |
| `excel-file/Asset Class List - Locked.csv` | 33,794 | taxonomy, provenance, tests | COPY | Locked, never edited. Manifest hash prefix `96d04db61b7d`. |

| `excel-file/Target Ingestion List.csv` | 12,405 | `ingest.load_target_sources`, `tests/test_preflight.py` | REMAIN | 37-source URL list from the July scope. The reduced runner drops the `target` alias; the preflight test gets a synthetic CSV. |
| `excel-file/Target Output.csv` | 748 | nothing in `src` | REMAIN | One format-example row; the output shape is already captured in `assemble.TARGET_OUTPUT_COLUMNS` and will be restated in the M2 result contract. |
| `excel-file/Target Ingestion List AI.csv` | 17,649 | nothing | REMAIN | Unused by code. |
| `excel-file/additional-data.csv` | 17,873 | nothing | REMAIN | Unused by code. |

This table records the seed decision and source hash. On 2026-10-27 the user
authorized one subsequent correction: `RE - Canada` now belongs to `Alts -
Real Estate - North America`. The corrected taxonomy remains locked and its
current hash is recorded in `SEED_PROVENANCE.md` and `CURRENT_ASSET_HASHES.json`.

## 4. Tests (`tests/`) and fixtures

| File | Tests | Disposition | Notes |
| --- | --- | --- | --- |
| `conftest.py` (root) | sys.path shim | COPY (adapt) | Replace with package-relative imports or keep as is for `src.*` layout. |
| `tests/test_schemas.py` | schemas | COPY | |
| `tests/test_taxonomy.py` | taxonomy | COPY | Needs the product taxonomy path. |
| `tests/test_csvio.py` | csvio | COPY | openpyxl. |
| `tests/test_commentary.py` | commentary | COPY | |
| `tests/test_confidence.py` | confidence | COPY with modification | `JanusHendersonQuoteGateFixtureTest` (around line 216) embeds real snapshot text from `client-runs/runs-07072026-98rows/work/98b-split1/janus-henderson-.../snapshot.txt`. That class must move to the private fixture set or be rewritten with synthetic text before seeding. `Pilot05RescoreTest` reconstructs values from the frozen `runs/pilot-05/output.csv` and is treated the same way (synthesize or skip). |
| `tests/test_provenance.py` | provenance | COPY | Runs real `git` in a temp dir; fine. |
| `tests/test_ingest.py` | ingest | COPY with modification | Uses `tests/fixtures/*` (see below), `prev-excel/pilot.csv` and `prev-excel/PIMCO.pdf` through `load_pilot_sources()`; those references go with the dropped `pilot` alias. pdftoppm/tesseract are mocked. |
| `tests/test_pdfinventory.py` | pdfinventory | COPY | pdfplumber patched. |
| `tests/test_pagecheck.py` | pagecheck | COPY | |
| `tests/test_llm.py` | llm | COPY | Fake runner only. |
| `tests/test_sharedevidence.py` | sharedevidence | COPY | |
| `tests/test_assemble.py`, `tests/test_allocation_eligibility.py` | assemble | COPY | |
| `tests/test_run.py` | run | COPY with modification | Uses `printed_page.pdf`; adjust for the reduced runner. |
| `tests/test_reconcile.py` | reconcile | COPY | Real taxonomy CSV. |
| `tests/test_export.py` | export | COPY | |
| `tests/test_summarize.py` | summarize | COPY | python-docx. |
| `tests/test_preflight.py` | preflight | COPY with modification | Reads `excel-file/Target Ingestion List.csv`; replace with a synthetic source CSV. |
| `tests/test_model_matrix.py` | CLI defaults across tools | COPY with modification | Keeps the model matrix honest; drop the scout/crosscheck/datefill assertions while those modules are deferred, or keep them against the deferred modules' recorded defaults in a table. |
| `tests/test_eval.py` | eval | DEFER with eval | Reads `runs/pilot-05/output.csv` and `ground-truth/pilot-ground-truth.csv` (skips when absent). |
| `tests/test_crosscheck.py` | crosscheck | DEFER with crosscheck | The parts that exercise `Row`/`load_rows` move with the extraction. |
| `tests/test_scout.py` | scout | DEFER with scout | |
| `tests/test_datefill.py` | datefill | DEFER with datefill | |

Fixtures:

| File | Bytes | Used by | Disposition | Notes |
| --- | ---: | --- | --- | --- |
| `tests/fixtures/printed_page.pdf` | 23,609 | test_ingest, test_run | COPY | Synthetic ("Fixture outlook page", Chromium-generated). |
| `tests/fixtures/ab_clean_p7_words.json` | 87,073 | test_ingest | EXCLUDE (decided 2026-10-26) | Comment says "Real word boxes from AB pilot-04 p.7": word boxes from a pilot publication. Not copied; the test is rewritten with synthetic word boxes or skipped visibly. |
| `tests/fixtures/jpm_scrambled_p2_words.json` | 108,233 | test_ingest | EXCLUDE (decided 2026-10-26) | "Real word boxes extracted from JPM pilot-04 p.2". Not copied; same treatment. The scrambled-layer detection test depends on it. |

No POC test calls a model CLI or the network; all model calls use injected fake runners. The suite is 565 tests, 1 skip, per POC `STATE.md` (not re-run here).

## 5. Dependencies and environment

| File | Disposition | Notes |
| --- | --- | --- |
| `requirements.txt` | COPY (rewrite) | Unpinned: pdfplumber, trafilatura, htmldate, requests, python-docx, openpyxl. Playwright is missing here but pinned in the lock. Product seed should pin from the lock and separate optional extras (playwright for HTML printing; trafilatura/htmldate/requests for URL ingestion; python-docx for the binder). |
| `requirements.remote-lock.txt` | COPY (as the pin source) | pdfplumber 0.11.10, trafilatura 2.1.0, htmldate 1.10.0, requests 2.34.2, python-docx 1.2.0, openpyxl 3.1.5, playwright 1.61.0, pytest 9.1.1. |
| `.venv/` (Python 3.11.15) | REMAIN | Product creates its own venv. System `python3` is 3.9.6 and is not suitable. |
| External binaries: `claude`, `codex`, `tesseract`, `pdftoppm` | n/a | Document in the product README as development prerequisites; none required by the unit suite. |

## 6. Scripts, docs and configuration

| Path | Disposition | Notes |
| --- | --- | --- |
| `scripts/combine-98b.py` | REMAIN | Historical combine for the July 98-row batch; the product's batch operation replaces manual combine (plan section 8). Useful only as a reference for the combine, datefill, reconcile ordering. |
| `docs/run-records/oct2026-quality-v3-rerun.sh` | REMAIN | Launcher for the qv3 reruns (tmux, caffeinate, drift warning). Its `check_result` manifest assertions are a useful pattern for the product's completeness checks. |
| `docs/run-records/*.md`, `*.csv`, `phase3-smoke2/` | REMAIN | Run history. |
| `docs/PIPELINE_RUNBOOK.md` | REMAIN | Reference when writing the product README and the batch operation; do not copy verbatim. |
| `docs/client-updates/` | REMAIN | Client correspondence. |
| `POC_PLAN.md`, `POC_CONTEXT.md`, `ROADMAP.md`, `WORKBOOK_SCHEMA.md`, `DESIGN.md`, `STATE.md`, `ARCHIVE_INDEX.md`, `allocator-pro-poc-spec.html` | REMAIN | `ROADMAP.md` section "Client decisions (binding for v1)" is the record of answered client questions; the product plan should cite it, not duplicate it. |
| `output-guide.html`, `output-guide.pdf` | REMAIN | Client-facing guide for the POC deliverable; the product writes its own in M5. |
| `CLAUDE.md`, `AGENTS.md` (POC) | REMAIN | Product has fresh guidance. |
| `.claude/settings.json` | Re-create rule, not file | Hook blocks AI self-attribution in commit messages. The product adopts the same rule (see product `AGENTS.md`); adding the hook is a one-line task once the repo exists. |
| `.codex/hooks.json`, `.codex/hooks/require-python-venv.py`, `.codex/skills/` | DEFER | Venv-enforcement hook is worth re-creating once the product venv exists. |

## 7. Data, runs and client material (all REMAIN)

`client-inputs/`, every `client-runs/` batch (including the qv3 reference and
the frozen July master), `runs/`, `ground-truth/`, `prev-excel/` and
`tmp/rerun-quality-prompts/` stay in the POC. The qv3 reference is read in
place by the regression suite (`FIXTURE_INVENTORY.md` section 5); nothing is
copied.

## 8. Resource roots

Twelve modules define `PROJECT_ROOT = Path(__file__).resolve().parents[1]`
or a prompt path from it (`run`, `summarize`, `reconcile`, `preflight`,
`sharedevidence`, `taxonomy`, `ingest`, `provenance`, `eval`, `scout`,
`crosscheck`, `datefill`). Moving into `src/marketsrecon/` breaks every one
of them; task 01 re-points them through a single resources helper. This is
the one permitted change beyond import paths.

## 9. Dependency notes that shape the seed order

1. Leaf modules first: `schemas`, `taxonomy`, `csvio`, `commentary`, `provenance`, then the new `normalize`, `rows`, `engine_settings` modules.
2. Then `confidence`, `ingest`, `pdfinventory`, `pagecheck`, `llm`, `sharedevidence`, `assemble`, `export`, `run`, `reconcile`, `summarize`, `preflight`.
3. Lazy import cycles exist between assemble and export, assemble and sharedevidence, assemble and pagecheck, reconcile and export. Keep them at seed; untangling is M2 work when export stops resolving winners.
4. The seed must not change any prompt, threshold or default model. Verify the copied prompts and taxonomy against the manifest hash prefixes above, and run the copied unit tests before the first commit.
5. The product's provenance hash will differ from the POC's because the file set and paths differ. Record the POC hash as seed provenance and treat the first product hash as the new reference.
