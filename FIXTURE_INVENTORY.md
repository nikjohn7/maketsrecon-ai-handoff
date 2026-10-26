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

The 32 original documents are already hashed in `$R/intake-manifest.json`; those values stand as their reference hashes.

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

| # | Check | Inputs needed | Stage exercised | Comparison | Confidence in feasibility |
| --- | --- | --- | --- | --- | --- |
| D1 | Fixture integrity | every file in section 2 | none (guard) | SHA-256 equals the recorded value; intake documents against `intake-manifest.json` | certain |
| D2 | Combine | three split `output.csv`, `failures.csv`, `failures-client.csv` | concatenation | equals `output.pre-reconcile.csv` (238), combined `failures.csv` (269), `failures-client.splits.csv` (75); already confirmed by hand during this inventory | certain |
| D3 | Failure folding | `failures-client.splits.csv` + `reconcile-failures-client.csv` | export fold and sort | equals `failures-client.csv` (88) after the canonical label order | high |
| D4 | Export replay | combined `output.csv`, `failures-client.csv` | `export.py` (no model calls) | normalized rows equal `client-package/output-client.csv` and `failures-client.csv`; row count 225/88; `review_flag` count 45; XLSX compared cell-by-cell, not byte-wise | high; the only caveat is the 132 -> 120 reduction in split 1's own client twin, which is export's one-row-per-firm-and-asset rule and is expected |
| D5 | PDF inventory replay | split CSVs + the 15 Markdown/PDF pairs | `pdfinventory.py` | flagged pages equal `ingest_meta.json.flagged_pages` per source and `pdf-inventory/pdf-inventory.csv` measures | high; needs the private documents and the same pdfplumber version |
| D6 | Ingest replay | the 15 pairs | `ingest.py` Markdown path and chunking | regenerated `snapshot.txt`, `pdf_snapshot.txt`, `chunks.json` ids/locators and `ingest_meta.json` equal the work-dir copies | high for Markdown; PDF text extraction depends on pdfplumber/pdfminer versions, pin them |
| D7 | Page check replay | split `output.csv`, split CSV, PDFs | `pagecheck.py` standalone | rows already checked in-run should come back `confirmed` or `pdf_read`; compare against `pagecheck-audit.csv` outcomes where `locator_before` differs from `locator_after` by applying the check to `locator_before` | medium; the in-run check mutated locators, so the replay is on post-check rows plus the audit's before-locators |
| D8 | Taxonomy and structure audit | combined and split `output.csv`, `failures.csv`, manifests, work dirs | port of `quality-v2-validation/audit.py` | candidates = kept + failed; taxonomy hierarchy columns equal the locked CSV; evidence origin agrees with locators; chunk ids equal memory headings; CSV equals XLSX | high |
| D9 | Confidence rescoring | `output.csv` columns `checker_strength`, `quote_match`, `basis`, `call_language` plus read-quality inputs from `ingest_meta.json` | `confidence.py` partially | recomputed score and band equal `confidence`/`band` where all rubric inputs are present in columns; rows lacking an input are reported as not replayable | medium; task 02 must establish which rubric inputs are recoverable |
| D10 | Reconcile merge replay with recorded verdicts | `output.pre-reconcile.csv`, `reconcile-audit.csv`, `reconcile-nearleaf-audit.csv` | reconcile's deterministic merge and precedence with the scope and near-leaf verdicts stubbed from the audit CSVs | normalized rows equal combined `output.csv`; actions equal the audit; requires a documented replay boundary stating the verdicts are reused, not recomputed | medium; depends on whether the audit rows cover every key the gate judged |
| D11 | Digest and firm-page consumers | `digests-qv3/*.json`, `firmpages-qv3/*.md` | `summarize bind` only | regenerated binder has the same section text as `firm-summaries.docx` (text compare, not byte compare) | high for bind; digest and firm-page generation are model stages and are not replayable |

Stages not exercised by any deterministic check: analyze, checker, arbiter, visual verifier, shared-evidence gate, scope gate and near-leaf judgment themselves, digest and firm-page generation. These require the M1 recording work and an authorized control run before they have a replayable baseline.

Critical acceptance cases for the first new control run should be fixed before it runs (plan section 10). Candidates from qv3: the 12 Neuberger same-view merges, the single Tikehau near-leaf merge, the 42 Neuberger grid endpoints and the State Street date `06/10/2026`. These are proposals for the user to confirm, not decisions.

## 5. Private storage and access decision (M0 gate)

Everything in section 2 except the taxonomy, the intake manifest and the source lists contains client-derived text. The plan allows private external storage and does not require Git. The following must be decided before task 02 can start; the inventory does not assume an answer.

| Question | Options seen so far | What the decision must specify |
| --- | --- | --- |
| Where the fixture bundle lives | (a) a directory outside both repos on this machine, like the existing `/Users/nikhil/Documents/nik-archives/marketsRecon/` archive convention; (b) private cloud object storage; (c) an encrypted archive attached to a private release | one canonical location and who owns it |
| What the bundle contains | minimum: sections 2 rows for intake documents, split outputs, split work dirs, combined, client package, digests, firm pages, pdf-inventory, taxonomy copy (about 140 MB); optional: `quality-v2-validation/` renders and the older comparison runs | an explicit file list with hashes, generated by a script, stored next to the bundle and committed to the product repo (hashes only) |
| How a developer obtains it | manual copy, scripted download with a credential, or a mount | the retrieval command and the environment variable or config key that points the regression suite at the bundle root |
| How CI obtains it | same as above, or CI runs only the public subset | whether the private checks are required in CI or run locally before release |
| Integrity | SHA-256 manifest (section 2 table plus the intake manifest) | the check runs before any regression test, and a mismatch fails the suite |
| Missing-bundle behavior | the suite must fail, or mark the private checks as "not run" in a visible way; it must never report pass | the exact exit status and report wording |
| Retention and access control | not yet discussed with the client (plan section 14) | who may hold copies, for how long, and whether the client must approve storage outside this machine |
| The three POC test fixtures | `tests/fixtures/ab_clean_p7_words.json`, `tests/fixtures/jpm_scrambled_p2_words.json`, and the Janus Henderson excerpt inside `tests/test_confidence.py` | whether they count as client-derived (then they join the bundle and their tests skip visibly without it) or as public publication text that may stay in the repo |

Until this is decided, task 02 is blocked and task 01 seeds without those three fixtures.

## 6. Command shape for the regression suite (target, not yet implemented)

The plan requires the fixture arrangement to name the command that runs the regression suite. Proposed shape, to be confirmed in task 02:

```
MR_FIXTURES=<bundle-root> .venv/bin/python -m pytest tests/regression -m "qv3"
```

Behavior: verify D1 first; if `MR_FIXTURES` is unset or the bundle fails D1, the regression tests error (not skip) and the run reports "private fixtures unavailable". Unit tests remain runnable without the bundle.
