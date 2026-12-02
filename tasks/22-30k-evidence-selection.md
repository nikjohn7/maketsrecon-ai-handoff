# Task 22 - Evidence selection for 30,000-character extraction

Offline preparation completed on 2026-12-02 AEDT. The user authorized the
sealed v3 comparison, and the source-only reference is closed. Live
execution awaits fresh billing verification for the corrected launcher.
Local branch
`task/22-30k-evidence-selection` is stacked on Task 21 commit `69e6a172`
because Task 20 is still pending integration.

## Scope and treatment

Task 21 found 32 review flags in the mixed-provider 30,000-character arm.
Blinded adjudication supported 29 of those rows. Eight of the supported
flagged rows retained multiple passages. The diagnosis identified cases where
a confirmed primary passage supported the call and a repeated same-view
passage supplied weaker evidence. Test whether a narrower extraction evidence
rule reduces avoidable flags while preserving valid calls and qualifications.

The treatment inserts the 1,390-byte rule in
[`task22_analyze_evidence.md`](../scripts/task22_analyze_evidence.md) immediately
after the existing Evidence heading in `analyze_chunk.md`. It asks for the
adopted stance or permitted inference, exact asset and material qualifiers in
eligible current evidence. A context-only governing heading can establish
asset scope in `reasoning`. Quoted stance and qualifiers still come from
eligible current material. Repeat a leaf and view when current evidence
independently grounds or corrects the call, or preserves a material
qualification with support for the full call. Preserve genuine conflicts and
materially distinct scopes. Put supplemental market rationale without call
support in the summary. The existing table, visual and `UNCERTAIN` rules apply.

| Prompt asset | SHA-256 |
| --- | --- |
| Control `analyze_chunk.md` | `95c0dbdf615c65cab8a3f4655139d4cea69a03a2b712f1ccc557f78e0c34e991` |
| Evidence rule insertion | `86a6d7ce0f93fabf50e90445fb374bfab0873503ce005a30de4e960e6ab7418d` |
| Treatment `analyze_chunk.md` | `eaccc89d19a8960fb341494d05a409eca1227473fa7949a8e728aca2bce5b965` |

The experiment writes its own template with the original basename for
extraction provenance. Both arms use the Task 21 mixed-provider stage matrix,
taxonomy, conventions, current-range evidence checks, checker with optional
context off, deterministic flag rules and reconciliation. Production continues
to use fixed 8,000-character chunks as selected in Tasks 20 and 21. Task 22 will
measure the evidence rule on the 30,000-character layout.

## Frozen comparison

From the frozen 105-source frame, draw six sources held out from earlier
extraction comparisons. Exclude 26 sources matched to the qv3 intake, the Task 04,
14, 17, 18, 20 and 21 comparisons, or the Task 16 development inventory.
Exclusions use pinned document identities, title and URL matches, file hashes
or rendered-text similarity. The deterministic draw selects six distinct firms,
including two snapshots in the 30,001–40,000 band and two over 60,000
characters. Both arms use the same ordered pairs.

| Per-arm scope | Frozen value |
| --- | ---: |
| Text target and ceiling | 30,000 and 40,000 characters |
| Longest text part | 39,560 characters |
| Text and PDF analyses | 11 and 25 |
| Selected physical PDF pages | 67 of 130 |
| Initial analyses plus maximum initial checker calls | 42 |
| All launches | 72 total, up to 52 Codex and 20 Claude |

The aggregate ceiling is 144 launches, including up to 104 Codex and 40
Claude launches. Stage ceilings and up to two parser repairs per logical
request also apply. All initial and capped-ledger probes fit. For both arms,
all 36 deliberately maximal escaped repair probes with the capped ledger
exceeded the Codex context screen. An actual repair must fit the escaped
payload and context guards before dispatch. Guard rejection ends the trial
without a quality decision. Both arms share canonical source PDF paths and
use opaque, equal-length run paths for scoped derivatives.

The owner-only destination is
`/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task22/20261202-30k-evidence-selection-v3`.

| Frozen file | SHA-256 |
| --- | --- |
| `comparison-plan.json` | `808e9bcc2cefc475c0a10686b29a93f0a4b832ac2ed2e70acb36a7743ce85222` |
| `approval-packet.md` | `092369401a4938be5f91e495ea1df068e39e670a4b11ff34fafe8dc56d5769f9` |
| `sources.csv` | `f3a4288b03238d668acb9d7833290a9b0e4ff5677bc68b1a253c53b07f2cd69e` |

The recorded authorization covers the exact v3 plan and packet, the six
ordered inputs, the private destination, and the frozen provider and stage
settings. It allows up to 144 launches combined, up to 72 per arm with up to
52 Codex and 20 Claude launches per arm, and up to two parser repairs per
logical request. Stage caps also apply. The incremental spend ceiling is
US$0. Dispatch requires both original first-party subscriptions with usage
credits disabled, current billing checks, and confirmation that no other
headless model run is in progress. Paid API fallback is prohibited.

Task 22 live approval SHA-256 `b47485304a3fe8d2697ab45917e0d193fddbd5a18a7352cf0646ad17e9c6a20c`.
The corrected launcher SHA-256 is
`91008909e66ef23182c8162d2d5a3e7e1dd2b7481ae4a516709393a763a4b71d`.
The owner-only `user-authorization.json` binds the launcher, its supporting
code, the exact input and packet hashes, billing policy, and launch caps.
The launcher verifies the closed reference and fresh billing under one lock
before creating the one-use marker. The live attempt journal and quality
outcome are pending. Offline preparation made zero model and provider
preflight calls.

### Pre-dispatch correction

Both subscription checks passed on the first invocation. A package-relative
production pin was resolved against the checkout root and stopped execution
before the one-use marker, with zero model launch reservations. The corrected
launcher verifies all production pins against the package root during its
read-only verification, before billing. The v3 inputs, runtime settings,
closed reference and launch caps are unchanged. The original approval and
both billing receipts are preserved with their digests under the owner-only
`pre-marker-stop-01` directory. The canonical receipt records the same user
authorization with the corrected launcher digest.

## Blinded decision

Before any output is available, two independent readers review the six
Markdown snapshots and selected physical PDF pages. Freeze source-only recall
anchors with exact leaf, view, material asset scope, conditions or horizon,
and source locators. A third reader settles disputes. Count misses common to
both arms on this bounded reference. Keep the historical diagnostic cases
outside the held-out sample.

1. **Phase A.** Independently judge support for the shuffled union of
   authoritative rows and identify the supporting retained passages. Hide arm,
   flags, scores, trigger dimensions and system judgments. Resolve disputes
   and lock the support labels and passage selections before Phase B.
2. **Phase B.** Match rows one-to-one by normalized firm, exact leaf, view and
   material scope and horizon. Present neutral versions of the relevant review
   questions symmetrically, with unflagged controls. Judge retained secondary
   passages individually for independent support, material qualification,
   repetition, weakness, conflict or unresolved meaning. Separate source
   warrant from operational reasons, resolve disagreements while blinded and
   lock judgments before exposing actual flags or arm membership.

Require strictly fewer avoidable flags on retained, supported equivalent calls
and no increase in total flags. Require no decrease in supported final calls,
including supported calls with retained evidence from snapshots longer than
60,000 characters. Preserve review flags for genuine issues still present
after evidence selection. Report repaired issues, new warranted flags and
missed warranted flags separately. Require no increase in unsupported,
unflagged unsupported or unresolved rows, and preserve every confirmed
high-priority pre-output anchor. An unmatched or weaker call earns no flag
savings. Report added and cleared avoidable flags, unmatched calls and
unresolved-label sensitivity by source. An incomplete arm or
decision-sensitive dispute gives no quality decision.

## Completion evidence

A model-free check replayed one isolated saved same-view case through
deterministic scoring, assembly, page check and reconciliation. Two archived
blind readers independently identified only the primary as supporting the
call. Full replay reproduced the saved source row, typed lineage, authoritative
passages and review reasons. Removing just the unsupported supplemental
passage reduced the retained count from two to one and changed `review` to
`none`. The exact primary evidence, locator, reasoning and scope, primary call,
leaf, view and confidence matched the control. The removed passage carried the
only flagging reason, `checker_unclear`. This verifies the flag mechanism for
one saved case. The held-out comparison will measure prompt behavior.

```sh
env PYTHONPATH=src .venv/bin/python -B scripts/compare_task22_evidence.py verify \
  --plan-sha256 808e9bcc2cefc475c0a10686b29a93f0a4b832ac2ed2e70acb36a7743ce85222
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_task22_analyze_prompt.py tests/unit/test_task22_evidence_comparison.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

- Independent verification reproduced the draw, structural text ranges, PDF
  inventory and image pins and confirmed the single template difference and
  the sealed neutral routing. Ten focused tests passed. The planner's broader
  targeted check also included `tests/unit/test_task21_mixed_comparison.py`
  and passed 17 tests. The v3 reseal changed the destination and normalized
  trailing whitespace in the planner and its test file. Verification and all
  17 targeted tests passed again against the final bytes.
- The guarded launcher passed six synthetic tests covering both exact prompt
  routes, approval and reference tamper, failed preflight, cap exhaustion,
  per-attempt drift, and terminal digests. The broader targeted run passed 30
  tests across the Task 22 launcher, plan and prompt and the Task 21 mixed
  comparison and continuation. The package-path regression expanded the
  focused run to 31 tests, and the corrected launcher verified all 44
  frozen production pins before billing.
- All 15 seed pins passed. The qv3 host wrapper passed 1,245 unit tests, 588
  subtests, 24 positive qv3 checks and both expected-negative fixture gates.
  It reverified 199 artifacts and 32 intake documents with zero changed file
  entries in the product or POC. The host run resolved the sandbox's native
  Chromium startup restriction on two local saved-HTML tests.
- Strict corrected-control replay matched 42 recorded requests, configurations
  and judgments, checked 19 upstream files and nine projections, and validated
  101 results and 99 failures. The original and mixed-provider Task 21 plans
  still verified. Task 20 retains its original exact-revision verification.
  All checks used zero model calls.
