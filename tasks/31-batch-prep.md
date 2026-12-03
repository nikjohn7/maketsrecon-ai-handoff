# Task 31 - Canary flag check and batch prep

Run A's two regional real-estate outlooks put 27 calls into one cluster of related taxonomy labels. When the near-leaf judge proposed a merge that contradicted an earlier decision to keep calls separate, reconciliation flagged the whole cluster. The fix blocks that merge and applies the other judgments, reducing Run A from 28 of 29 flagged rows to 12 of 26 in saved-response replay.

Status: prepared offline. Branch `task/31-batch-prep` starts at `3d9dc7d`. The flag fix is `8b703d3`. Live execution needs separate owner authorization.

The refreshed plan includes the Task 20 merge and the offline review fixes
below. Separate owner approval must name the refreshed plan hash before any
live billing checks or dispatch.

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

Plan SHA-256 `b138e9008bc71d106fe61acdd5faa716a5a1b60d400cbf5d1d9b28470d03e36c`.

The launcher checks the Task 30 prompt, model and effort matrix, subscription transport, 30k target and 40k ceiling, frozen PDF selections, and five qualifier page attempts per document. It groups the 101 new sources by normalized firm before packing shards. The frozen list has no analyst companion notes, and Task 30 records the regional editions as independent inputs. Positions 1–4 enter final reconciliation through their two saved source CSVs and sidecars. `--plan` prints the frozen positions for each shard.

| Shard | Sources | Extraction requests | Planned checker slots | Eligible qualifier pages | Codex cap | Claude cap | Total cap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| r1s1 | 15 | 71 | 15 | 53 | 98 | 80 | 178 |
| r1s2 | 15 | 54 | 15 | 51 | 78 | 80 | 158 |
| r1s3 | 15 | 62 | 15 | 55 | 88 | 80 | 168 |
| r2s1 | 15 | 56 | 15 | 48 | 81 | 80 | 161 |
| r2s2 | 15 | 88 | 15 | 53 | 118 | 80 | 198 |
| r2s3 | 15 | 58 | 15 | 54 | 83 | 80 | 163 |
| r3s1 | 4 | 14 | 4 | 15 | 22 | 29 | 51 |
| r3s2 | 4 | 14 | 4 | 15 | 22 | 29 | 51 |
| r3s3 | 3 | 11 | 3 | 13 | 18 | 25 | 43 |
| **Shards** | **101** | **428** | **101** | **357** | **608** | **563** | **1,171** |
| Final reconciliation | 105 | 0 | 0 | 0 | 100 | 0 | 100 |
| **Total** | | | | | **708** | **563** | **1,271** |

The Codex caps cover planned extraction, one shared-evidence request per source, and repair and retry headroom. The Claude caps cover checker slots and a shared allowance for planned qualifier pages, arbitration, call-quote checks and retries. Eligible qualifier pages are a ceiling on distinct candidate pages. Actual verifier requests depend on extracted quotes and remaining capacity. Reservations include retries and interrupted launches. Subscription checks gate live dispatch at US$0 incremental spend.

Each `runs/<shard>/` under `../private-controls/task31/20261203-batch-v1` has its own `launches.json`, `work/` and `output.json`. The output index pins each source CSV and sidecar. Repeating the same shard command resumes at the first uncheckpointed source and preserves spent reservations. Source failures are recorded while the shard advances. A failed or budget-blocked qualifier check leaves the qualifier unverified. A provider rate limit waits for the indicated delay or 60 seconds, then retries within the cap. The pinned qualifier route takes at most one attempt per physical page, so a rate-limited qualifier check waits and moves to the next eligible page. Run the shards in the listed round order, one at a time under the shared dispatch lock.

## Commands

Run the preflight from the product root.

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --plan
for shard in r1s1 r1s2 r1s3 r2s1 r2s2 r2s3 r3s1 r3s2 r3s3; do
  PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard "$shard"
done
```

The live commands below require separate owner approval. The `0600` owner-only `authorization.json` in the private batch root must contain `plan_sha256` equal to the value below, `owner_approved` equal to `true`, and `incremental_spend_usd` equal to `0`. Live billing checks run before dispatch and on resume.

```sh
TASK31_PLAN_SHA=b138e9008bc71d106fe61acdd5faa716a5a1b60d400cbf5d1d9b28470d03e36c
```

### Round 1 (45 sources)

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r1s1 --live-plan-sha256 "$TASK31_PLAN_SHA"
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r1s2 --live-plan-sha256 "$TASK31_PLAN_SHA"
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r1s3 --live-plan-sha256 "$TASK31_PLAN_SHA"
```

### Round 2 (45 sources)

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r2s1 --live-plan-sha256 "$TASK31_PLAN_SHA"
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r2s2 --live-plan-sha256 "$TASK31_PLAN_SHA"
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r2s3 --live-plan-sha256 "$TASK31_PLAN_SHA"
```

### Round 3 (11 sources)

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r3s1 --live-plan-sha256 "$TASK31_PLAN_SHA"
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r3s2 --live-plan-sha256 "$TASK31_PLAN_SHA"
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --shard r3s3 --live-plan-sha256 "$TASK31_PLAN_SHA"
```

After all nine source indexes are present, reconcile the 105 inputs in frozen order. Exact-scope requests use batches of up to 40 rows, keeping each exact-scope group intact. Under the private batch root, `final/reconciled/results.json` is published with `completion-receipt.json`. Resume checks the current plan and exact result bytes against that receipt.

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
  tests/unit/test_task29_qualifier_layout_score.py tests/unit/test_task31_older_hardening.py
.venv/bin/python -m pytest -q
MR_POC_ROOT=../poc .venv/bin/python -m pytest -q tests/regression
git diff --check
```

The normal and optimized canary audits reproduced **12/26** flagged rows
for Run A and **3/8** for Run B after the reconciliation change. Both
replays matched all saved requests and preserved the contributing call IDs.

The focused suite passed 504 tests and 182 subtests. Fake-provider tests
covered interruption and resume, refusal after final-result tampering,
explicit source failures, rate limits, and reserved checker capacity.
The first full-suite run hit two sandbox permission errors starting local
Chromium. The same command passed 1,493 tests and 677 subtests with
Chromium permitted to start. The qv3 saved-output regression passed all
24 checks. Both working-tree and branch diff whitespace checks passed.

All nine shard dry runs reported the same refreshed plan SHA-256 and zero
launches. They covered 101 new input pairs and 428 request probes. The
plan also verified the four saved canary inputs and the transitive script
pins. The checked plan retains the 1,271-launch ceiling.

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
Task 29 `plan_bytes` produced identical bytes on the same Task 31 plan.
Building and hashing the Task 31 plan succeeded with Task 29's `budget`
disabled. The plan fields other than `pins` retained the same digest
(`e17f96cfe8241546599f4b22ddc85263db1b96ee5eae603466b13e7216ececd2`).
