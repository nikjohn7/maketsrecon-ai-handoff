# Task 11 - TypeSafe Jev feasibility trial

Status: TRIAL COMPLETE - no product change. Recording completeness is limited
as described below. Any integration needs its own brief.
Milestone: outside M2. Does not change Tasks 07-10.

## Authorization - 2026-10-31

The user created a TypeSafe API key and asked for a live test. They then
explicitly approved using existing real data, because the possible cost saving
makes the test important. This covers one read-only trial only. It does not
approve TypeSafe as a provider for the product or settle `PRODUCT_PLAN.md`
section 14. Budget: hard cap of $1.

Sent to TypeSafe: quotes, analyst reasoning, commentary, page text, document
openings and off-list asset names from the qv3 reference and the corrected
control, plus synthetic text and taxonomy labels. The POC and earlier private
controls were only read. Client-derived results and conclusions are retained
only in the private trial archive, not in this source tree.

## Method and limits

Model `jev-1.14.0`, pinned. Thresholds were fixed before any call: at least 0.7
reads as yes, at most 0.3 reads as no, anything between is unsure. Question
wording was not tuned after seeing answers. Recorded decisions are a reference,
not ground truth. Altered rows were changed on purpose to test error detection.

The trial assessed classification questions, including whether to skip text
extraction chunks and flagged PDF pages. It did not test full call extraction,
arbiter decisions, digest generation or firm-page output quality. The sample
was small, had no held-out set, and recorded reference decisions may be wrong.
Measured outcomes, costs and recommendations are in the private report.

## Recording audit - 2026-10-31

The original files were written under
`/private/tmp/claude-502/-Users-nikhil-Documents-nik-coding-marketsRecon-product/7cb440ac-99dd-53e2-b824-6929a248f92b/scratchpad/`.
They were not written by the product recorder described in
`docs/MODEL_RECORDING.md`.

The review fix preserved byte-verified copies in the private sibling directory
`../private-controls/task11/20261031-trial-audit/`:

- `work/model-records/jev_log.jsonl` and `jev_replay_log.jsonl`: successful
  request/response pairs, with model, state, questions, answers and usage.
- `work/model-records/jev_trial.py` and `jev_replay.py`: the trial code.
- `work/model-records/jev_results.json` and `jev_replay_results.json`: detailed
  outcomes, including client-derived measurements.
- `TRIAL_RESULTS.md`: the original outcome report and conclusions, removed
  from this brief.
- `manifest.json`: source location, relative archive paths, byte sizes,
  SHA-256 hashes, successful-pair counts and recording limits.

For a read-only audit, verify each file's size and SHA-256 against the manifest,
parse each JSONL line as one request/response pair, and compare pair counts and
response usage with the saved result summaries. Do not execute the trial
scripts: they can send new requests. The original scratchpad remains unchanged.

These logs lack per-attempt timestamps and a retry/failure journal. They cannot
establish that every network attempt was recorded, and the missing fields
cannot be reconstructed reliably. Archiving them does not retroactively meet
the product's recording guarantee. Any future authorized trial must record
every attempt, including retries and failures, in its private work directory.
