# Task 15 - Jev test on recorded calls

Status: READY once Task 14 is complete.
Milestone: outside the 105 run. No product integration.

**Working rule:** fix the questions before any call and keep the test small.
No product code changes; scripts live in the private work directory. If the
budget would be exceeded, stop and ask.

## Goal

Decide, with evidence, whether TypeSafe Jev should take on any of four narrow
jobs. Jev never changes a view, a confidence score or a winner.

## Authorisation (user, 2026-11-19)

- **Scope.** One Jev test. Data sent: quotes, passage text, leaf labels and
  page images from qv3, the corrected control and the Task 14 run.
- **Budget.** Hard cap of $5.
- **Model and key.** Model `jev-1.14.0`, pinned. The key is read from the
  environment and never logged.
- **Thresholds.** At least 0.7 reads as yes, at most 0.3 reads as no; anything
  between is unsure.
- **Wording.** Freeze the first wording before any call. Allow one wording
  revision across the test, judged only on held-out documents.

## Parts

1. **Policy tags.**
   - Separate yes/no questions: relative only; conditional; forecast or
     observation only; scope narrower than the leaf (geography); scope
     narrower than the leaf (instrument).
   - State: quote, nearest heading, leaf with its category, claimed view. No
     analyst reasoning.
   - Use Kyle's 45 decisions where they establish the answer to the specific
     question. A Task 14 row supplies a label only when an explicit human
     approval is recorded for that answer. Preserve the label's provenance.
   - Intended use: review reasons only.
2. **Gate stages.** Measure agreement with the recorded model judgments
   from the corrected control and Task 14:
   - shared evidence: "Does `passage` name `asset`?" for each row;
   - scope: same claim or distinct, using horizon, sub-sector and scenario
     questions, with constructed negatives;
   - near-leaf: "same exposure?" for each pair.
3. **Taxonomy map.**
   - For each of the 396 leaves, a Choice of its closest broader leaf within
     its asset class, plus a yes/no question asking whether any broader leaf
     fits.
   - No client data is sent.
   - Output a CSV for human review. Count completed mappings, reviewed
     mappings and accepted mappings.
4. **Page triage.**
   - Select original PDF pages only from exact Markdown/PDF pairs in the
     authorised qv3, corrected-control or completed Task 14 run. For qv3,
     use the actual run source list (`md-sources-15.csv`) and verify the
     pinned qv3 reference and intake hashes (`FIXTURE_INVENTORY.md`). For the
     corrected control, verify `sources.csv` against its approved hash in
     `billing-preflight.json` and the paired files against `input-hashes.json`.
     For Task 14, use its six approved qv3 pairs. Verify each pair against
     the completed run's recorded source list and input hashes and the
     corresponding pinned qv3 pair.
   - Use the deterministic PDF inventory on the verified pair to select
     unflagged pages. Render the exact physical page, numbered from one,
     from that verified PDF. Before any page-image call, verify its private
     manifest entry linking the recorded run and source, the paired Markdown
     and PDF SHA-256 values, the unflagged inventory result, the physical
     page number and the SHA-256 of the image to be sent. Exclude and report
     any missing, mismatched or ambiguous provenance. A title match alone
     cannot establish provenance for a page.
   - Ask: "Does this page show a chart, table or dial with the firm's own
     positions?"
   - Add-only: a yes would add a page and never remove one.
   - Measure agreement with recorded visual findings for the same source
     version and physical page. Record pages without findings separately.
   - Any use of Task 13 render outputs or the wider 105-source set needs
     separate, explicit user authorisation.

## Evaluation split

Before any call, freeze a private manifest for Parts 1, 2 and 4. Record the
selection rule and any seed, document IDs and assignments, and case IDs.
For each case, record input locators and hashes plus references for any
approved labels or recorded answers.
Resolve IDs to the underlying documents across qv3, the corrected control
and Task 14. Read qv3 inputs in place.
Keep every copy, rendering and derived example in its document's set. Include
a paired case only if all contributing documents belong to the same set.
Exclude cases whose source identity cannot be verified. Reserve evaluation
calls within the same $5 cap, including both wordings if needed and any retries.

Use only tuning cases to draft and assess the first wording before choosing
whether to revise. Keep held-out inputs, labels and answers out of wording
development. Freeze that choice and all questions before any holdout calls.
If wording changes, evaluate both versions on the same fixed held-out cases
with identical state and thresholds. Otherwise, evaluate the first wording
there. Restrict the revision to parts with a usable holdout and report any
coverage gaps. Part 3 uses the first wording for the taxonomy-only review.

Record every attempt (case ID, split where applicable, wording version,
request, response, time, status, retries, failures) in
`../private-controls/task15/<date>/` alongside the manifest.

## Done when

- The private report links the frozen manifest and wording versions.
  Report tuning and holdout results separately by wording. Use accuracy for
  human-approved labels, agreement for recorded model judgments or visual
  readings, and human-review counts for the taxonomy map.
- For each question and comparison, count planned cases, decisive answers,
  unsure answers, failed cases, and cases never attempted. Report unsure
  and failure rates over attempted cases. Calculate accuracy or agreement
  as matches divided by decisive answers with an applicable reference.
  Include the numerator, denominator, total reference coverage and reasons
  for missing results. Mark rates unavailable when the denominator is zero.
  Count retries in the attempt log and usage, with one outcome per case.
- For each part, report tokens, latency, cost and a one-line recommendation
  (write an integration brief, or reject).
- The Part 4 manifest proves the source and page of every image sent. The
  private report accounts for excluded pages and missing visual findings.
- This brief records only a non-client summary.
- The user decides any follow-up.
