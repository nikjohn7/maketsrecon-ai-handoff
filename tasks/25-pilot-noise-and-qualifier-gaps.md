# Task 25 - Explain pilot noise and close the qualifier evidence gaps

Completed offline work on 2026-12-03 AEDT on `task/25-pilot-noise-and-qualifier-gaps`,
stacked on [Task 24](24-qualifier-slot-pilot.md) at `6db36e1`.

## Scope and acceptance

- Use the frozen Task 24 sources, recorder artifacts and locked grades in
  `../private-controls/task24/20261203-qualifier-slot-pilot-v1`. Keep new
  source-bearing evidence private and report opaque identifiers and counts.
- Trace every unmatched final row and one-repeat-only captured anchor to
  the first differing stage. Separate text parts and PDF requests. Count
  raw extraction matches and calculate the supported and unsupported rows
  and captured anchors for each repeat pair's union and agreement.
- Classify all 19 PDF qualifier rejections and replay the saved extraction
  responses against the experimental fix. Require visual confirmation of
  each newly accepted quote. Check all four `qualifier_only` proposals for
  verification and attachment. Exercise each rejection class with invented
  fake-runner tests.
- Account for the 22 validated qualifiers on failure rows, their parent
  support grades, any equivalent survivor and the two anchors captured
  by both R runs and neither Q run.
- Seal an independent source-only anchor list using Task 23's definition.
  Resolve identity before opening row results, then recompute capture and
  full retention on the agreed anchors from the locked Task 24 matches.
- Run the full unit suite, seed asset checks, qv3 positive and negative
  gates and strict corrected-control replay. Obtain independent review and
  commit the verifier separately from analysis. Update `STATE.md` and this
  brief. Keep all commits local.

## Boundaries

Zero product model launches. Record any work that would need a product
launch and the exact number needed. The qualifier slot stays experimental.
Single-run prompt comparisons remain exploratory. Preserve the production
prompt, the 8,000-character default, models, Markdown prose validation and
the read-only POC. Apply the PDF evidence rules without tuning to pilot rows.

## Offline evidence

This task read the Task 24 archives in place. Task 25 review receipts live
under the owner-only **task25/20261203-pilot-noise-v1** private control
directory. The second reader received byte-identical copies of the two
frozen Markdown snapshots and their 11 selected page images in a source-only
directory. The resolver sealed the crosswalk before seeing any outcomes.

| Owner-only receipt | SHA-256 |
| --- | --- |
| `repeat-traces.json` | `ea838b18420944a643c6196e153f13d31298fd1460f9fde9620f3ab06fdc42dd` |
| `pdf-image-review.json` | `cd12c22eecc7a717de08f23f80c31c2c7f5f185b04722ff55d37e2ffdf6c5bfd` |
| `pdf-replay.json` | `18ef0c13504c89295908f4d0b5a74efe9be9dfe54b0ff4868b842b993bfc8efa` |
| `dropped-and-lost.json` | `e83b1af22835112c63d210ce246c8d085e1ba7300db5c659377aa0f34238bff7` |
| `anchor-reader/second-reader.json` | `33dd987661abcb7b10ae594667930800d44ab672d72afb7cdf4d8eca59fd1436` |
| `anchor-reader/resolver.json` | `d08848f3b86bb6fb6511b6c73d56da06afc70857bbcd366ef59825bc1e1b718b` |

## Completion evidence

```sh
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B -m pytest \
  -p no:cacheprovider -q --tb=short tests/unit/test_task24_qualifiers.py \
  tests/unit/test_run.py tests/unit/test_assemble.py tests/unit/test_recording.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
  MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/report_task25_repeat_traces.py \
  ../private-controls/task24/20261203-qualifier-slot-pilot-v1
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/replay_task25_pdf_qualifiers.py \
  --task24 ../private-controls/task24/20261203-qualifier-slot-pilot-v1 \
  --seal ../private-controls/task25/20261203-pilot-noise-v1/pdf-image-review.json \
  --seal-sha256 cd12c22eecc7a717de08f23f80c31c2c7f5f185b04722ff55d37e2ffdf6c5bfd
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/report_task25_agreed_anchors.py \
  ../private-controls/task24/20261203-qualifier-slot-pilot-v1 ../private-controls/task25/20261203-pilot-noise-v1
```

- The focused suite passed 202 tests and 24 subtests. It covers invented
  cases for all five PDF rejection classes, full numeric amounts and
  compounds, the experimental switch, scope, attachment and runner errors.
- All 15 seed asset pins passed. The host-Chromium acceptance wrapper
  passed 1,365 unit tests and 589 subtests, 24 qv3 checks and both expected
  failures for absent and altered fixtures. It reverified 199 artifacts
  and 32 intake documents and found zero changed entries in both checkouts.
- Strict corrected-control replay matched 42 recorded requests,
  configurations and judgments. It checked 19 upstream files and nine
  projections and validated 101 results and 99 failures.
- Independent integration review found clipped amounts and words,
  whole-document visual scope and startup error handling gaps. The patch
  closed them. The final review passed 43 focused cases and matched the
  recorded original and projected PDF hashes on synthetic requests.
- Offline recomputation confirmed the locked pair metrics, all 22
  failure-only qualifier paths and the receiver grades. The seal checks
  matched both reader sources and the resolver partition. The PDF script
  matched the independent reviewed page for every new acceptance.

## Findings

### First observed divergence

Every unmatched row and one-repeat-only anchor has an opaque trace from
the locked match through candidate response slots, checker indexes, source
assembly, decisions and reconciliation lineage. The tables assign each
case once, by the primary witness's request. Secondary paths and
competing candidates stay in the receipt.

| Unmatched final rows | R text 1 | R text 2 | R PDF | Q text 1 | Q text 2 | Q PDF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Extraction, no exact or traceable counterpart | 2 | 1 | 2 | 2 | 0 | 0 |
| Extraction, stance with different grounding or scope | 1 | 6 | 6 | 2 | 8 | 10 |
| Extraction, same passage under another leaf or view | 1 | 7 | 0 | 1 | 7 | 0 |
| Checker-only verdict change | 0 | 0 | 0 | 0 | 0 | 0 |
| Assembly | 1 | 2 | 0 | 0 | 1 | 0 |
| Reconciliation | 0 | 0 | 0 | 1 | 3 | 0 |
| Unresolved attribution | 0 | 2 | 0 | 0 | 2 | 0 |
| **Total** | **5** | **18** | **8** | **6** | **21** | **10** |

| Anchors captured by one repeat only | R text 1 | R text 2 | R PDF | Q text 1 | Q text 2 | Q PDF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Extraction, no exact or traceable counterpart | 0 | 0 | 1 | 0 | 0 | 0 |
| Extraction, stance with different grounding or scope | 1 | 1 | 0 | 1 | 2 | 1 |
| Extraction, same passage under another leaf or view | 0 | 1 | 0 | 1 | 1 | 0 |
| Checker-only verdict change | 0 | 0 | 0 | 0 | 0 | 0 |
| Assembly | 0 | 0 | 0 | 0 | 1 | 0 |
| Reconciliation | 0 | 0 | 0 | 0 | 1 | 0 |
| Unresolved attribution | 0 | 0 | 0 | 0 | 0 | 1 |
| **Total** | **1** | **2** | **1** | **2** | **5** | **2** |

Extraction differences account for 26 of 31 R rows and 30 of 37 Q rows,
including 16 relabels across both pairs. The other extraction cases have
omitted or changed grounding or scope on the observed path. Different
evidence strings can still express the same underlying stance. Two
near-counterparts had checker rejections after their raw evidence also
changed. Other isolated checker differences coexisted with raw and
assembly changes. The archives establish zero checker-only losses.
R assembly dispositions were stated-over-implied, arbitration and
shared-evidence. Q assembly lost one conflict. Q reconciliation
displaced four comparable candidate paths.

The trace script records the first pass. Independent reinspection of
the uncertain cases moved Q rows `774e38a5…` and `cdf05c24…` to
extraction scope changes, `ebe1cc1b…` and `307b36ca…` to
reconciliation (`dec_79468d61…`, `dec_40a07ea0…`), and
`330f0fc8…` to assembly (`dec_fd63e549…`). The remaining four uncertain
rows retained their primary candidate in both repeats. They had different
locked claim classes and mixed upstream differences.

Among one-repeat-only anchors, `7f83899b986e…` lost part of the scope at
extraction and `9b294d83b90f…` was displaced in reconciliation. The
same-direction candidates for `a7ee7165a99a…` reached assembly and lost
an unresolved conflict. Their scope and qualifiers varied, so their
counterfactual capture remains uncertain. For `ca62ef6e5d8a…`, one path
passed the checker and failed deterministic PDF evidence validation.
An alternate row reached the output and was graded unsupported.

The largest directly observed source of repeat variation was extraction.
The pilot cannot establish a prompt effect on overall capture from single
runs.

### Extraction agreement

The raw match key requires the same source and request, leaf, view, ordered
normalized evidence spans and, on PDF requests, cited physical pages.
Repeated keys pair one to one in response order. The denominator excludes
`qualifier_only` proposals, which never assert a call.

| Pair | Request | Candidates, first / second | Exact matches |
| --- | --- | ---: | ---: |
| R1 / R2 | Text part 1 | 33 / 35 | 22 |
| R1 / R2 | Text part 2 | 48 / 44 | 27 |
| R1 / R2 | PDF | 36 / 34 | 0 |
| **R1 / R2** | **All** | **117 / 113** | **49 (41.9% / 43.4%)** |
| Q1 / Q2 | Text part 1 | 26 / 29 | 6 |
| Q1 / Q2 | Text part 2 | 48 / 50 | 18 |
| Q1 / Q2 | PDF | 48 / 54 | 7 |
| **Q1 / Q2** | **All** | **122 / 133** | **31 (25.4% / 23.3%)** |

### Union and agreement

The union coalesces each locked one-to-one row match and credits support
when either copy is supported. The agreement set requires both copies to
be supported. There were zero mixed-support pairs. Agreement anchor counts
require the same anchor to be captured by both copies of a matched row.
At arm level, each pair captured 19 of the same anchors across all rows.

| Pair | Set | Rows | Supported | Unsupported | Captured anchors |
| --- | --- | ---: | ---: | ---: | ---: |
| R1 / R2 | Union | 55 | 49 | 6 | 23 |
| R1 / R2 | Agreement | 24 | 23 | 1 | 16 |
| Q1 / Q2 | Union | 67 | 58 | 9 | 28 |
| Q1 / Q2 | Agreement | 30 | 26 | 4 | 16 |

### PDF qualifier rejections

| Primary cause | Q1 | Q2 | Total |
| --- | ---: | ---: | ---: |
| Scrambled text layer | 4 | 2 | 6 |
| Line wrapping or hyphenation | 6 | 7 | 13 |
| Image-only wording | 0 | 0 | 0 |
| Wrong request page | 0 | 0 | 0 |
| Wording absent | 0 | 0 | 0 |

The image reader confirmed verbatim wording for all 19 in the original
request's page range. Three parent locators named a different page within
that range. Qualifier evidence now records the page that contains its own
wording. Token-preserving typographic and line-wrap normalization runs
page by page. Remaining misses can use the shared verbatim visual verifier
on a PDF projection with only one visible physical page. A paraphrase,
missing page, elided sequence, or failed verification leaves a qualifier
failure and preserves the parent call for normal judgment.

The offline replay parsed all ten saved Q PDF responses and replayed all
27 proposals. All eight historical acceptances kept their original
physical page. All 13 new text-layer acceptances matched the physical
page in the independent image review.

| Replay of the 19 old failures | Q1 | Q2 | Total |
| --- | ---: | ---: | ---: |
| Validated deterministically | 6 | 7 | 13 |
| Correctly rejected as absent, wrong-page or non-verbatim | 0 | 0 | 0 |
| Required a visual verdict | 4 | 2 | 6 |
| Validated later-only proposals with a unique correct attachment | 2 | 2 | 4 |

Replaying attachment against the saved source-stage survivors and their
final lineage attached all four `qualifier_only` proposals to the
independently confirmed row. The two Q1 recipients already carried the
same wording in Markdown. The two Q2 recipients gained a PDF quote
without an exact existing qualifier on the row. No match was ambiguous.

### Validated qualifiers on failure rows

There were 22 emissions across 21 parent candidates and 19 failure rows.
The locked blinded grades cover published row versions. None of these
exact dropped parent versions was graded. A checker verdict or a grade
on a surviving equivalent supplies separate evidence.

| Parent failure reason | Q1 | Q2 | Total |
| --- | ---: | ---: | ---: |
| `taxonomy_no_match` | 1 | 5 | 6 |
| `checker_sign_mismatch` | 1 | 0 | 1 |
| `evidence_check_failed` | 0 | 4 | 4 |
| `implied_challenges_stated` | 1 | 1 | 2 |
| `unresolved_conflict` | 1 | 0 | 1 |
| `arbitrated_out` | 0 | 1 | 1 |
| `shared_evidence_weaker_fit` | 1 | 1 | 2 |
| `superseded_by_reconcile` | 3 | 2 | 5 |

Nine emissions had a supported same-arm receiver, seven with an equivalent
stance and two on a narrower supported leaf. Three were fully expressed,
four were partially expressed, and two applicable limits were missing.
One more equivalent core stance survived on an unsupported row. Twelve
emissions had no equivalent in the same arm. Four of those have a related
supported row in another arm.

The separate source reading found seven parents supported as scoped,
four with a supported stance and an invalid literal quote, and two with
supported wording and an unmapped label. The other nine included
commentary, a different horizon, a narrower stance, or an unsupported
scope. These are source-reading judgments outside the locked grades.

| Arm | Qualifier ID prefix | Parent failure | Supported same-arm receiver and limit |
| --- | --- | --- | --- |
| Q1 | `f21a379106da` | `checker_sign_mismatch` | None |
| Q1 | `bde15c8314a6` | `implied_challenges_stated` | None |
| Q1 | `a83db1ca46cc` | `superseded_by_reconcile` | Equivalent, applicable limit omitted |
| Q1 | `05fbb25b8086` | `taxonomy_no_match` | None |
| Q1 | `d075ab62a50e` | `superseded_by_reconcile` | Equivalent, partly retained |
| Q1 | `685620d38f49` | `superseded_by_reconcile` | None |
| Q1 | `6ced021b2501` | `shared_evidence_weaker_fit` | Narrower winner, fully retained |
| Q1 | `6fd668a96be4` | `unresolved_conflict` | None |
| Q2 | `bde15c8314a6` | `implied_challenges_stated` | None |
| Q2 | `a83db1ca46cc` | `superseded_by_reconcile` | Equivalent, applicable limit omitted |
| Q2 | `f32e3448abf4` | `taxonomy_no_match` | None |
| Q2 | `08cce5a18ad2` | `taxonomy_no_match` | None |
| Q2 | `ac7bc56e3f1a` | `taxonomy_no_match` | None |
| Q2 | `a342744844b3` | `arbitrated_out` | None |
| Q2 | `d075ab62a50e` | `superseded_by_reconcile` | Equivalent, partly retained |
| Q2 | `3b005a191357` | `evidence_check_failed` | Core stance on an unsupported row |
| Q2 | `9b7e949d3d63` | `evidence_check_failed` | Equivalent, fully retained |
| Q2 | `4b1b7576e8e2` | `evidence_check_failed` | Equivalent, partly retained |
| Q2 | `4ce237affd59` | `evidence_check_failed` | Equivalent, partly retained |
| Q2 | `113bc05cd3bf` | `taxonomy_no_match` | None |
| Q2 | `f5d2d8f7c10a` | `shared_evidence_weaker_fit` | Narrower winner, fully retained |
| Q2 | `d7eb8a903e03` | `taxonomy_no_match` | None |

### Two anchors lost by both qualifier runs

- `81f6b2caa062…` — Both Q runs extracted and validated the anchored stance. Q1 lost it in an unresolved assembly conflict (`dec_fd63e549…`). Q2 arbitration picked the competing stance (`dec_4856bf11…`). Both Q extractions emitted opposing candidates the R runs lacked.
- `c7a6c73bc84a…` — Both Q runs extracted the anchored direction. Their PDF responses introduced the same unsupported prior-view claim, and it survived checker and assembly into both final rows. Q1 retained all sealed elements on an unsupported row. Q2 also lost a material limit when the text candidate failed quote validation.

Neither anchor entered an exact-scope judgment. The recorded paths explain
the losses through candidate generation, ordinary assembly and evidence
validation. The pilot cannot isolate the effect of the prompt on those
extraction differences.

### Anchor agreement and capture

The independent readers each sealed 56 anchors. The resolver agreed on
41 pairs, found six second-reader-only anchors and zero first-reader-only
anchors, and withheld nine split or combined groups covering 15 first-reader
and nine second-reader anchors. Each list has 15 unmatched anchors when
those withheld groups are included.

| Arm | Supported capture out of 41 | All originally sealed elements out of 41 |
| --- | ---: | ---: |
| R1 | 13 | 10 |
| R2 | 14 | 10 |
| Q1 | 17 | 16 |
| Q2 | 17 | 15 |

The resolver recorded additions from the second reader on 33 agreed
pairs. Full retention above uses the originally sealed elements, the
ones covered by the locked Task 24 grades. Twenty agreed anchors were
missed by all four runs. Their primary wording was in main text for six,
selected PDF page prose for six, and a designed layout element for eight.

| Primary wording site | Agreed anchors missed by every run |
| --- | --- |
| Main text | `2d855f0155e6`, `2f113e6c30cf`, `adadfabf9039`, `be8249bc776f`, `ce96dba0b1af`, `da654113aff1` |
| Selected PDF page prose | `0eab6139593a`, `313d7681d4b6`, `6cda75b1b7bd`, `7168e59e812b`, `e6bef33c79ed`, `f3d9fa471b57` |
| Designed layout | `2599403802dc`, `347477cbce43`, `39e0dda32cd4`, `64fe41ab7f45`, `6b49a1160354`, `75fa6129d32d`, `cf3e0148e423`, `eb78a29fa856` |

### Skipped and unverified

Zero product model launches. The six scrambled quotes would take six
single-page verifier launches if queued directly against their confirmed
physical pages. The implemented search order took eight page callbacks
with the sealed reader's verdicts and 14 with all pages returning absent.
Those are eight base launches on the successful route or 14 on a full
scan, with caps of 24 and 42 respectively if every page needs both
configured repairs. The offline callbacks establish scope and conditional
acceptance. Live verifier behavior, the newly listed anchor elements and
overall qualifier-slot quality remain unverified.
