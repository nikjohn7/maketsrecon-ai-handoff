# Task 30 - Parallel batch canary

Status: complete. Both parallel runs published validated results for all four
sources. Branch `task/30-batch-canary` starts at `9bb8307`.

Run the first four documents in the frozen 105-source list through the
[Task 29 candidate](29-qualifier-layout-check.md). Use the Task 28 qualifier
prompt and experiment, the page-batched verifier with five attempts per
document, the 30,000-character target and 40,000-character ceiling, and the
frozen PDF selections. Use the Task 29 stage matrix and subscription checks.

The owner authorizes two concurrent processes, two sources per process, at
most 40 launches and 20 Claude launches per process, at most 80 launches
combined, and US$0 incremental spend. Keep companion documents together.
Use separate owner-private output paths and retain the source and reconciled
artifacts for the full batch. The canary includes no blinded grading or
quality reader. The full batch requires separate authorization.

## Preflight

The Task 16 manifest and source CSV matched their frozen hashes. The first
four Markdown and PDF pairs matched their recorded hashes. Sources 1–3 are
the same publisher's three regional editions of one outlook. Source 4 is from
another publisher. The owner confirmed that the regional editions should be
treated independently. Run A takes positions 1–2 and run B takes positions
3–4, in frozen order.

Each source has one 30k text request and two PDF requests. Each run screens at
14 Codex and 18 Claude launches, including conditional work and repair
headroom. The planning allocation is 64 launches across both runs. The hard
reservation ceilings are 40 per run, 20 Claude launches per run, and 80
combined. All 12 initial and full-ledger payload probes fit offline. The
operator-private destination is
`../private-controls/task30/20261203-batch-canary-v1`.

Task 30 frozen launch plan SHA-256 `3e357f6a812268bebd4efee8509332bbc2663e5b7b8e8c7a65ff8c203912adb6`.

The Task 29 launcher normally holds the shared dispatch lock for a sequential
pair. The canary coordinator holds that same lock and releases two worker
processes together after billing checks. Each worker has its own journal,
working directory and publication path. The per-attempt concurrency check
admits only same-user provider children of those workers and still checks for
unrelated headless processes. The guarded verifier accepts the pinned page-batch
prompt at its selected physical page and enforces one attempt per page, up to
five per document. Optional verifier failures with matching reservation and
recorder entries can publish with unverified qualifiers.

## Live results

The worker starts were 1 ms apart. Total wall time was 13m 39.0s, with
285.6 seconds of overlapping attempt windows and 218.6 seconds of same-provider
overlap on Codex. Both runs stayed within all launch limits. The 26 reservations
matched 26 successful recorded attempts. There were zero recorded rate-limit
waits, retries, repairs or watchdog stalls. The longest extraction took
209.6 seconds, including about 180 seconds after Run B finished. The canary
used different sources and had no serial comparison, so any concurrency
slowdown remains unmeasured.

| Run | Validated sources | Wall time | Extraction | Checker | Arbitration | Call-quote visual | Shared evidence | Exact-leaf | Near-leaf | Codex / Claude | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 2 | 13m 39.0s | 6 | 2 | 0 | 5 | 1 | 1 | 1 | 9 / 7 | 16 |
| B | 2 | 4m 48.5s | 6 | 2 | 0 | 0 | 1 | 0 | 1 | 8 / 2 | 10 |
| **Total** | **4** | **13m 39.0s** | **12** | **4** | **0** | **5** | **2** | **1** | **2** | **17 / 9** | **26** |

Source elapsed time spans its first through last source-scoped attempt. Run A
also had three batch-scoped calls and Run B had one. Those four calls all used
Codex. Final rows are attributed by primary-call source. Qualifier placements
are counted by the qualifier's source.

| Frozen position | Validated | Source elapsed | Launches by stage | Codex / Claude | Rows | Review flags | Text-verified qualifier proposals | Placements | Qualifier visual budget used |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 | Yes | 4m 18.1s | 3 extraction, 1 checker | 3 / 1 | 11 | 11 | 4 | 4 | 0 / 5 |
| A2 | Yes | 8m 4.7s | 3 extraction, 1 checker, 5 call-quote visual | 3 / 6 | 18 | 17 | 33 | 30 | 0 / 5 |
| B3 | Yes | 3m 3.6s | 3 extraction, 1 checker | 3 / 1 | 4 | 2 | 0 | 0 | 0 / 5 |
| B4 | Yes | 1m 34.9s | 3 extraction, 1 checker, 1 shared evidence | 4 / 1 | 4 | 1 | 0 | 0 | 0 / 5 |
| **Total** | **4 / 4** | | | | **37** | **31** | **37** | **34** | **0 / 20** |

All 37 proposed qualifiers verified by text. Zero verified visually, ran out
of budget or were rejected. Three text-verified proposals had no final
placement. The page-batched qualifier verifier had zero live requests.
All five separate call-quote visual judgments returned `present_paraphrase`
and produced `quote_not_found_visual` entries. All review flags had the
`review` status. Run A produced 29 rows, 28 flags and 34 placements. Run B
produced eight rows, three flags and zero placements.

| Recorded reason | A1 | A2 | B3 | B4 | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| `duplicate_same_view` | 8 | 9 | 4 | 0 | 21 |
| `merged_by_reconcile` | 2 | 0 | 0 | 0 | 2 |
| `quote_not_found_visual` | 0 | 5 | 0 | 0 | 5 |
| `shared_evidence_weaker_fit` | 0 | 1 | 0 | 0 | 1 |
| `taxonomy_no_match` | 0 | 0 | 0 | 0 | 0 |

## Acceptance and reuse

The two billing receipts matched the frozen plan and attested the
subscription-only configuration, zero Codex paid credits and disabled Claude
extra usage. The incremental spend ceiling was US$0. Independent dollar
charges were unavailable. An independent review checked the launcher and
guards. All ten focused tests passed. The offline audit reloaded both results
with the strict reader and matched their digests, journals and attempt indexes.
The live command ran at local commit `6ce7671`.

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task30_batch_canary.py
PYTHONPATH=src .venv/bin/python -B scripts/run_task30_batch_canary.py --live-plan-sha256 3e357f6a812268bebd4efee8509332bbc2663e5b7b8e8c7a65ff8c203912adb6
PYTHONPATH=src .venv/bin/python -m pytest -q tests/unit/test_task17_checker_comparison.py tests/unit/test_task30_batch_canary.py
git diff --check
```

| Evidence | SHA-256 |
| --- | --- |
| Terminal outcome | `707f0adef9248372175b39691415d8922780e3276f51043cf39a90a2b6a014fb` |
| Run A results | `e80537e6e7dd00bb8aea2cafcd18aacc94ef35ed8945418670c66e07d0e2872e` |
| Run B results | `a9be81b60deaf816d1cde58cd8bd294965675427b5eccbcfe0cc1b5e82673398` |

Both private run directories retain the source-stage `output.csv` and
`source_records.json` in `runs/QA/live/whole_document/whole_document/` and
`runs/QB/live/whole_document/whole_document/`. The CSVs have 31 and eight rows
respectively, matching their sidecars, and cover four distinct document
versions. Use those pairs for full-batch
reconciliation so it can resolve calls across run boundaries. Both validated
canary files remain under their respective `live/whole_document/reconciled/`
directories.

**Three 15-source runs.** The first three 15-source slices of the frozen order
require 56, 51 and 59 initial extraction requests before checks or
reconciliation. Each exceeds the canary's 40-launch cap. The respective
maximum numbers of distinct selected pages eligible under the document
budgets are 54, 37 and 63. Size new provider and total caps for the actual
shards. The two-worker canary leaves three-worker throughput and quota
behavior unverified. Blinded grading and independent qualifier attachment
quality review were outside this task.
