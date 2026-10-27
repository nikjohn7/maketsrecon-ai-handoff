# Task 04 - Review findings on seeded engine

Status: CODE COMPLETE - taxonomy owner decision and PR thread handling remain
open. The user requested validation and fixes of the pasted findings on
2026-10-27. No model or paid control run was authorized or performed.

## Scope and results

The reported defects were checked against the implementation. Corrections cover
model-response validation and failures, ingestion, path resolution, confidence,
evidence and reconciliation, cross-firm digest matching, safe spreadsheet
exports, model CLI validation, tests, prompts, hooks and asset integrity.
Export preserves unresolved rows and review flags for reconciliation instead
of deciding winners itself. The explicit client CSV decoding option is only
for files written using the current spreadsheet-safe encoding.

The locked taxonomy assigns `RE - Canada` to a UK category. The discrepancy is
real, but changing it would remap the explicitly locked source. Preserve the
original bytes and seed hash until the taxonomy owner authorizes a corrected
locked source. `CURRENT_ASSET_HASHES.json` records current product assets;
`SEED_PROVENANCE.md` retains the original source hashes.

The PR threads remain untouched: `gh` is unavailable and no GitHub connector
was available. Reply to the taxonomy thread with the locked-source reason and
resolve it only when the PR's review process permits. Check the live threads
for any other findings needing a disposition.

## Validation and independent review

- `.venv/bin/python -m pytest -q`: 495 passed, 464 subtests passed.
- `.venv/bin/python scripts/check_seed_assets.py`: passed current asset hashes,
  per-source inventory prefixes and the original locked taxonomy hash.
- `env -u MR_POC_ROOT .venv/bin/python -m pytest tests/regression`: expected
  exit 4 with `qv3 reference unavailable`.
- `git diff --check`: passed.
- Independent read-only review checked the output, prompt, asset and arbiter
  changes. Findings about preserved review notes, stronger near-leaf flags,
  taxonomy hash enforcement and spreadsheet re-export were addressed; the
  final spreadsheet codec was separately reviewed.

The seeded qv3 fixtures cannot replay extraction or model judgments. Prompt
changes are not validated for model quality by unit tests and need a separately
authorized control when an appropriate baseline and budget are agreed.
