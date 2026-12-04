# Task 32 - Exports, digests, firm pages and Word binder for the 105-source batch

Status: READY. Brief prepared on 2026-12-05. The launcher is not built yet.
The live digest and firm-page runs need a frozen plan and owner authorization
under that plan's hash.
Milestone: deliverables from the first 105-source batch.

## Goal

Produce the deliverables for the Task 31 batch from its authoritative results.
Steps 1 and 3 make no model calls. Step 2 is the only step that does.

1. **Client exports.** Verify and package the CSV/XLSX exports.
2. **Reader summaries.** Write 105 per-document digests, then 71 firm pages.
3. **Word binder.** Bind the 71 firm pages into one `.docx`.

Exports and summaries read only the reconciled results. They never choose a
winner, recompute a review flag or resolve a conflict (AGENTS.md section 3).

## Inputs (pinned)

Use the Task 31 private batch root, `../private-controls/task31/20261203-batch-v1`.
The task reads this root and never writes to it.

| Input | Value |
| --- | --- |
| Task 31 plan | `37a7fc7292a80e58228357a41ec5347939d50b81ca1f66f4f7bfc02fe03f2816` |
| `final/reconciled/results.json` SHA-256 | `69cd692595e921c2c696886e04f0fa29fef1bf2c712d861221fc051bf9a05a56` |
| `final/reconciled/completion-receipt.json` | Names the plan and results hashes above |
| Per-source run directories | The `path` of each source in the nine `runs/<shard>/output.json` indexes, with every pin rechecked |

Final reconciliation ran on 2026-12-05 with 21 of 100 launches. It produced
1,154 final rows, 431 of them flagged for review. It covered 105 documents
from 71 firms. 64 of those firms have at least one final call. The other
seven have documents but no calls: Amundi, Colliers, Deutsche Bank,
MarketVector Indexes, Morgan Stanley, Triodos Investment Management and
XPS Group. 13 documents have no final call.

Each source's run directory is
`.../work/source-NNN-attempt-00K/live/whole_document/whole_document`. Its work
sibling holds `memory.md`, `chunks.json` and the native document that
`summarize.load_run_sources` needs. For the 16 sources with a qualifier
replay, the index points at `attempt-002`. Always resolve directories through
the index, never by globbing.

## Step 1 - Client exports (no model calls)

Reconciliation has already written `output-client.csv/.xlsx`,
`failures-client.csv/.xlsx` and `export-report.md` under `final/reconciled/`.
The report shows 1,154 rows in and out, 431 review rows, 358 merged rows,
102 blank locators and 359 failure rows.

- Regenerate the exports with
  `python -m marketsrecon.export --results <results.json> --out-dir <task32>/exports`.
  The CSVs must match the Task 31 CSVs byte for byte. Compare the XLSX files
  by cell values, because the files carry write metadata. Any difference is a
  finding: stop and report it.
- Copy the verified client files into `<task32>/deliverables/exports/`, along
  with a short `README.md` that names the results hash and row counts.

## Step 2 - Digests and firm pages (model calls, authorization required)

### Stage settings (unchanged from Task 09)

| Stage | Engine | Model | Effort | Logical calls | Launch cap |
| --- | --- | --- | --- | ---: | ---: |
| Digest, one per document | claude | `claude-sonnet-5-5` | medium | 105 | 140 |
| Firm page, one per firm | claude | `claude-sonnet-5-5` | high | 71 | 95 |
| **Total** | | | | **176** | **235** |

Each cap is a total launch limit for its stage. First attempts, parse
repairs, rate-limit retries and interrupted launches all count against the
same cap. The caps do not cover the worst case. Each logical call may use up
to two parse repairs, so first attempts and repairs alone could reach 315
digest launches (105 x 3) and 213 firm-page launches (71 x 3), 528 in total.
Retries and interrupted launches are unbounded on top of that. After every
first attempt, the caps leave 35 spare digest launches and 24 spare
firm-page launches. That covers about one repair for every three calls. In
the worst case the shortfall is 175 digest launches and 118 firm-page
launches (293 in total), and the run stops before every item has an output.
A run that reaches a cap stops, records the cap, and waits for the owner.
Never raise a cap without new owner approval. Do not change
`summarize_digest.md`, `summarize_firm_page.md`, the model pins or the
efforts. Doing so is a separate prompt or model decision.

The largest firm-page call input is about 127 KB (Principal, 74 calls),
followed by JP Morgan at about 119 KB with 87 calls. Both fit the model's
context window. The plan step records each request's measured size and
refuses any request that would not fit.

### Launcher: `scripts/run_task32_summaries.py`

Follow the `run_task31_batch.py` pattern. Reuse its helpers rather than
copying them.

- **Plan.** Write a frozen plan in a new owner-only private root,
  `../private-controls/task32/<YYYYMMDD>-deliverables-v1/`. The plan pins:
  - the Task 31 plan, results and receipt hashes;
  - all 105 source mappings, from position to source ID to indexed run
    directory, with the index pins rechecked;
  - the digest and firm-page prompt hashes;
  - the model matrix and the caps;
  - the launcher, `summarize.py` and their transitive imports.
- **Dry run** with no live argument. It prints the plan hash and a request
  count with zero launches. It builds every digest and firm-page request with
  a fake runner. The firm-page probes use placeholder digests: their contents
  are synthetic, but the requests run through the real code path.
- **Authorization.** Live dispatch needs `authorization.json` in the new root,
  owner-only (`0600`), with `plan_sha256`, `owner_approved: true` and
  `incremental_spend_usd: 0`. The subscription billing preflight and the
  concurrency check run before dispatch and on resume.
- **Order.** Run one worker, under the shared dispatch lock. All 105 digests
  run first, in frozen position order. Firm pages run only after all 105
  digests exist and validate, in sorted firm-key order.
- **Records.** Pass an explicit `RecordingContext` rooted under
  `<task32>/model-records/`. Do not let the default context write
  `model-records/` into a Task 31 work directory. Use one launch journal for
  the whole run, `<task32>/launches.json`, and count against the caps from it.
- **Checkpoint and resume.** Checkpoint after each digest and each firm page.
  Repeating the command resumes at the first missing output, and spent
  reservations are kept. Write provenance per source and per firm, so a
  repeated `run_digests` call cannot overwrite an earlier provenance file.
- **Failures.** A digest or firm page that is still invalid after two repairs
  becomes an explicit failure record. The stage carries on to the next item.
  Firm pages start only when no digest has failed. If any digest has failed,
  stop and report it to the owner.
- **Completion receipt.** Write `<task32>/summaries/completion-receipt.json`,
  binding the plan hash to the hash of every digest and firm page.

Outputs go in `<task32>/digests/<source_id>.json` and
`<task32>/firm-pages/<firm-slug>.md`, with a `.results.json` stamp beside
each firm page.

Summaries depend on the effective reviewed result (PRODUCT_PLAN.md section 6).
Analyst review (Task 10) is still blocked, so these are **pre-review drafts**.
Give every deliverable a draft label and record the results hash. After a
material review change, regenerate the summaries or withhold them.

## Step 3 - Word binder (no model calls)

`python -m marketsrecon.summarize bind --pages <task32>/firm-pages --out <task32>/deliverables/binder.docx --title "<title>"`

The pages are bound in filename order, which is firm-slug order. The title
must carry the draft label and the date range of the batch. Check the result:
71 firm sections and 70 page breaks after the title page, every `## Sources`
link working, and no leftover Markdown markers.

## Owner decisions before the live run

1. **Pre-review drafts.** Generate summaries now from unreviewed results,
   labelled as drafts? Recommended: yes. The plan uses the firm pages and
   binder to inform the open question of how analysts review.
2. **Firms with no calls.** Include the seven firms with documents but no
   final calls? Recommended: yes, as theme-only pages. `run_firmpages`
   includes every firm in the batch by default.
3. **Caps.** 140 for digests and 95 for firm pages (235 in total), at US$0
   incremental spend. These are total launch limits shared by first
   attempts, repairs, retries and interrupted launches. They allow 59 launches
   beyond first attempts, against a worst case of 528 launches before retries
   (a 293-launch shortfall). A run that needs more stops at the cap.
4. **Where the live command runs.** The concurrency check counts a busy
   Remote Control `claude --print` worker as a running model process. The
   agent that runs the command is such a worker, so a live command started
   from a Remote Control session always fails the check. The owner runs the
   live command from a plain terminal, as for the Task 31 reconciliation.

## Done when

- The regenerated exports match Task 31 as described in Step 1, and the
  packaged exports and their README exist.
- The launcher has unit tests with fake runners covering:
  - the plan pins and refusal on any pin mismatch;
  - index-based resolution of source directories, including `attempt-002`;
  - records written only under the Task 32 root;
  - cap enforcement and resume after interruption;
  - a failure record after repairs run out;
  - firm pages refused while any digest is missing or failed;
  - verification of the completion receipt.
- The dry run reports the plan hash and the request count with zero launches.
- After the live run:
  - 105 digests and 71 firm pages exist, each stamped with the results
    file's `content_sha256`;
  - launches are within each stage cap;
  - a no-model replay from the saved records reproduces every digest and
    firm page byte for byte.
- `binder.docx` passes the Step 3 checks.
- The focused suite, the full suite, the qv3 regression and
  `git diff --check` pass.
- `STATE.md` and this brief record the results.

## Commands

Fill these in once the launcher exists.

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_task32_summaries.py --plan
PYTHONPATH=src .venv/bin/python -B scripts/run_task32_summaries.py --exports
PYTHONPATH=src .venv/bin/python -B scripts/run_task32_summaries.py --summaries            # dry run
TASK32_PLAN_SHA=<from --plan>
PYTHONPATH=src .venv/bin/python -B scripts/run_task32_summaries.py --summaries --live-plan-sha256 "$TASK32_PLAN_SHA"   # owner, plain terminal
PYTHONPATH=src .venv/bin/python -B scripts/run_task32_summaries.py --replay               # no model
PYTHONPATH=src .venv/bin/python -B scripts/run_task32_summaries.py --bind
```

## Completion evidence

None yet.
