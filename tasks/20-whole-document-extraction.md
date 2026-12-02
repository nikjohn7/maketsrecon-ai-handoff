# Task 20 - Whole-document extraction

Status: Complete on 2026-12-02 (Australia/Melbourne). The blinded comparison
selected fixed-width extraction. Production defaults to 8,000-character
text chunks with current-chunk quote validation.

Review follow-up: Processing references now reject a non-null text layout
outside extraction in the schema, decoder and results validation. Historical
records with an absent or null layout remain valid. Independent review found
no blocking issues. The focused suite passed 295 tests and 154 subtests;
the host qv3 wrapper passed 1,203 tests and 660 subtests, all 24 positive
checks and both expected-negative checks, with 199 artifacts and 32 intake
documents unchanged. The seed check passed all 15 pins; strict corrected-control
replay matched 42 requests and validated 101 results and 99 failures. No model
calls were made.

```sh
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_results.py tests/unit/test_source_producer.py tests/unit/test_result_producer.py tests/unit/test_whole_document_chunks.py tests/unit/test_task20_extraction_comparison.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py
```

## Text layout

- Measure the captured text snapshot in characters after rendering Markdown.
  A snapshot of at most 80,000 characters is one text part.
- Above 80,000 characters, allocate `ceil(length / 60,000)` nonempty parts.
  Aim at each cumulative equal cut while leaving enough room for the
  remaining parts. Each part may contain at most 80,000 new characters.
  Prefer the nearest feasible heading start within 10% of the nominal part
  width, then the nearest feasible paragraph start. Resolve equal-distance
  structural cuts toward the earlier offset. Use a hard character cut if
  neither eligible boundary exists.
- Store exact, half-open character offsets into the full captured snapshot.
  Subsequent parts can include governing headings and the previous complete
  paragraph from the preceding part, marked as context. Both layouts require
  prose evidence in the supplied current range. Rolling extraction memory
  remains available to later text and selected PDF reads.
- Paired PDF reads follow the text and use the production inventory-selected
  physical pages. Native PDF extraction continues in five-page groups.
  Recorded control and qv3 checks use their pinned historical chunk layout.

The engine and CLI expose `whole_document`, `paragraph` and `fixed_width`.
Fixed width uses contiguous 8,000-character ranges and requires each prose
quote to match the current range. The shared analyze prompt describes whole
text, text parts and specified PDF pages. Its asset hash is
`95c0dbdf615c65cab8a3f4655139d4cea69a03a2b712f1ccc557f78e0c34e991`.

## CLI progress watchdog

The CLI receives UTF-8 prompts over stdin. The attempt record retains the
canonical request, the transport settings and captured output. The watchdog
can first stop a silent Claude attempt after 13 minutes (10 minutes plus
three minutes of grace) and a silent Codex attempt after 25 minutes
(20 minutes plus five minutes of grace). New observable progress extends
the grace window, including after the initial limit. Heartbeats and repeated
events leave the deadline in place. Codex CLI exposes item and tool events
at a coarser granularity than Claude's partial output. The watchdog can only
measure progress visible in the stream. A stall stops the isolated
subprocess group and persists a timeout attempt with captured diagnostics.
The pipeline accounts for that attempt through its existing failure handling.

## Matched comparison

Use the published Task 13 source frame and its Markdown+PDF pairs. Exclude
sources used in Task 14 or Task 18 by source identity, normalized title, URL,
file and rendered-text hashes, or normalized word-trigram similarity.
Five unique frame sources match those prior comparisons. The 105 rendered
snapshots range from 3,031 to 149,690 characters. The planned lengths are
97 at or below 60,000, five from 60,001 through 80,000, and three above
80,000.

| Rendered snapshot characters | Full frame | Eligible | Planned sample |
| --- | ---: | ---: | ---: |
| At most 8,000 | 14 | 14 | 1 |
| 8,001–20,000 | 48 | 46 | 1 |
| 20,001–40,000 | 22 | 21 | 1 |
| 40,001–60,000 | 13 | 11 | 2 |
| 60,001–80,000 | 5 | 5 | 2 |
| Above 80,000 | 3 | 3 | 3 |

Take all three documents over 80,000 and draw the remaining quotas by
seeded SHA-256 rank, preferring an unused normalized firm name when possible.
Run the selected documents in frozen source-list order for both arms.

Compare fixed-width 8,000-character extraction with whole-document
extraction. Both use the shared analyze template, restored production
checker v1.12 with optional checker context off, current-range quote
validation, identical selected PDF pages, shared-evidence checks and
near-leaf reconciliation. The comparison uses `claude-opus-5-5` at high
effort for analysis and checking, `claude-haiku-5-5` at high effort for
arbitration and visual verification, and `claude-opus-5-5` at medium effort
for shared evidence and reconciliation. Production currently uses
`gpt-6.2-sol` for analysis and `gpt-6-luna` for visual verification. The
comparison measures text layout under the matched Claude configuration.

The offline plan pins the exact source identities, files, settings, prompts,
result review procedure, private destination, per-stage launch limits and
hard combined cap of 1,023 launches, including repairs. Fixed width is capped
at 618 launches and whole-document at 405, with up to two parser repairs per
logical request. The CLI allows one turn with a 128,000-token output ceiling
for text, and at most 12 turns with a 32,000-token output ceiling per turn
for a scoped PDF request. The private destination is
`../private-controls/task20/20261202-whole-document-comparison-v1`
relative to the primary product checkout. The live approval must bind the
exact plan digest, the cap, and a US$0 incremental spend ceiling. Before
dispatch, preflight checks first-party subscription authentication, disabled
extra usage and no other project model run. A new approval is required for a
changed plan.

On 2026-12-02 (Australia/Melbourne), the user approved plan SHA-256
`7c2fca5ad104853089a966f5afef273def95190f4deb7b04065189e3f16e2605`.
The approval covers the ten frozen inputs, the exact two layouts and
settings, up to 618 fixed-width and 405 whole-document launches
(1,023 combined, including repairs), the private destination above,
and US$0 incremental spend using Claude Max with extra usage disabled.
Task 20 live approval SHA-256 `a6a6269452576dd1ef50b3e771f21f86b7055212521119ffbf12eb5ebe691e00`.

### Zero-launch dry run

The offline audit measured the normal ingest and request construction paths
for all 105 sources. Both layouts selected the same 687 of 1,605 physical PDF
pages and grouped them into 303 visual analysis requests. The largest
whole-document text part was 76,200 characters. The ten selected documents
represent ten distinct firms.

| Planned request count | Fixed width | Whole document |
| --- | ---: | ---: |
| Text analyses, all 105 | 397 | 109 |
| PDF analyses, all 105 | 303 | 303 |
| Text analyses, selected ten | 85 | 14 |
| PDF analyses, selected ten | 45 | 45 |
| Checker requests, selected ten, up to | 10 | 10 |
| Initial analysis and checker launches, up to | 140 | 69 |

The checker runs only for sources with candidates.

The largest whole-document text-analysis prompt was 117,725 UTF-8 bytes
with the starting ledger and 517,689 bytes in the capped-ledger and repair
probe. Both fit the comparison's 840,000-byte stdin cap and conservative
single-read context screen. At the source-specific candidate estimates, all
ten initial checker probes fit in each arm and route. The capped-ledger and
repair probes at those estimates fit for nine of ten sources in each arm
and route. The separate 384-candidate checker stress probe reached 996,319
bytes. An actual request of that size would stop before dispatch.

For the largest part, a synthetic answer with 40 proposals measured 33,961
JSON bytes. Archived output usage projects about 31,993 tokens including
reasoning for that case and 43,389 at the historical median density of 59
proposals. The densest historical scenario projects 154 proposals and
167,976 output tokens, above the 128,000-token comparison ceiling. These
estimates use archived observations and synthetic answers. Comparing live
outputs requires completed, untruncated requests.

The plan pins executable revision `1f4ac24741a8666bd8859a6e4032053b9f43178a`.
Run the exact frozen verifier with those product bytes at the recorded
checkout path. Verification passed before the default change. Input
identities and detailed per-source results stay in the private control.

| Private artifact | SHA-256 |
| --- | --- |
| `comparison-plan.json` | `7c2fca5ad104853089a966f5afef273def95190f4deb7b04065189e3f16e2605` |
| `all-105-dry-run.json` | `95a6ecab3b5583540e63f415fe0cb7a6ba4ca84a734341ddf6dd3620429cc0da` |

```sh
env PYTHONPATH=src .venv/bin/python -B scripts/compare_task20_extraction.py verify \
  --plan-sha256 7c2fca5ad104853089a966f5afef273def95190f4deb7b04065189e3f16e2605
```

### Live dispatch

The initial preflight stopped on a stale local billing profile before
creating the live marker. An interactive Claude Code startup with no model
prompt refreshed the account profile. The frozen preflight then verified
first-party personal Max, disabled extra usage, and no concurrent headless
comparison before opening the one-use marker.

The approved run completed both arms from 05:18:28 to 06:38:21 AEDT on
2026-12-02, a combined elapsed time of 79 minutes and 53 seconds. Both arms
processed all ten sources, with zero proposals for the same two sources.
All 210 attempts completed and recorded raw provider output and parsed
responses. The journals recorded zero parser repairs, truncated responses
or incomplete calls. The arms also used two shared-evidence requests and
three near-leaf reconciliation requests. Post-run verification
matched all 210 prompts to their dispatch hashes and checked both
authoritative result digests.

| Live measure | Fixed width | Whole document |
| --- | ---: | ---: |
| Analyze launches | 130 | 59 |
| Checker launches | 8 | 8 |
| All launches | 141 | 69 |
| CLI-reported cost estimate (US$) | 37.9624268 | 18.6772830 |

Actual incremental expenditure was unreported. Preflight verified personal
Claude Max with extra usage disabled. The largest whole-document text
analysis prompt sent over stdin was 117,725 UTF-8 bytes. That request
produced 12 candidates and 9,922 reported output tokens. A separate
98,512-byte text prompt produced both maxima for that arm's text requests,
with 16 candidates and 18,575 reported output tokens.

| Private artifact | SHA-256 |
| --- | --- |
| `billing-preflight.json` | `57406cfb6e7f05439a7098df16f9afdf4699b62b1f249499f2696de75bf9a84f` |
| `live/outcome.json` | `b26e36e3c1164fbfd7617f8594f4417146cb811215138a237fe98325f6f0c7dc` |
| `live/launches.json` | `b410accf22f8259f221f16db9e8c854f81fa8dc447f0eb66cac0e175ff113f7d` |
| `adjudication/blind-frame.json` | `f55c08bdd94b0532a3d5fb746a5a85a6bf220ca7a09f3f950127d0b925f124fe` |

## Decision rule

Two independent reviewers judge a blinded union of the authoritative final
rows and retained source evidence. The blind packet includes sanitized
per-passage interpretations so reviewers can verify scope, horizon and
qualifications. It omits arm hints, chunk ranges and IDs, result IDs,
confidence, review flags and checker and reconciliation notes. A third
independent reviewer resolves disagreements on support or the supporting
evidence. Count supported final rows, unsupported final rows, unresolved
final rows, and final rows with an
authoritative `review` or `strong_review` status. A supported final row counts
once toward long-document support if a retained passage identified by the
reviewers as supporting the adopted call belongs to a document with more than
60,000 captured characters. Attribute each passage through its document
version.

Adopt whole-document extraction only if all four conditions hold against
fixed width.

1. The count of source-supported final calls holds or increases.
2. The count of unsupported final calls holds or decreases.
3. The count of authoritative review flags increases by at most two.
4. The count of source-supported final calls with long-document support holds
   or increases.

If any condition fails, set the production default to fixed-width
8,000-character ranges with current-range quote validation.

### Blinded adjudication and outcome

Two independent readers each judged all 244 arm-neutral tasks. A third
independent reader resolved 32 disputed tasks. Independent verification
reproduced the score from the frozen artifacts.

| Final-row measure | Fixed width | Whole document | Whole-document gate |
| --- | ---: | ---: | --- |
| Authoritative results | 129 | 115 | — |
| Source-supported | 121 | 102 | Fail |
| Unsupported | 8 | 13 | Fail |
| Unresolved | 0 | 0 | — |
| Flagged for review | 25 | 24 | Pass |
| Supported by a document over 60,000 characters | 75 | 62 | Fail |

Three of four gates failed. The production default uses fixed-width
extraction with the current-chunk quote check. This decision uses the
matched Claude CLI comparison. The production model matrix was outside the
comparison and retains its mixed-provider settings. The private score at
`adjudication/coordinator/score.json` has SHA-256
`1ff23c80e4775215612d4892d57609f9e675a76681a882ff5b2211b86c612ea5`.

## Deterministic acceptance

### Frozen comparison implementation

The focused layout and paragraph evidence suite passed 77 tests. It exercises
exact size boundaries, scope and offsets, unavoidable hard cuts, carried
context, the normal run and ingest CLI paths, and PDF sequencing. Independent
synthetic watchdog review exercised late genuine progress, UTF-8 split across
reads, large stdin prompts and cleanup when inherited pipes remain open.
The focused Task 20 and historical Task 18 comparison suite passed 22 tests.

The required qv3 wrapper exited 0 at `1f4ac24` with host permission for the
offline Chromium checks. The full unit suite passed 1,194 tests and 588
subtests in 63.58 seconds. All 24 positive qv3 checks passed in 120.93
seconds. Both expected-negative fixture gates produced the expected child
exit 1. The wrapper verified 199 artifacts and 32 intake documents and
found zero changed entries in the product and POC.

The seed check verified all 15 pins. Strict corrected-control replay
matched 42 exact recorded requests, configurations and judgments, 19
upstream files and nine projections. It validated 101 results and 99
failures and verified the corrected control and POC were unchanged.
Deterministic acceptance made zero model launches.

```sh
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_whole_document_chunks.py tests/unit/test_paragraph_chunks.py \
  tests/unit/test_paragraph_evidence.py
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_task20_extraction_comparison.py tests/unit/test_task18_extraction_comparison.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root ../private-controls/task04/20261028-corrected01 --poc-root ../poc
```

### Selected production default

The focused suite passed 144 tests and two subtests. It verified 8,000-character
ranges through the API and CLI with no layout override, and rejected a
prose quote found only in an earlier chunk. It also covered the explicit
alternate layouts, manifest provenance for explicit and historical implicit
paragraph use, historical fixed-width ingest, flagged paired-PDF pages and
native five-page PDF grouping. The tests used fake runners.

```sh
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_whole_document_chunks.py tests/unit/test_paragraph_chunks.py \
  tests/unit/test_paragraph_evidence.py tests/unit/test_run.py \
  tests/unit/test_task20_extraction_comparison.py tests/unit/test_task18_extraction_comparison.py
```

Independent review verified the selected path, explicit and historical
manifest behavior, and the recorded comparison totals. The host qv3
wrapper exited 0 with 1,197 unit tests and 588 subtests in 60.77 seconds
and all 24 positive qv3 checks in 117.37 seconds. Both expected-negative
fixture gates returned the expected child exit 1. The wrapper verified
199 reference artifacts and 32 intake documents and found zero changed
entries in the product and POC.

The seed check verified all 15 pins. Strict corrected-control replay
matched 42 exact recorded requests, configurations and judgments, 19
upstream files and nine projections. It validated 101 results and
99 failures, with the control and POC unchanged. Metadata for all
735 private Task 20 files matched before and after deterministic
verification. These checks made zero model launches.

```sh
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

### Review follow-up

All five review findings were valid. The extraction processing reference now
records and fingerprints the effective text layout while retaining the wire
format and IDs of historical records. Plan verification checks the pinned
pypdfium2 version on every pre-dispatch check. Current Task 18 and Task 20
dispatches share a per-user lock across destinations and checkouts. Historical
pinned revisions retain their earlier locking behavior and do not contend on
the new lock; use the pinned executable revision for historical verification.
The long-evidence test now checks both arms, and the Task 16 state entry
distinguishes the ingest sidecar from visual attempt scope records.

Independent review checked the integrated fixes. The focused suite passed
317 tests and 84 subtests; the added legacy-reference test also passed. The
seed check verified 15 pins. Strict corrected-control replay matched 42
recorded requests and validated 101 results and 99 failures with no model
calls. The host qv3 wrapper passed 1,201 unit tests and 588 subtests, 24
positive checks and both expected-negative fixture gates; it verified 199
artifacts and 32 intake documents and found no product or POC changes.

```sh
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_whole_document_chunks.py tests/unit/test_task20_extraction_comparison.py tests/unit/test_task18_extraction_comparison.py tests/unit/test_results.py tests/unit/test_run.py
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_task20_extraction_comparison.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py
```
