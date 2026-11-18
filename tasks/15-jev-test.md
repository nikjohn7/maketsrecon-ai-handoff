# Task 15 - Jev test on recorded calls

Status: READY once Task 14 is complete (parts 1–3). Part 4 also needs Task 13.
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
- **Wording.** First-attempt wording. At most one revision, judged only on
  held-out documents.

## Parts

1. **Policy tags.**
   - Separate yes/no questions: relative only; conditional; forecast or
     observation only; scope narrower than the leaf (geography); scope
     narrower than the leaf (instrument).
   - State: quote, nearest heading, leaf with its category, claimed view. No
     analyst reasoning.
   - Compare with Kyle's 45 decisions and the Task 14 labelled rows.
   - Intended use: review reasons only.
2. **Gate stages.** Compare with the recorded model answers from the
   corrected control and Task 14:
   - shared evidence: "Does `passage` name `asset`?" for each row;
   - scope: same claim or distinct, using horizon, sub-sector and scenario
     questions, with constructed negatives;
   - near-leaf: "same exposure?" for each pair.
3. **Taxonomy map.**
   - For each of the 396 leaves, a Choice of its closest broader leaf within
     its asset class, plus a yes/no question asking whether any broader leaf
     fits.
   - No client data is sent.
   - Output a CSV for human review.
4. **Page triage** (after Task 13).
   - For unflagged pages of the rendered and original PDFs, ask: "Does this
     page show a chart, table or dial with the firm's own positions?"
   - Add-only: a yes would add a page and never remove one.
   - Compare with what the visual reading found.

Record every attempt (request, response, time, status, retries, failures) in
`../private-controls/task15/<date>/`.

## Done when

- A private report gives, for each part:
  - accuracy against labels or recorded answers;
  - unsure rate;
  - tokens, latency and cost;
  - a one-line recommendation (write an integration brief, or reject).
- This brief records only a non-client summary.
- The user decides any follow-up.
