# Task 31 - Canary flag check and batch prep

Run A's two regional real-estate outlooks put 27 calls into one cluster of related taxonomy labels. When the near-leaf judge proposed a merge that contradicted an earlier decision to keep calls separate, reconciliation flagged the whole cluster. The fix blocks that merge and applies the other judgments, reducing Run A from 28 of 29 flagged rows to 12 of 26 in saved-response replay.

Status: all nine shards extracted live (105 sources, zero source failures,
673 of 1,294 shard launches). Qualifier page checks recovered offline with
zero launches (below). Final reconciliation ran on 2026-12-05 with 21 of 100
launches and no failures: 1,154 final rows, 431 flagged for review.
Results `69cd6925…` are bound to the plan by `completion-receipt.json`.
Deliverables continue in [Task 32](32-batch-deliverables.md). Branch
`task/31-batch-prep` starts at `3d9dc7d`. The flag fix is `8b703d3`.

The current plan is `37a7fc72…` (below). The owner-only `authorization.json`
names it with the same caps and US$0 incremental spend.

## Qualifier page check recovery

The qualifier page verifier parsed a response only when it was entirely JSON,
with no repair allowed. In 42 of its 53 live checks the model returned correct
fenced JSON with prose before or after it, so each became a parse error and its
qualifiers stayed `not_independently_checked`. Two other checks failed after a
stray denied tool call; that guard is unchanged and they stay failed.

Fix (`5b3a52c`): both visual verifiers (qualifier page and call quote) share
`llm.parse_single_json_object`, which accepts exactly one top-level JSON
object, fenced or bare, with surrounding text, and rejects none or several.
Schema checks, prompts, `extract_json` and all other stages are unchanged.

Replay (`b3ff5bb`, `scripts/replay_task31_qualifier_pages.py`): the 16
sources with a failed qualifier page check were rebuilt from their saved model
records with the fixed parser and no launches. Every non-qualifier call replays
strictly in saved order with inputs, full prompts, settings and input file
digests checked. Qualifier pages are served by page. A recovered judgment can
confirm a quote early, so the pipeline then skips some later pages (12 saved
reads unused) or asks a later page about fewer quotes. The prompt judges each
quote independently, so a narrower request takes the saved read's judgments for
exactly the requested quotes (10 requests). Any other mismatch fails closed;
none occurred. 31 saved responses were recovered. Rebuilt outputs sit in new
`source-NNN-attempt-002` folders with a copy of the original model records and
a `replay.json`; originals are untouched. Each shard index keeps a byte copy
`output.plan-21de5ae66366.json` and is rebound to the new plan;
`qualifier-replay/rebind.json` records old and new index, journal and plan
digests, and `--verify` recomputes it and re-runs the replay.

Gates, all passed:

- For the 16 sources, `output.csv`, `failures.csv` and `pagecheck-audit.csv`
  are byte-identical. `source_records.json` differs only in qualifier
  `verification_status` and `physical_page` and in run provenance
  (`code_commit`, `implementation_sha256`, `processing_id`). Every status
  change is backed by a served saved judgment on that page; no status regressed.
- The 89 other sources' files and every original attempt folder are
  byte-identical. Only the nine `output.json` indexes changed.
- All nine `launches.json` journals are unchanged.

| Qualifier status (all 105 sources) | Before | After |
| --- | ---: | ---: |
| `text_verified` | 944 | 944 |
| `visual_verified` | 14 | 68 |
| `not_verified` | 9 | 2 |
| `not_independently_checked` | 49 | 2 |

The 16 sources went from 48 to 1 `not_independently_checked` (the remaining one
is behind a stray-tool-call failure); the other is in a source whose page
checks raised no error.

```sh
PYTHONPATH=src .venv/bin/python -B scripts/replay_task31_qualifier_pages.py --check-dir <empty dir outside the private root>
PYTHONPATH=src .venv/bin/python -B scripts/replay_task31_qualifier_pages.py --apply   # ran once; refuses to rerun
PYTHONPATH=src .venv/bin/python -B scripts/replay_task31_qualifier_pages.py --verify
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --reconcile           # dry run, no live argument
```

Under the previous parser, `--check-dir` reproduced all four output files of
every affected source byte for byte apart from the commit provenance. `--apply`
and `--verify` passed every gate, and the verify re-run matched the applied
outputs byte for byte. The reconcile dry run accepted all 105 source outputs
under plan `37a7fc72…` with zero launches. An independent hash snapshot of the
private batch root before and after confirmed the file-level gates.

## Review reasons

Counts are final rows with each reason. A row can have multiple reasons. Task 30's discarded candidates, quote-verification failures and reconciliation failure rows are separate from the review reasons below.

| Reason | Severity | Run A | Run B | Task 28 Q1 | Task 28 Q2 |
| --- | --- | ---: | ---: | ---: | ---: |
| **Flagged / total** | | **28 / 29** | **3 / 8** | **10 / 52** | **9 / 49** |
| `near_leaf_needs_human` | Review | 27 | 0 | 0 | 0 |
| `checker_unclear` | Review | 12 | 3 | 10 | 9 |
| `distinct_unresolved` | Review | 6 | 0 | 0 | 0 |
| `qualifier_attachment_ambiguous` | Review | 4 | 0 | 0 | 0 |
| `arbiter_resolved` | Review | 0 | 0 | 0 | 1 |
| `basis_inferred` | Info | 2 | 6 | 29 | 27 |
| `evidence_degraded` | Info | 7 | 0 | 20 | 17 |
| `page_added` | Info | 12 | 7 | 2 | 2 |
| `page_corrected` | Info | 0 | 0 | 5 | 3 |
| `page_not_verified` | Info | 0 | 0 | 15 | 14 |
| `shared_evidence_kept_separate` | Info | 12 | 2 | 8 | 10 |
| `shared_evidence_most_compelling` | Info | 7 | 0 | 2 | 1 |
| `uncertain_view` | Info | 1 | 6 | 20 | 18 |

The saved near-leaf request joined broad, regional and subsector labels in a single same-firm cluster. The saved response parsed successfully, and the audit identifies the exact-distinction guard as the source of all 27 cluster flags. Sixteen rows had that as their sole review reason. Both runs used the same coordinator and neither invoked the page-batched qualifier verifier.

The offline replay used the saved source-stage CSVs and typed sidecars, matched both runs' reconciliation inputs and full prompts against their recorded requests, and parsed the saved raw responses. Run A kept 12 flags (46.2%), including 11 rows with checker uncertainty and three rows with accepted near-leaf merges. Exact-scope and qualifier-attachment reasons also remained where applicable. The three accepted merges preserved every contributing call and the cluster-wide reason fell to zero. Run B reproduced 3 of 8 flags and the same reasons. The Task 28 repeats were 19.2% and 18.4%. Run A's remaining checker uncertainty accounts for the higher rate on these sources.

## Frozen batch plan

Plan SHA-256 `37a7fc7292a80e58228357a41ec5347939d50b81ca1f66f4f7bfc02fe03f2816`.

The launcher checks the Task 30 prompt, model and effort matrix, subscription transport, 30k target and 40k ceiling, frozen PDF selections, and five qualifier page attempts per document. It groups all 105 frozen sources by normalized firm before packing three rounds of 35 sources. The frozen list has no analyst companion notes, and Task 30 records the regional editions as independent inputs. Positions 1–4 go through fresh extraction with their assigned shards. `--plan` prints the frozen positions for each shard.

| Shard | Sources | Extraction requests | Planned checker slots | Eligible qualifier pages | Codex cap | Claude cap | Total cap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| r1s1 | 12 | 59 | 12 | 44 | 81 | 78 | 159 |
| r1s2 | 12 | 49 | 12 | 42 | 70 | 76 | 146 |
| r1s3 | 11 | 45 | 11 | 39 | 64 | 71 | 135 |
| r2s1 | 12 | 41 | 12 | 40 | 60 | 74 | 134 |
| r2s2 | 12 | 78 | 12 | 43 | 103 | 77 | 180 |
| r2s3 | 11 | 42 | 11 | 40 | 60 | 72 | 132 |
| r3s1 | 12 | 41 | 12 | 43 | 60 | 77 | 137 |
| r3s2 | 12 | 45 | 12 | 43 | 65 | 77 | 142 |
| r3s3 | 11 | 40 | 11 | 39 | 58 | 71 | 129 |
| **Shards** | **105** | **440** | **105** | **373** | **621** | **673** | **1,294** |
| Final reconciliation | 105 | 0 | 0 | 0 | 100 | 0 | 100 |
| **Total** | | | | | **721** | **673** | **1,394** |

The Codex caps cover planned extraction, one shared-evidence request per source, and repair and retry headroom. The Claude caps cover checker slots and a shared allowance for planned qualifier pages, arbitration, call-quote checks and retries. Eligible qualifier pages are a ceiling on distinct candidate pages. Actual verifier requests depend on extracted quotes and remaining capacity. Reservations include retries and interrupted launches. Subscription checks gate live dispatch at US$0 incremental spend.

Each `runs/<shard>/` under `../private-controls/task31/20261203-batch-v1` has its own `launches.json`, `work/` and `output.json`. The output index pins each source CSV and sidecar. Repeating a round or shard command resumes each affected shard at its first uncheckpointed source and preserves spent reservations. Source failures are recorded while the shard advances. A failed or budget-blocked qualifier check leaves the qualifier unverified. A provider rate limit waits for the indicated delay or 60 seconds, then retries within the cap. The pinned qualifier route takes at most one attempt per physical page, so a rate-limited qualifier check waits and moves to the next eligible page. Run the rounds in order. Each round holds the shared dispatch lock across its three workers and allows headless model CLI processes parented by those workers in the concurrency check.

## Commands

Run the preflight from the product root.

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --plan
for shard in r1s1 r1s2 r1s3 r2s1 r2s2 r2s3 r3s1 r3s2 r3s3; do
  PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard "$shard"
done
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --round 1
```

The live commands below require separate owner approval. The `0600` owner-only `authorization.json` in the private batch root must contain `plan_sha256` equal to the value below, `owner_approved` equal to `true`, and `incremental_spend_usd` equal to `0`. Live billing checks run before dispatch and on resume.

```sh
TASK31_PLAN_SHA=37a7fc7292a80e58228357a41ec5347939d50b81ca1f66f4f7bfc02fe03f2816
```

### Round 1 (35 sources)

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --round 1 --live-plan-sha256 "$TASK31_PLAN_SHA"
```

### Round 2 (35 sources)

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --round 2 --live-plan-sha256 "$TASK31_PLAN_SHA"
```

### Round 3 (35 sources)

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --round 3 --live-plan-sha256 "$TASK31_PLAN_SHA"
```

After all nine source indexes are complete, reconcile the 105 inputs from those shard outputs in frozen order. Exact-scope requests use batches of up to 40 rows, keeping each exact-scope group intact. Under the private batch root, `final/reconciled/results.json` is published with `completion-receipt.json`. Resume checks the current plan and exact result bytes against that receipt.

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --reconcile --live-plan-sha256 "$TASK31_PLAN_SHA"
```

## Review fixes

- Markdown qualifier quotes use whole-word and whole-amount matching. Null optional fields parse as absent. Reconciliation requires typed sidecars when the qualifier experiment is enabled.
- Distinct same-view groups merge repeated scope and horizon identities and retain a failure and lineage for each merged row. Empty identities share their own group when distinct identities trigger this path. The near-leaf guard still keeps the surviving identities separate.
- Task 31 pins the transitive script imports, verifies the final completion receipt on resume, and enforces saved-canary audit checks under optimized Python.
- Historical tooling requires the relevant index and answer-key pins, records a terminal state after a continuation startup failure, checks Task 25 trace and replay integrity, and validates qualifier scoring inputs and budget limits.
- Task 23 requires reader agreement on material terms before accepting consensus. An unresolved judgment with no structured claim must be resolved or supplied with a claim before sensitivity enumeration.

## Completion evidence

```sh
PYTHONPATH=src .venv/bin/python -B scripts/audit_task31_canary_flags.py
PYTHONPATH=src .venv/bin/python -B -O scripts/audit_task31_canary_flags.py
.venv/bin/python -m pytest -q tests/unit/test_task31_batch.py tests/unit/test_task30_batch_canary.py \
  tests/unit/test_task24_qualifiers.py tests/unit/test_reconcile.py tests/unit/test_results.py \
  tests/unit/test_authoritative_replay.py tests/unit/test_result_projection.py tests/unit/test_schemas.py \
  tests/unit/test_task23_review_savings_adjudication.py tests/unit/test_task31_task23_hardening.py \
  tests/unit/test_task21_mixed_adjudication.py tests/unit/test_task21_mixed_continuation.py \
  tests/unit/test_task24_scoring.py tests/unit/test_task27_leaf_mapping.py \
  tests/unit/test_task28_continuation_grading.py tests/unit/test_task28_qualifier_score.py \
  tests/unit/test_task29_qualifier_layout_score.py tests/unit/test_task31_older_hardening.py \
  tests/unit/test_visual_verifier_json.py tests/unit/test_task31_qualifier_replay.py
.venv/bin/python -m pytest -q
MR_POC_ROOT=../poc .venv/bin/python -m pytest -q tests/regression
git diff --check
```

The normal and optimized canary audits reproduced **12/26** flagged rows
for Run A and **3/8** for Run B after the reconciliation change. Both
replays matched all saved requests and preserved the contributing call IDs.

After the qualifier recovery, the focused suite passed 585 tests and 182
subtests, the full suite 1,574 tests and 677 subtests, and the qv3 regression
all 24 checks; `git diff --check` was clean. The parser tests cover text
before, after and on both sides of the object, fenced and bare, two objects,
no object and bad schemas for both verifiers. The replay tests cover exact,
recovered, narrower and missing page requests, runner errors, repair chains,
strict ordering of other stages and refusal to rebind twice.

Before the recovery, the focused suite passed 506 tests and 182 subtests. The batch tests cover
firm grouping, frozen reconciliation order and incomplete shard refusal.
They also verify that the round holds the shared dispatch lock while three
fake workers run concurrently and that the allowlist matches their PIDs.
Fake-provider tests cover interruption and resume, refusal after final-result
tampering, explicit source failures, rate limits, and reserved checker capacity.
The full suite passed 1,495 tests and 677 subtests with local Chromium
permitted to start. The qv3 saved-output regression passed all 24 checks.

The plan check confirmed that positions 1–105 each appear once, every
normalized firm stays in one shard, and each round has 35 sources. The
cumulative cap is 1,394, including 100 for final reconciliation. The maximum
shard cap is 180. The launcher rejects a cap above 200 for any shard or
1,400 for the batch.

The nine individual shard dry runs covered 105 sources and 440 request
probes. The parallel round-1 dry run covered 35 sources and 153 request
probes across three workers. Every dry run reported the same plan hash and
zero launches.

### Historical offline checks

```sh
PYTHONPATH=src .venv/bin/python -B -c 'from scripts import adjudicate_task23_review_savings as s; root=s.launcher.ROOT; scope=s.launcher.task22.read_private_file(root / "scope.json", s.launcher.SCOPE_SHA); s.load_reference(root, scope, "1e07accaefeb837fb3e93f5e82c573e152e9d659950be7e89e057a264cc3ff31", s.source_catalog(root, scope))'
PYTHONPATH=src .venv/bin/python -B -O scripts/report_task25_repeat_traces.py \
  ../private-controls/task24/20261203-qualifier-slot-pilot-v1
PYTHONPATH=src .venv/bin/python -B scripts/replay_task25_pdf_qualifiers.py \
  --task24 ../private-controls/task24/20261203-qualifier-slot-pilot-v1 \
  --seal ../private-controls/task25/20261203-pilot-noise-v1/pdf-image-review.json \
  --seal-sha256 cd12c22eecc7a717de08f23f80c31c2c7f5f185b04722ff55d37e2ffdf6c5bfd
.venv/bin/python -m pytest -q tests/unit/test_task29_qualifier_layout_score.py \
  tests/unit/test_task31_older_hardening.py -k 'task29 or qualifier_layout'
PYTHONPATH=src .venv/bin/python -B scripts/replay_task29_qualifier_verifier.py
```

The Task 23 offline adjudication stopped at the sealed reference. All 17
former consensus groups require resolver review under the stricter check.
The seal already contains resolver judgments for 28 other groups. A revised
score requires the missing judgments. The three phase-lock digests and the
published score digest still match the Task 23 brief. The old sensitivity
code could count a null claim as supported. The sealed Phase A lock had zero
unresolved judgments with null claims.

Task 25's trace report passed with optimization enabled. PDF replay
preserved all eight prior acceptances and recovered 13 qualifier quotes with
zero model launches. Task 29's targeted suite passed 11 tests and the
saved-response replay passed with zero launches. The pre-fix and updated
Task 29 `plan_bytes` produced identical bytes on the previous Task 31 plan.
Building and hashing that plan succeeded with Task 29's `budget` disabled.
Its plan fields other than `pins` retained the same digest
(`e17f96cfe8241546599f4b22ddc85263db1b96ee5eae603466b13e7216ececd2`).
