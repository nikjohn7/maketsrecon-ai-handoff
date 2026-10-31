# Fixture inventory - qv3 regression reference

Status: M0 inventory, prepared 2026-10-26. No fixture has been copied.
All paths are relative to `/Users/nikhil/Documents/nik-coding/marketsRecon/poc/`
and `$R` = `client-runs/runs-23102026-16rows`. Every count and hash below
was recomputed from disk during this inventory; nothing was taken from POC
notes alone.

## 1. The baseline

| Item | Value | How verified |
| --- | --- | --- |
| Regression reference | `$R/oct26md-qv3-combined/client-package/` | Plan section 4 |
| Producing runs | `$R/oct26md-qv3-split1`, `-split2`, `-split3` -> combine -> reconcile -> export -> digests -> firm pages -> binder | Split manifests, `reconcile-summary.md`, `export-report.md`, logs |
| Code commit | `5eb569955efe7890b2b42d47b932c4f2bee6e76f` (merge of PR #7, 2026-10-25 02:55 +1100) | Identical in all three split manifests; resolved in POC git |
| Working tree at run time | clean (src, prompts, taxonomy) | All three manifests |
| Implementation hash | `43120761b0b181ad94dcf2e0fde239ff0de554975dbd814252b5b9a42104a1f2` | Recomputed over the current POC tree with the provenance algorithm: exact match |
| POC `HEAD` | `b419404` (docs only: `STATE.md`, `output-guide.html`, `output-guide.pdf`) | `git diff --stat 5eb5699 HEAD -- src prompts excel-file` is empty |
| Uncommitted contributions to the baseline | none | `git status --porcelain` empty; manifests say clean |
| Inputs | 15 of 16 intake pairs (`md-sources-15.csv`; intake id `oct2026-10`, the L&G Q4 2024 edition, excluded by decision 2026-10-23) | `intake-manifest.json` 16 entries, 32 files, all SHA-256 re-verified |
| Model configuration | analyze codex/gpt-6.1-sol/high; checker claude/claude-opus-5-5/high; arbiter claude/claude-haiku-5-5/high; visual verifier codex/gpt-6-luna/high; shared-evidence claude/claude-opus-5-5/medium; checker context off | Split manifests `## Run configuration` |
| Result counts | 337/71/99 candidates, 132/46/60 kept per split; combined 238 -> 225 after reconcile (12 same-view merges, 1 near-leaf merge, 0 supersessions, 0 needs_human); 225 client rows, 45 review, 88 client failure rows | Recounted with a CSV parser |

Caveats on the baseline:

- The combined directory has no `manifest.md`, and neither `reconcile-summary.md` nor `export-report.md` carries a provenance section. Provenance for the reconcile, export, digest and firm-page stages is inferred from the split manifests plus file times (all 2026-10-25, 14:03 to 14:14) and the clean tree. The product must write provenance for every stage (task 03).
- `client-package/output-guide.pdf` was regenerated under `b419404` (22:00), after the run; it is a document, not a result.
- The three focused acceptance controls (`oct26md-qv3-{lombard,neuberger,amova}-a2`) and the `quality-v2-validation/implementation*-sha256.json` fingerprints predate `5eb5699` and differ from it in 11 hash inputs; only `oct26md-qv3-neuberger-a3` matches the split provenance. They are comparison artifacts, not part of the regression reference.
- Quote visual verification was configured but its counters are 0 in all splits, so that stage has no reference behavior in qv3.
- `reconcile-summary.md` cites a stale "frozen crosscheck" sanity anchor (61 keys) that does not describe this run.

## 2. Available artifacts

None of the run artifacts below is in POC git (`client-runs/` is ignored; only `intake-manifest.json`, `md-sources-15.csv`, the three split CSVs and one fingerprint JSON were force-added). They exist only on this machine.

| Group | Path | Contents | Client-derived | Size |
| --- | --- | --- | --- | --- |
| Original documents | `client-inputs/2026-10-review/{markdown,pdfs}/` | 16 `.md` + 16 `.pdf`, hashed in `$R/intake-manifest.json` | yes | 66 MB |
| Intake manifest and source lists | `$R/intake-manifest.json`, `$R/md-sources-15.csv`, `$R/splits/split-{1,2,3}.csv` | SHA-256 per file, pairing basis, notes; Firm/Title/Source Link/local_file/pdf_file | metadata only (titles, firm names, file names) | small |
| Split run outputs | `$R/oct26md-qv3-split{1,2,3}/` | `manifest.md`, `output.csv` (22 cols), `output-client.csv/.xlsx`, `failures.csv`, `failures-client.csv/.xlsx`, `pagecheck-audit.csv`, `quality-audit.json`; logs and `.exit` beside them | yes (quotes, commentary) | 1.3 MB |
| Split work dirs | `$R/work/oct26md-qv3-split{1,2,3}/<source_id>/` | per source: `.md` copy, `.pdf` copy, `snapshot.txt`, `pdf_snapshot.txt`, `chunks.json` (ids and locators only), `ingest_meta.json`, `memory.md` (chunk summaries and candidate ledger) | yes | 67 MB |
| Combined | `$R/oct26md-qv3-combined/` | `output.pre-reconcile.csv` (238), `output.csv` (225), `output-client.csv/.xlsx`, `failures.csv` (269), `failures-client.splits.csv` (75), `reconcile-failures-client.csv` (13), `failures-client.csv/.xlsx` (88), `reconcile-audit.csv` (24), `reconcile-nearleaf-audit.csv` (35), `taxonomy-coverage-review.csv` (27), `reconcile-summary.md`, `export-report.md`, `reconcile.log`, `firmpages.log`, `firmpages-crosscheck-empty.csv`, `firm-summaries.docx` | yes | 2.2 MB |
| Client package | `$R/oct26md-qv3-combined/client-package/` | `output-client.csv/.xlsx`, `failures-client.csv/.xlsx`, `firm-summaries.docx`, `output-guide.pdf` | yes | 0.6 MB |
| Digests | `$R/digests-qv3/` | 15 `<source_id>.json` (firm, title, date, url, stances[], themes[]) + `digest.log` | yes | 200 KB |
| Firm pages | `$R/firmpages-qv3/` | 13 `<firm>.md` | yes | 100 KB |
| Pre-run deterministic outputs | `$R/pdf-inventory/pdf-inventory.csv`, `pdf-inventory-summary.md`; `$R/preflight-nollm/` (preflight.csv, report, 15 work dirs without PDFs); `$R/scout/group-notes.md` (0 groups) | inventory measures per PDF page; preflight typing | partly (snapshots) | 1.5 MB |
| Validation record | `docs/run-records/oct2026-quality-validation.md` (tracked), `$R/quality-v2-validation/` (62 entries: renders, fingerprints, patches, test logs, `audit.py`) | acceptance evidence for the controls | renders are client-derived | - |
| Taxonomy | `excel-file/Asset Class List - Locked.csv` | 396 leaves; sha256 `96d04db61b7d4ae4c42629ffaf881921925c650ecfc636202765fa9d886eca15` | no (locked workbook) | 34 KB |

Reference hashes (SHA-256) to pin the fixture set:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `$R/oct26md-qv3-combined/client-package/output-client.csv` | 270,543 | `7bd40b90bfb70330396c59baa172fcf320a4aa63ea5d9094f69f0d12d6504c69` |
| `$R/oct26md-qv3-combined/client-package/output-client.xlsx` | 69,149 | `eb15978588ecd14417353de0ad4427890512365ccdbc98e8c0e1477b41dcb76b` |
| `$R/oct26md-qv3-combined/client-package/failures-client.csv` | 45,359 | `17ef276d1e95d765a8d2605d544a79f9026d7e5828a9b1d8dabfd0385a412fff` |
| `$R/oct26md-qv3-combined/client-package/failures-client.xlsx` | 13,496 | `87d1c5b2f18490ff20f2798d422eadd86b73d23e0ed491fe8d2eb7b2af0721aa` |
| `$R/oct26md-qv3-combined/client-package/firm-summaries.docx` | 63,308 | `3851f68833de1cbbdfcd77c1991df661fb59bd924da8876eba8a34209503f601` |
| `$R/oct26md-qv3-combined/client-package/output-guide.pdf` | 132,281 | `773e393c3525110ce33b15acf2682e4608eca07046fe03c9688fe2945346e9ad` |
| `$R/oct26md-qv3-combined/output.csv` | 486,264 | `5a9bd742de911474cce5490e7785288ac4ad303c5932480d0370f7eb63059a07` |
| `$R/oct26md-qv3-combined/output.pre-reconcile.csv` | 484,705 | `f1ae5fc5ca9e30dbf939226e1268dfd0bf86276e2e3d6aa842f61c3d2e9097a2` |
| `$R/oct26md-qv3-combined/failures.csv` | 189,116 | `89ea44b10d8f42e8ae3cd1aaa907cc5561ce6857d8be06ad46617d87252c48e3` |
| `$R/oct26md-qv3-combined/reconcile-audit.csv` | 12,787 | `0001f157cb48a646353825cd1c3ac4668f0692f57910bc06e27983043adde2e8` |
| `$R/oct26md-qv3-split1/output.csv` | 261,927 | `ab31bb8933e7dba98aa10718b0e03dc292defa35142a5d27826c8b1779ec90c9` |
| `$R/oct26md-qv3-split1/failures.csv` | 143,653 | `0b6348ed37db19fb086ae33ef8384d8487747edc4363a797fef2d105fcf3f862` |
| `$R/oct26md-qv3-split1/manifest.md` | 3,316 | `e58d4441d8da62ec54daf30826aa402331b43a454fb8377d148419b618b38bb2` |
| `$R/oct26md-qv3-split2/output.csv` | 98,058 | `0de4d986fcc8b0080b349e84c6936325b2e8203460f9e34f34438e335e1a08ee` |
| `$R/oct26md-qv3-split2/failures.csv` | 18,596 | `13d27f2aa60a3f2c4856074b1ab259af369b819faeb8e3a7d62f5cab23de7612` |
| `$R/oct26md-qv3-split2/manifest.md` | 3,093 | `0167e40e3e576aa7b96db90bd91022fc2a52a8c18487b5a065524f4d14542b0f` |
| `$R/oct26md-qv3-split3/output.csv` | 125,230 | `c0f3f5911223cc24c82a6dc1340009723afac3878c9b70967204b545bcf4ca94` |
| `$R/oct26md-qv3-split3/failures.csv` | 27,221 | `338dca58d3e8e9b91b6b56cacdf1779f213ccacbf7ee9ce7b6e0ea4ec4de06bd` |
| `$R/oct26md-qv3-split3/manifest.md` | 3,170 | `832da68edc9f69b3d08a0c49d6be000404db9cba27e6e4e5947e96eda08e89a4` |

The table above is the short list for readers. The complete gate is
`reference/qv3_reference.json` in this repository: 199 files (73.7 MB)
covering every file under the three qv3 split directories and their logs,
the three qv3 work directories (snapshots, chunk ids, ingest metadata,
memory ledgers, document copies), combined, digests, firm pages, pdf
inventory, split CSVs, intake manifest, source list and taxonomy, plus the
32 intake documents through the intake manifest's own hashes. D1 verifies
all of them.

## 3. Missing artifacts (replay boundary)

The POC never persisted model requests or responses. Searching every run and work directory for raw responses, candidate JSON or verdict records found nothing. What survives of each model stage:

| Stage | Model call | What is saved | What is missing |
| --- | --- | --- | --- |
| Analyze (per chunk) | yes | kept rows in `output.csv`; failed candidates with reason codes in `failures.csv`; one `Candidates:` ledger line per chunk in `memory.md` | prompt, raw response, full candidate JSON (evidence spans, reasoning as returned), attempt count |
| Checker (per source) | yes | `checker_strength` column on kept rows; verdict note as the failure message on `checker_*` failures | the three-question verdict JSON, raw response |
| Arbiter | yes | `arbitrated_out` / `unresolved_conflict` failure rows; manifest counts | raw response, rationale |
| Visual quote verifier | configured, 0 calls in qv3 | nothing | not exercised |
| Shared-evidence gate | yes | `shared_evidence_weaker_fit` failure rows; flags | group inputs, raw response |
| Reconcile scope gate | yes | `scope_verdict`, `scope_reason` per row in `reconcile-audit.csv` | raw response, batch inputs |
| Near-leaf pass | yes | `relationship_verdict`, `mapping_reason` in `reconcile-nearleaf-audit.csv` | raw response, cluster inputs |
| Digest, firm pages | yes | parsed digest JSON, firm page Markdown | prompts, raw responses |
| Group resolver, scout, preflight content check, datefill | not used in qv3 (0 groups, `--no-llm`, no datefill) | - | - |

Also missing: run timestamps and durations (only file mtimes), per-call usage or cost (never captured), a combined-stage provenance record, and the pre-page-check locators of split rows (only `locator_before`/`locator_after` in `pagecheck-audit.csv`).

Consequence: no complete no-model replay of extraction or validation is possible from qv3. Reconstructing assembly from final rows and calling it replay is prohibited (plan section 10).

## 4. Deterministic checks that qv3 can support

Each check names its inputs and its comparison. "Normalized" means: UTF-8 without BOM, CRLF folded, trailing whitespace stripped, rows compared as dictionaries keyed by the column header, order-insensitive unless stated.

D4 CSV compatibility (decided 2026-10-27): newly generated client CSVs use
the product's existing reversible spreadsheet encoding. Verify that raw
encoding, then decode exactly once through the explicit product reader
before comparing logical values. Legacy qv3 CSVs are read literally, without
decoding. XLSX values remain native text. This changes no reference file or
hash; the full policy is in `PRODUCT_PLAN.md` section 10.

| # | Check | Inputs needed | Stage exercised | Comparison | Confidence in feasibility |
| --- | --- | --- | --- | --- | --- |
| D1 | Fixture integrity | every file in section 2 | none (guard) | SHA-256 equals the recorded value; intake documents against `intake-manifest.json` | certain |
| D2 | Combine | three split `output.csv`, `failures.csv`, `failures-client.csv` | concatenation | equals `output.pre-reconcile.csv` (238), combined `failures.csv` (269), `failures-client.splits.csv` (75); already confirmed by hand during this inventory | certain |
| D3 | Failure folding | `failures-client.splits.csv` + `reconcile-failures-client.csv` | export fold and sort | equals `failures-client.csv` (88) after the canonical label order | high |
| D4 | Export replay | combined `output.csv`, `failures-client.csv` | `export.py` (no model calls) | normalized rows equal `client-package/output-client.csv` and `failures-client.csv`; row count 225/88; `review_flag` count 45; XLSX compared cell-by-cell, not byte-wise | high; the only caveat is the 132 -> 120 reduction in split 1's own client twin, which is export's one-row-per-firm-and-asset rule and is expected |
| D5 | PDF inventory replay | split CSVs + the 15 Markdown/PDF pairs | `pdfinventory.py` | flagged pages equal `ingest_meta.json.flagged_pages` per source and `pdf-inventory/pdf-inventory.csv` measures | high; needs the private documents and the same pdfplumber version |
| D6 | Ingest replay | the 15 pairs | `ingest.py` Markdown path and chunking | regenerated `snapshot.txt`, `pdf_snapshot.txt`, `chunks.json` ids/locators and `ingest_meta.json` equal the work-dir copies after normalizing the generated paths (`pdf_file`, `source_path`) | high for Markdown; PDF text extraction depends on pdfplumber/pdfminer versions, pin them; ingest copies the documents into its work dir, so it runs in a scratch directory |
| D7 | Page check replay | split `output.csv`, split CSV, PDFs | `pagecheck.py` standalone | rows already checked in-run should come back `confirmed` or `pdf_read`; compare against `pagecheck-audit.csv` outcomes where `locator_before` differs from `locator_after` by applying the check to `locator_before` | medium; the in-run check mutated locators, so the replay is on post-check rows plus the audit's before-locators |
| D8 | Taxonomy and structure audit | combined and split `output.csv`, `failures.csv`, manifests, work dirs | port of `quality-v2-validation/audit.py` | candidates = kept + failed; taxonomy hierarchy columns equal the locked CSV; evidence origin agrees with locators; chunk ids equal memory headings; CSV equals XLSX | high |
| D9 | Confidence rescoring | `output.csv` columns `checker_strength`, `quote_match`, `basis`, `call_language` plus read-quality inputs from `ingest_meta.json` | `confidence.py` partially | recomputed score and band equal `confidence`/`band` where all rubric inputs are present in columns; rows lacking an input are reported as not replayable | medium; task 02 must establish which rubric inputs are recoverable |
| D10 | Reconcile merge replay with recorded verdicts | `output.pre-reconcile.csv`, `reconcile-audit.csv`, `reconcile-nearleaf-audit.csv` | reconcile's deterministic merge and precedence with the scope and near-leaf verdicts stubbed from the audit CSVs | normalized rows equal combined `output.csv`; actions equal the audit; requires a documented replay boundary stating the verdicts are reused, not recomputed | low; the near-leaf audit does not record `member_row_ids` or `primary_row_id`, which the parser requires, so this boundary is unavailable unless unambiguous reconstruction is demonstrated for this dataset |
| D11 | Digest and firm-page consumers | `digests-qv3/*.json`, `firmpages-qv3/*.md` | `summarize bind` only | regenerated binder has the same section text as `firm-summaries.docx` (text compare, not byte compare) | high for bind; digest and firm-page generation are model stages and are not replayable |

Stages not exercised by any deterministic check: analyze, checker, arbiter, visual verifier, shared-evidence gate, scope gate and near-leaf judgment themselves, digest and firm-page generation. These require the M1 recording work and an authorized control run before they have a replayable baseline.

Critical acceptance cases for the first new control run were approved on
2026-10-28 in `tasks/04-recorded-control-baseline.md`: examine the 12 Neuberger
same-view merge cases, the Tikehau near-leaf case, 42 Neuberger grid endpoints
and State Street date `06/10/2026`. The task brief defines the approved
source-bound expectations and handling of material differences; qv3 remains a
comparison reference, not automatically ground truth. The first control stopped
before fresh-result critical-case validation and remains incomplete; Task 06's
corrected control passed all approved cases.

## 5. Storage and access decision (decided 2026-10-26)

Task 04 exception approved 2026-10-28: only the four original pairs named in
`tasks/04-recorded-control-baseline.md` may produce new working copies,
snapshots and rendered pages under its approved private external control root.
Historical POC run artifacts stay in place, and the POC remains unchanged.
The rules below continue to govern historical fixtures and other tasks.

- The qv3 artifacts stay where they are, under
  `../poc/client-runs/runs-23102026-16rows/` and `../poc/client-inputs/`.
  Nothing is copied into this repository or to any other location.
- The regression suite reads them in place through an environment variable
  pointing at the POC root (name fixed in task 02, provisionally
  `MR_POC_ROOT`). On a machine without the POC the regression tests error
  with "qv3 reference unavailable"; they never skip silently or pass.
- Integrity check D1 (`reference/qv3_reference.json`, 199 files plus the 32
  intake documents) runs before any other regression test.
- Checks that must write do so in a scratch directory outside both
  repositories and clean up; nothing is written under `../poc/`.
- POC tests built from documents or run outputs
  (`tests/fixtures/ab_clean_p7_words.json`,
  `tests/fixtures/jpm_scrambled_p2_words.json`, the Janus Henderson excerpt
  and `Pilot05RescoreTest` in `tests/test_confidence.py`) are not copied. Their tests are rewritten
  with synthetic data or skipped with a visible reason.
- `pytest` alone collects unit tests only; `pytest tests/regression` is
  explicit. CI runs unit tests only. The qv3 regression checks run locally on this
  machine before a release and their output is recorded in the task's
  completion evidence.
- Retention of the POC artifacts and of client documents in general remains
  a client question (plan section 14); this decision changes nothing about
  where they are stored today.

Target command shape (confirmed in task 02):

```
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -m pytest tests/regression
```
