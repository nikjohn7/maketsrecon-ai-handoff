# Task 09 - Exports and summaries consume authoritative results

Status: READY - Task 08 complete; await the user's instruction to start.
Milestone: M2 (authoritative results), step 3 of 4.

## Objective

Exports, digests and firm pages read only the authoritative results file.
None of them can pick a winner, recompute a review flag or resolve a conflict.
Remove the legacy second decision paths.

## Dependencies

- Task 08 complete: the results file is produced and validated, and the CSV
  projections are proven equal.

## Recorded decisions - 2026-10-29

- **Delete the legacy decision paths:**
  - `summarize.reconcile_firm_calls` and its winner rules;
  - the `crosscheck` / `agent_verdict` input and loader in `summarize.py`;
  - the unused export functions `recompute_review_flags` and
    `resolve_shared_keys`.
  Their removal is a separate refactor commit. Measured before this
  decision: on qv3 (225 rows) and the corrected control (101 rows) these
  functions change nothing, and every firm-call key is single.
- **Summary validation runs are authorized,** bounded as follows:
  - Scope: only the changed digest and firm-page requests on the corrected
    control's four approved documents (at most 4 digests and 3 firm pages).
  - Limit: at most 10 actual launches, including repairs, with at most two
    repairs per logical call.
  - Settings: the Task 04 model matrix (digest `claude/claude-sonnet-5-5/medium`,
    firm pages `claude/claude-sonnet-5-5/high`).
  - Billing: subscription-authenticated CLIs only, with a fresh billing
    preflight. No paid API, credits or account changes.
  - Procedure: a plan-only pass first, then reuse of byte-identical requests,
    and a no-model replay afterwards.
  - Location: a fresh private sibling root under `private-controls/task04/`.
    Earlier controls stay unchanged.
- **Review organization (provisional).** By firm, pending client
  confirmation. Firm pages group results by firm either way. Any other
  review ordering waits for the confirmed answer.
- **Consumer-only field swaps (confirmed 2026-10-31).** The user explicitly
  left export and summary readers in contract section 6 for this task. Replace
  `summarize._date_key`'s cell parsing with document `date_iso`, and near-leaf
  export annotation/note readers with structured review reasons. Task 08
  completed the producer path and retained the saved-CSV compatibility boundary.

## Scope

1. **Export.** Client CSV/XLSX and the failures files are built from the
   results file.
   Task 08 already publishes validated output/failure/audit projections and
   client twins in `reconciled/`; this task changes consumer entrypoints to
   load that results file directly, without re-reading source intermediates.
2. **Digests.** Each digest receives the authoritative results whose lineage
   includes that document's passages, instead of the per-document run output.
3. **Firm pages.** Firm pages receive each firm's results directly. An
   unresolved result keeps all its views and is shown as unresolved. Each
   page records the results-file version it was generated from, so a later
   change can mark it stale.
4. **Removals.** Delete the legacy paths above, along with their tests and
   documentation references, in a separate refactor commit.

## Boundaries and decisions to ask about

- If the digest or firm-page prompt text must change to describe the new
  input, stop and ask. That is a prompt change, which needs its own approval
  and its own commit.
- If the changed requests would need more than the authorized 10 launches,
  stop before launching and ask.

## Acceptance checks

- Corrected-control client CSV/XLSX produced from the authoritative results
  file are logically identical to today's, or each difference is explicitly
  reviewed and approved.
- qv3 remains a compatibility comparison against saved outputs through the
  existing deterministic regression path. It has no complete contract file:
  candidates and checker verdicts were not saved. Do not reconstruct those
  fields or claim that qv3 exports consume an authoritative results file.
- No remaining code path re-selects a winner or recomputes a review flag
  outside reconciliation. A test enforces this, for example by asserting that
  consumers use only results-file fields.
- Regenerated digests and firm pages stay within the launch cap. A no-model
  replay reproduces them. Content review confirms that firm pages show the
  same final calls as the export, including the Tikehau Duration row and the
  Neuberger AI scope difference.
- The unit and qv3 gates pass, the POC and private references are unchanged,
  and independent review passes.

## Excluded

Analyst decisions, dashboard work, prompt changes without approval, the API
adapter, and any other model runs.
