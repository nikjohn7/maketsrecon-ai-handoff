# Task 31 - Canary flag check and batch prep

Run A's two regional real-estate outlooks put 27 calls into one cluster of related taxonomy labels. When the near-leaf judge proposed a merge that contradicted an earlier decision to keep calls separate, reconciliation flagged the whole cluster. The fix blocks that merge and applies the other judgments, reducing Run A from 28 of 29 flagged rows to 12 of 26 in saved-response replay.

Status: prepared offline. Branch `task/31-batch-prep` starts at `3d9dc7d`. The flag fix is `8b703d3`. Live execution needs separate owner authorization.

Merge follow-up: the Task 20 review merge changed pinned files, so the plan
hash and commands recorded below are historical and must not be used for live
dispatch. Refresh and validate the plan, then obtain separate owner approval.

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

Plan SHA-256 `1d78cfa16ee054cdd6bbbff8689892262353d61cbbb3f93d723aac05b7a0a237`.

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

Run from the product root. For a dry-run omit `--live-plan-sha256 "$TASK31_PLAN_SHA"`. After separate owner approval, the `0600` owner-only `authorization.json` in the private batch root must contain `plan_sha256` equal to the value below, `owner_approved` equal to `true`, and `incremental_spend_usd` equal to `0`. Live billing checks run before dispatch and on resume.

```sh
TASK31_PLAN_SHA=1d78cfa16ee054cdd6bbbff8689892262353d61cbbb3f93d723aac05b7a0a237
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

After all nine source indexes are present, reconcile the 105 inputs in frozen order. Exact-scope requests use batches of up to 40 rows, keeping each exact-scope group intact. The result lands in `final/reconciled/results.json` under the private batch root.

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --reconcile --live-plan-sha256 "$TASK31_PLAN_SHA"
```

## Completion evidence

```sh
PYTHONPATH=src .venv/bin/python -B scripts/audit_task31_canary_flags.py
PYTHONPATH=src .venv/bin/python -B scripts/run_task31_batch.py --plan
.venv/bin/python -m pytest -q tests/unit/test_task31_batch.py tests/unit/test_task30_batch_canary.py tests/unit/test_task24_qualifiers.py tests/unit/test_reconcile.py tests/unit/test_results.py tests/unit/test_authoritative_replay.py
.venv/bin/python -m pytest -q
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -m pytest -q tests/regression
git diff --check
```

All nine shard commands above passed with the live argument omitted and the same plan hash. They checked 101 input pairs and 428 initial and full-ledger request probes, with zero launches. Three shards emitted PDF font metrics notices and completed their checks. A separate coverage check matched positions 5–105 exactly once, kept every normalized firm intact, and verified all four reused source pairs.

The focused suite passed 364 tests and 101 subtests. The fake-provider tests cover a failed source, followed by an interruption and resume, a 429 wait and retry, a qualifier denied reserved checker capacity, and final publication with explicit source failures. The full suite passed 1,461 tests and 605 subtests with local Chromium permitted to start. The qv3 saved-output regression passed all 24 checks. Live subscription status, provider rate-limit format, actual conditional request demand, elapsed time and final batch output remain unverified. The task ran zero product models and used no sub-agents.
