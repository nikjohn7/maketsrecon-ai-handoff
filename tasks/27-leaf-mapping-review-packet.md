# Task 27 - Blind leaf-mapping review packet

Packet and offline scorer completed on 2026-12-03 AEDT on
`task/27-leaf-mapping-review-packet`, stacked on
`task/26-missed-anchor-trace` at `5931bae`. The owner's answers are pending.

## Objective and evidence boundary

[Task 26](26-missed-anchor-trace.md) traced 80 anchor/run misses across the
four saved [Task 24](24-qualifier-slot-pilot.md) runs. Leaf or scope
mismatches accounted for 44 cells and `taxonomy_no_match` for 21. Give the
owner a blinded comparison to adjudicate whether the documented wording
supports either candidate leaf. Use the saved Task 24 runs and the locked
[Task 25](25-pilot-noise-and-qualifier-gaps.md) and Task 26 receipts.

Zero product model launches. Preserve product code, prompts, defaults and
model settings. Write source excerpts, the answer sheet and the sealed
origin key only under `../private-controls/task27/`. The repository records
counts, opaque identifiers and hashes for private evidence. The owner
completes the review after packet delivery.

## Work and acceptance

1. Verify the saved receipt hashes and classify all 44 cells by leaf and
   substantive scope. Record any ambiguous witness rule and the split.
2. Publish up to 40 distinct cases. Prioritize anchor/system-leaf pairs,
   taxonomy failures with the saved guesses, the two never-emitted
   anchors, and same-prompt relabels. Verify every excerpt and its source
   locator. Give each choice the same treatment in the packet and seal the
   randomized option origins separately.
3. Ship a standalone offline scorer. Test invented answers for each
   verdict, wording site, and capture rule. Preserve the 41 agreed anchors
   as the capture denominator and account for the saved run paths that can
   actually contribute to capture.
4. Obtain independent review, run the full unit set, verify seed assets and
   qv3 positive and expected-negative gates, and run strict corrected-control
   replay. Record exact commands, update `STATE.md`, and commit locally.

## Completion evidence

The assembly matched 80 cells and 338 witness paths to the 63 pinned
attempts and four authoritative results. It reproduced the 41 agreed
anchors and verified both snapshots and all 11 selected page images.
Independent review matched all 68 excerpts to the exact frozen offsets,
verified 30 page links and all 40 blank answer rows, and cross-checked the
scorer's 25 eligible published witnesses against locked row support,
contributing lineage and retained passages. The final packet uses
randomized A/B order without origin labels. Independent review rechecked
the revised packet after the taxonomy path formatting was corrected.

```sh
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B -m pytest \
  -p no:cacheprovider -q --tb=short tests/unit/test_task27_leaf_mapping.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
  MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

- Seven invented-answer tests passed. They cover both option orientations,
  verdicts in all three wording sites, repeated anchor IDs across distinct
  cases, invalid sheets and the key hash. An all-acceptable invented leaf
  review exercised the scorer against the sealed case inventory and the
  blank sheet was rejected as incomplete.
- All 15 seed assets matched their pins. The host Chromium wrapper passed
  1,377 unit tests and 589 subtests, 24 positive qv3 checks and both
  expected-negative fixture checks. It verified 199 reference artifacts
  and 32 intake documents with zero changed entries in either checkout.
  The first run passed the test gates and detected three cache changes
  from a concurrent focused test. The settled-checkout rerun passed the
  file-integrity gate.
- Strict corrected-control replay matched 42 recorded requests,
  configurations and judgments, 19 upstream files and nine projections.
  It validated 101 results and 99 failures with zero model calls.

## Review handoff

### Mismatch split

| Wording site | Different leaf, same scope | Same leaf, different scope | Both different |
| --- | ---: | ---: | ---: |
| Main text | 14 | 0 | 0 |
| PDF prose | 13 | 0 | 0 |
| Designed layout | 13 | 0 | 4 |
| **Total** | **40** | **0** | **4** |

The split uses the source-bound affirmative witness in main text and the
first Task 26 witness on each PDF-led cell. It follows Task 26 in crediting
an explicitly grounded scoped component of a combined emission. Requiring
the whole emission to match the scope moves three R2 cells into the last
column and yields 37, 0 and 7.

### Packet inventory

| Item type | Main text | PDF prose | Designed layout | Items |
| --- | ---: | ---: | ---: | ---: |
| Leaf mismatch | 5 | 5 | 5 | 15 |
| `taxonomy_no_match` | 2 | 2 | 10 | 14 |
| Never emitted | 2 | 0 | 0 | 2 |
| Same-prompt relabel | 2 | 7 | 0 | 9 |
| **Total** | **11** | **14** | **15** | **40** |

The 15 distinct anchor/leaf pairs come from 13 anchors. Fourteen distinct
recorded guesses represent the direct taxonomy-failure paths for nine
anchors. The nine relabels compare two validated passages with a shared
source excerpt and different exclusive leaf assignments in the compared
requests. Three of those pairs also changed the saved direction.

| Private path | SHA-256 |
| --- | --- |
| `../private-controls/task27/20261203-leaf-mapping-review-v1/packet.md` | `a8f8b3a0dc2142c6790482f37df3d60f833f5e60879313cdbdaf20dfa8ae70e2` |
| `../private-controls/task27/20261203-leaf-mapping-review-v1/answers.csv` (blank) | `2f57e79e5d246874a4d47318e93aacdfd992f7d7b792ed5931ed99f331ed4189` |
| `../private-controls/task27/20261203-leaf-mapping-review-v1/sealed/origin-key.json` | `9fe7384d0822bff6fdab85ab4ec06cc3cc1e80db6bbf83e84d8cd8fc03c05c45` |

### Scorer

After the owner finishes the CSV, run from the product root.

```sh
TASK27_ROOT=../private-controls/task27/20261203-leaf-mapping-review-v1
.venv/bin/python -B scripts/score_task27_leaf_mapping.py \
  "$TASK27_ROOT/answers.csv" "$TASK27_ROOT/sealed/origin-key.json" \
  --key-sha256 9fe7384d0822bff6fdab85ab4ec06cc3cc1e80db6bbf83e84d8cd8fc03c05c45
```

Scoring reports verdict counts by item type and wording site. Either
selected relabel option belongs to a saved system run. The agreed-anchor
denominator stays 41 and the saved R1, R2, Q1 and Q2 baselines are 13, 14,
17 and 17. A system-right or both-acceptable answer earns extraction
credit when the arm emitted that locked leaf for the scoped direction.
Published capture also requires a supported saved final row under that
leaf with the contributing witness passage. Capture counts each anchor
once per arm. Accepted guesses and expected emissions still measure
mapping quality and omissions through their own verdicts.

### Skipped and unverified

- The 14 archived guesses have no locked paths. Both options use the same
  presentation in those pairs. The packet links to the complete taxonomy
  separately. Familiarity with its contents can still suggest origin.
- Three dual-validated co-emission leads duplicated another comparison.
  The cap excluded the other two co-emission comparisons. One additional
  relabel lead had a failed evidence check. The packet uses the direct
  taxonomy-failure paths and leaves contextual guesses unreviewed.
- The owner's leaf and emission judgments, and the resulting per-arm
  capture counts, remain pending. The saved support grades were on the
  final row versions, and Task 27's scoped leaf judgments are for the owner.
- Zero product model launches.
