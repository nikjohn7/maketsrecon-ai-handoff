# Task 21 - 30,000-character text chunking comparison

Status: The 105-source dry run and verification passed on 2026-12-02
(Australia/Melbourne). The user authorized the mixed-provider treatment
against the saved fixed-width baseline described below.

## Matched comparison

Run two fresh arms on the same ten Markdown/PDF pairs in the original order
recorded in [Task 20](20-whole-document-extraction.md) plan SHA-256
`7c2fca5ad104853089a966f5afef273def95190f4deb7b04065189e3f16e2605`.
Keep the 8,000-character fixed-width control. The treatment uses the existing
structural splitter with a 30,000-character target and a 40,000-character
ceiling. This comparison leaves the production default at 8,000 characters.

- Measure the captured, rendered Markdown snapshot in characters. A snapshot
  of at most 40,000 characters is one text part. Above that length, make
  `ceil(length / 30,000)` nonempty parts, each with at most 40,000 new
  characters.
- Aim for the cumulative equal cuts. Prefer the closest feasible heading
  start within 10% of the nominal part width, then the closest feasible prose
  paragraph start, with earlier offsets breaking ties. If neither boundary
  is feasible, use the existing hard character cut.
- Preserve exact half-open snapshot offsets. Later parts retain marked
  governing headings and the previous complete paragraph where available.
  Both arms require quotes for prose calls in their own current range and
  retain rolling memory. Both route PDF work through the same inventory,
  physical page groups and exact-path scoped PDF transport as Task 20.

The original two-fresh-arm plan used the Task 20 analyze prompt, locked taxonomy, conventions, production
checker v1.12 with optional checker context off, shared-evidence checks,
near-leaf reconciliation and attempt recording. The paired Claude settings
remain Opus 5.5 high for extraction and checking, Haiku 5.5 high for
arbitration and visual verification, and Opus 5.5 medium for shared evidence
and reconciliation. The reused engine layout key `whole_document` refers to
30,000/40,000-character treatment in the Task 21 plan and journal. The
historical helper can print `Task 20` in progress and launch messages.

## Authorized mixed-provider treatment

The user authorized one fresh treatment on the same ordered ten sources
using the provider settings below. The treatment retains 25 text analyses,
45 flagged-PDF analyses, the same 102 selected physical pages, and the
same 30,000-character target and 40,000-character ceiling. Prompt files,
taxonomy, conventions, checker context, and evidence rules retain the
original Task 21 pins.

| Stage | Engine | Model | Reasoning effort |
| --- | --- | --- | --- |
| Analyze | Codex / ChatGPT | `gpt-6.2-sol` | High |
| Production checker | Claude | `claude-opus-5-5` | High |
| Arbiter | Claude | `claude-sonnet-5-5` | High |
| Visual quote verification | Claude | `claude-haiku-5-5` | High |
| Shared evidence | Codex / ChatGPT | `gpt-6.1-terra` | High |
| Exact-leaf reconciliation | Codex / ChatGPT | `gpt-6.2-sol` | Medium |
| Near-leaf reconciliation | Codex / ChatGPT | `gpt-6.2-sol` | Medium |

The adjudicated Task 20 fixed-width baseline has 129 final rows, 121
supported rows, eight unsupported rows, zero unresolved rows, 25 review
flags, and 75 supported rows with retained evidence from sources over
60,000 characters. Baseline model launches are zero. Use the same four
gates and blind source review for the treatment. Differences measure the
mixed-provider 30,000-character configuration against the historical
8,000-character configuration. Production defaults require a separate
decision.

The owner-only `mixed-provider-v1` subdirectory of the original private
control holds the revised plan, receipt, provider preflight, page renders,
and results. The overall cap is 438 CLI launches, with up to 288 Codex
launches, up to 150 Claude launches and up to two parser repairs per
logical request. The treatment column below gives the per-stage caps.
The user confirmed both providers' usage credits were disabled and
authorized US$0 incremental spend. Both providers use their first-party
subscription routes. Native Codex finite connection retries may occur
inside a reserved CLI launch. The run stops on observed provider retry,
rerouting, truncation or compaction signals and on failures in request
size, frozen scope, usage policy or recording.

Claude uses a PDF derivative scoped to eligible physical pages. Codex
receives only attached full-page PNGs for the eligible pages in each
analysis group. Each PNG is labelled with its original physical page
number. A zero-model local check verified attachment order and reproduced
a model-visible tool count of zero under the frozen settings.

Mixed-provider plan SHA-256
`fd117d2a6595444f4353f93b756dadb113649f96f849867975cd038fbd1d4a5c`.
Task 21 mixed-provider live approval SHA-256 `cdead43b970310da90cbf40439c0cd89e8a06dfc744f2b5fb989331cd37bb676`.

All 70 Codex analysis probes fit the initial and capped-ledger screens.
The maximum was 74,722 UTF-8 bytes initially and 170,544 with a capped ledger.
The largest visual request contained five pages and 3,174,617 PNG bytes.
Combining the full ledger with the deliberately largest escaped repair
exceeded the conservative Codex context screen on every analyze request.
Actual repair requests must pass the context guard at dispatch. Offline
sizing made zero model launches. The focused engineering check passed 82
tests, including the snapshot, scoped attachment, model and launch guards.

```sh
env PYTHONPATH=src .venv/bin/python -B scripts/compare_task21_mixed.py verify \
  --plan-sha256 fd117d2a6595444f4353f93b756dadb113649f96f849867975cd038fbd1d4a5c
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_task21_mixed_comparison.py tests/unit/test_task21_extraction_comparison.py \
  tests/unit/test_task20_extraction_comparison.py tests/unit/test_task18_extraction_comparison.py \
  tests/unit/test_whole_document_chunks.py
```

### Frozen cohort coverage

| Rendered snapshot characters | All sources | Task 20 eligible | Selected ten |
| --- | ---: | ---: | ---: |
| At most 8,000 | 14 | 14 | 1 |
| 8,001–20,000 | 48 | 46 | 1 |
| 20,001–30,000 | 12 | 11 | 1 |
| 30,001–40,000 | 10 | 10 | 0 |
| 40,001–60,000 | 13 | 11 | 2 |
| 60,001–80,000 | 5 | 5 | 2 |
| Above 80,000 | 3 | 3 | 3 |

The dry run covers the ten documents from 30,001 through 40,000 characters.
The original live cohort contains zero documents in that range.

## Offline acceptance and fresh approval

Before seeking approval, render all 105 actual Markdown snapshots and
measure both layouts, input and capped-ledger and repair prompt sizes, and
output estimates. Check fixed ranges and PDF selections against the pinned
Task 20 audit. Preserve per-source, per-part and scoped PDF size evidence in
`../private-controls/task21/20261202-30k-chunking-comparison-v1`. Keep the
input list and all client material private.

The dry run must freeze the exact comparison and package files, input file
hashes, ten source identities and order, treatment profile, CLI and PDF tool
pins, model IDs and efforts, prompts, transport and output ceilings, rubric,
private destination and launch caps. The same dry-run path checks repair
sizes with a 96,000-byte ledger, a 300,000-byte JSON-escaped response and a
4,000-byte JSON-escaped error. The CLI enforces an 840,000-byte stdin cap and
the conservative context screen. Text allows one turn and up to 128,000
output tokens. Scoped PDF requests allow up to 12 turns and 32,000 output
tokens per turn.

The frozen caps below include up to two repairs per logical request.

| Stage | Fixed-width launches | 30,000-character treatment launches |
| --- | ---: | ---: |
| Analyze | 390 | 210 |
| Checker | 30 | 30 |
| Arbiter | 60 | 60 |
| Visual verifier | 60 | 60 |
| Shared evidence | 30 | 30 |
| Reconciliation scope | 3 | 3 |
| Near-leaf reconciliation | 45 | 45 |
| Total by arm | 618 | 438 |

The combined cap is 1,056. A new Task 21 receipt must bind the exact plan
digest, budget, destination, profile, and US$0 incremental spend ceiling.
After approval, recheck the first-party personal Max subscription, disabled
extra usage and no concurrent headless model run. A successful preflight is
required before creating the one-use live marker. Reserve and verify every
launch in the private journal. Stop on model or input drift, truncation,
recording failure, exhausted repairs or a crossed launch or sizing limit.

### Zero-model dry run

The normal ingest and prompt paths measured every actual rendered snapshot.
The scan verified the exact Task 20 cohort and fixed-width layout. Physical
PDF selections, analysis page groups and all projected PDF transport sizes
matched Task 20 across all 105 pairs. It made zero model or authentication
status calls. The offline subprocess counts were 3 Git, 686 `pdftoppm`, and
686 Tesseract launches.

| Measured scope | Fixed width | Treatment |
| --- | ---: | ---: |
| Text analyses, all 105 | 397 | 137 |
| PDF analyses, all 105 | 303 | 303 |
| Text analyses, selected ten | 85 | 25 |
| PDF analyses, selected ten | 45 | 45 |
| Analyze and up to one checker request per selected source | 140 | 80 |
| Longest text part, all 105, characters | 8,000 | 39,560 |
| Longest text part, selected ten, characters | 8,000 | 31,488 |

Both arms selected 687 of 1,605 physical PDF pages across the population and
102 of 297 for the selected ten. The treatment produced one text part for 84
sources, two parts for 13, three for six, four for one, and five for one.

| Maximum text analyze input, UTF-8 bytes | Fixed width | Treatment |
| --- | ---: | ---: |
| All 105, initial | 49,443 | 81,004 |
| All 105, capped ledger | 145,306 | 176,883 |
| All 105, capped ledger and repair | 449,449 | 481,026 |
| Selected ten, initial | 49,395 | 74,722 |
| Selected ten, capped ledger | 145,224 | 170,544 |
| Selected ten, capped ledger and repair | 449,367 | 474,687 |

Every analyze probe fit the frozen stdin and context screens. With
source-specific synthetic candidate estimates, initial and capped-ledger
checker probes fit for all ten sources, and capped-ledger and repair probes
fit for nine of ten in each arm and route. The separate 384-candidate
checker stress probe reached 996,323 bytes across the full frame. The
dispatch guard stops actual requests above the 840,000-byte stdin cap or
beyond the context screen.

The densest historical output scenario at the largest treatment part
projected 80 proposals, 66,681 JSON bytes and 91,104 output tokens including
reasoning across all 105, and 64 proposals, 53,593 JSON bytes and 74,484 output
tokens in the selected ten. The fixed-width stress scenario for the same
historical density projected 17 proposals, 15,147 JSON bytes and 25,660
output tokens across both groups. These are simulated response sizes using
archived density and usage. The private packet includes checker, PDF and
additional output estimates.

| Private artifact | SHA-256 |
| --- | --- |
| `comparison-plan.json` | `4f78cbd104e3e962aa37fc39e57247f0d5a2c3437bc4437d490a2a721a759a1e` |
| `all-105-dry-run.json` | `c101582a4739b16e58bfe4f19e4b1702b447ae6ac09de37eadf0e16d4429fda7` |
| `sources.csv` | `6fc0b2d2afce418b6585bf5092366443cc683bb0d294ebc237e25268b5c8f111` |
| `blinded-adjudication-rubric.md` | `a118bd18b2ef8d234775eb5603ba0f5d81f0d1e84c7524d3dfa28f67b5e93870` |
| `approval-packet.md` | `e5129c73f5ba175bb64c21a93ad841680ab130b577817df168cfc45608691a66` |

The dry run froze from code commit `4a6938a27dacc3c1b10547b71973b7730bed1d13`.
The verifier reproduced the comparison, product, provider and input pins
and the recalculated caps. The approval packet is owner-only and records the
proposed authorization scope for review.

## Source adjudication

Use Task 20's matching and blind final-row review. Independently judge each
distinct authoritative claim and retained evidence version against its
source. A third reader resolves disagreements between the first two readers
without seeing their verdicts. Compare supported, unsupported, unresolved
and review-flagged final rows after the blinded judgments are frozen.

The treatment passes only if it has at least as many supported final rows,
no more unsupported rows, at most two more review-flagged rows, and at least
as many supported rows with verified supporting evidence from a snapshot
strictly longer than 60,000 characters. Record unresolved counts and their
effect on the comparison separately. A passing comparison informs a later
decision on production defaults.

## Reproduction

Run from the primary product checkout with the designated private directory
owned by the operator with mode 0700. Planning and verification make zero
model launches.

```sh
env PYTHONPATH=src .venv/bin/python -B -u scripts/compare_task21_extraction.py plan
env PYTHONPATH=src .venv/bin/python -B scripts/compare_task21_extraction.py verify \
  --plan-sha256 4f78cbd104e3e962aa37fc39e57247f0d5a2c3437bc4437d490a2a721a759a1e
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_task21_extraction_comparison.py tests/unit/test_task20_extraction_comparison.py \
  tests/unit/test_task18_extraction_comparison.py \
  tests/unit/test_whole_document_chunks.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

Independent review passed. The focused check passed 75 tests. The seed check
verified all 15 current or prefix pins. The full qv3 wrapper exited 0 and
passed 1,214 unit tests and 588 subtests, all 24 positive regression tests,
and both expected-failure gates. It reverified 199 qv3 artifacts and 32
intake documents and reported zero file entries changed in product or the
POC. The strict corrected-control replay matched all 42 recorded requests,
configurations and judgments, checked 19 upstream files and nine projections,
and validated 101 results and 99 failures. Engineering acceptance made zero
model launches.
