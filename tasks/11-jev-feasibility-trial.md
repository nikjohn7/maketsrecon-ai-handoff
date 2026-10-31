# Task 11 - TypeSafe Jev feasibility trial

Status: TRIAL COMPLETE - no product change. Any integration needs its own brief.
Milestone: outside M2. Does not change Tasks 07-10.

## Authorization - 2026-10-31

The user created a TypeSafe API key and asked for a live test. They then
explicitly approved using existing real data, because the possible cost saving
makes the test important. This covers one read-only trial only. It does not
approve TypeSafe as a provider for the product or settle `PRODUCT_PLAN.md`
section 14. Budget: hard cap of $1.

Sent to TypeSafe: quotes, analyst reasoning, commentary, page text, document
openings and off-list asset names from the qv3 reference and the corrected
control `20261028-corrected01`, plus synthetic text and taxonomy labels. Request
logs stayed in a session scratchpad outside the repository. The POC and private
controls were only read. No client text is recorded here.

## Method

Model `jev-1.14.0`, pinned. Thresholds were fixed before any call: at least 0.7
reads as yes, at most 0.3 reads as no, anything between is unsure. Question
wording was not tuned after seeing answers, so these are first-attempt results.
Recorded model decisions are a reference, not ground truth. Altered rows are
real calls changed on purpose to test error detection.

## Results

Spend: 1,122 calls and about 936k input tokens, about $0.04.

| Check | Result |
| --- | --- |
| Synthetic set (129 cases, chosen partly to expose current code) | 0 wrong, 8 unsure. Current code on the 100 cases it could answer: 42 right. Repeat pass: largest drift 0.1, no Choice flips |
| Table/visual claim on the cited page (84 real rows) | 48 yes, 11 unsure, 25 no |
| Same rows with the view flipped (54 rows) | 0 yes, 2 unsure, 52 no |
| Checker on 200 real calls: Opus raised a question on 19 | Jev also flagged 7 and missed 12, including the only fail |
| Checker: Opus clean on 181 | Jev flagged 37, mostly as a middling stance score |
| Checker evidence strength | 154 of 200 same grade; 0 of 11 thin caught |
| Altered checker rows | Flipped view: 2 of 137 accepted. Wrong asset: 6 of 200 accepted |
| Same call (25 scope and near-leaf pairs) | 20 agree, 4 unsure, 1 disagrees. Scope pairs had no recorded negatives |
| Extraction chunks (22 text chunks, 17 with calls) | 3 skipped at 0.3, 0 calls lost, 13% of prompt characters saved |
| Flagged PDF pages (25, of which 6 produced evidence) | 9 skipped at 0.3, 0 evidence pages lost; all 9 from one document |
| Off-list suggestions (28 names) | 19 suggested: 16 look right on an unvalidated read, 3 doubtful or wrong |
| Wrong-document preflight (15 mismatched pairs, no false alarms on 15 true pairs) | 8 caught, 7 missed |
| Publication dates (15 documents) | 10 picks, 5 with no candidate; at least 1 confident wrong pick (a previous publication's date) |

Reported Claude spend on the same four control documents: checker $1.33, digest
$0.72, firm pages $0.35, near-leaf $0.13, scope $0.13, shared evidence $0.03,
arbiter $0.01. Extraction used 2.8M input tokens on another provider with no
reported dollar cost.

## Conclusions

- Do not replace the Opus checker. Jev is lenient on the subtle judgments that
  Opus flags, and misses thin evidence.
- Strongest candidate: a claim-on-cited-page check added to the table/visual
  gate. It needs a decision on what a "no" does, since 30% of real rows read no,
  and terse dial quotes need separate testing.
- Cost candidates: skipping no-call extraction chunks and flagged pages. Both
  rest on very few documents, and page text cannot see charts.
- Useful without a cost case: off-list suggestions for analysts.
- Weak: wrong-document preflight, and date picks when only one candidate exists.

## Limits

Four control documents and 15 qv3-family documents. First-attempt wording. No
held-out set. Recorded decisions may themselves be wrong. Jev's arbiter, digest,
firm-page and extraction work was not tested.
