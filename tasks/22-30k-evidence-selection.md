# Task 22 - Evidence selection for 30,000-character extraction

Completed on 2026-12-02 AEDT. Both fresh 30,000-character arms completed
within the approved bounds. The treatment failed the frozen quality gates.
The evidence rule stays experimental. Local branch
`task/22-30k-evidence-selection` is stacked on Task 21 commit `69e6a172`
because Task 20 was pending integration when this branch was prepared.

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
context off, deterministic flag rules and reconciliation. Task 22 measured the
evidence rule on the 30,000-character layout. This branch retains fixed
8,000-character extraction under the prior production decisions. [Task 20](20-whole-document-extraction.md), [Task 21](21-30k-text-chunking.md)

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
| `coordinator/runtime-routing.json` | `eb2652fdb50d7409d012645512fe0f20fb300b534aa4cf00a75bbd361cb8efd9` |
| `blinded-adjudication-rubric.md` | `a52500c1945e071545a027d54fd2ad3e080d8e6dca5f942ba25fa8daab33df26` |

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
The launcher verified the closed reference and fresh billing under one lock
before creating the one-use marker. Offline preparation made zero model and
provider preflight calls.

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

## Live execution and terminal verification

The corrected invocation passed both fresh first-party subscription checks
with usage credits disabled. The concurrency guard confirmed zero other
headless runs. The approved incremental spend ceiling was US$0. Actual
expenditure is unreported. Both arms completed in 51 minutes 39 seconds from
creation of the one-use marker to publication of the terminal outcome.

| Verified execution | Control | Treatment | Combined |
| --- | ---: | ---: | ---: |
| Text analyses | 11 | 11 | 22 |
| PDF analyses | 25 | 25 | 50 |
| Selected physical pages | 67 | 67 | Same 67 in both arms |
| Codex launches | 38 | 38 | 76 of 104 |
| Claude launches | 7 | 6 | 13 of 40 |
| Total launches | 45 of 72 | 44 of 72 | 89 of 144 |
| Parser repairs | 0 | 0 | 0 |

The terminal verifier checked the exact source and page route for every
analysis, the attempt journals and raw-response recorder indexes, the stage
and provider caps, and both schema-validated authoritative result files. The
outcome references all attempt-record digests. The frozen routing receipt
maps the two owner-only arm directories to their roles.

| Terminal or billing artifact | SHA-256 |
| --- | --- |
| `live/runtime.json` | `f69e3d645e04c96db1430813f90cad3dfd3b0a59a13012b1002d07fa4b8f8d29` |
| `live/outcome.json` | `88c54a9f7ae6141ab57afcc29e295e81b0b44ea633f3718078c56de378239896` |
| `billing-preflight.json` | `0e87fbb721e9bc4904332380495b7a6d2d2520a07e3ffdbe9260d25b2c7a124d` |
| `mixed-provider-billing-preflight.json` | `1e424d3d67e3d29e95b804b78fa60eb0d436ec87466674fd69c575090a5dc176` |
| `pre-marker-stop-01/user-authorization.json` | `8a202c9c41fdc94f4de46767f97cb6e30038fbd9371cec7d78f289081539d023` |
| `pre-marker-stop-01/billing-preflight.json` | `0457e31488990430c8273c1743ef766060f619fa5a26b1e71ec31bda2fe8461c` |
| `pre-marker-stop-01/mixed-provider-billing-preflight.json` | `a19ea10f93ccf5ed27c5ceb7b0d844ad8df87d7c859f35f12073c932fa149a0d` |
| Control launch journal | `14493d8ff5135826a8ddb072dd7130d8c7aedfaec95ecbd63502c8a973587452` |
| Control recorder index | `20606b50f21832a6062023f483800236d6e2170b5b0d760f94e7ca84d2d44db2` |
| Control authoritative `results.json` | `ffd89dc7940458c060e738bff26d7abba0a0f248f03206c377be1f08082f0b5e` |
| Treatment launch journal | `332d77ca5e25cee9d7d9c0511e09f0ec07e3caaf92355fbf3b655c4375d7921c` |
| Treatment recorder index | `778ff053653fb82cd73ad40ba6877ff8b5974be0ddb94010d9f65eb93dde8370` |
| Treatment authoritative `results.json` | `b8aabfe88a67e6a9b1cc19857ce9bc0b4770e8e43b9f466076e89817927344f7` |

## Blinded decision

Two independent readers reviewed the six Markdown snapshots and 67 selected
physical PDF pages before outputs were available. A third reader resolved
disagreements. The closed source-only reference contains 20 confirmed anchors,
14 high priority and zero unresolved. Each anchor records the exact leaf, view,
asset scope, material conditions or horizon and source locators. The historical
diagnostic cases stayed outside the held-out sample.

1. **Phase A.** Two readers judged support for 78 shuffled claim and evidence
   versions and identified exact supporting passages and anchor matches. The
   packet concealed arms, flags, scores, trigger dimensions and machine
   judgments. The independent resolver covered all 78 disputes. Seven
   concerned the support verdict itself. The rest concerned supporting
   passages, substantive claim details or anchor matches. The scorer locked
   the judgments before semantic matching and warrant review.
2. **Phase M.** Two readers judged the two semantic matching tasks and agreed
   on both. The scorer locked the decisions before releasing Phase B. It
   matched rows one-to-one by normalized firm, exact leaf, view and the
   substantive scope, conditions, qualifiers and horizon.
3. **Phase B.** Two readers independently answered six neutral questions on
   each of 78 versions and rated all 109 retained passages. The packet included
   unflagged versions and concealed roles, flags, pairings and machine reasons.
   The strict receipt checks returned eight rows to the first reader and
   seven to the second for inconsistent row-level and passage-level fields.
   Each reader rechecked only their identified rows while still blinded. The
   original receipts were preserved. The independent resolver judged 25
   disputes. The scorer locked the revised receipts and the resolution before
   revealing flags or arm membership.

Require strictly fewer avoidable flags on retained, supported equivalent calls
and no increase in total flags. Require no decrease in supported final calls,
including supported calls with retained evidence from snapshots longer than
60,000 characters. Preserve review flags for genuine issues still present
after evidence selection. Report repaired issues, new warranted flags and
missed warranted flags separately. Require no increase in unsupported,
unflagged unsupported or unresolved rows, and preserve each confirmed
high-priority pre-output anchor captured by the control. An unmatched or weaker call earns no flag
savings. Report added and cleared avoidable flags, unmatched calls and
unresolved-label sensitivity by source. An incomplete arm or
decision-sensitive dispute gives no quality decision.

### Frozen reference and adjudication receipts

| Owner-only artifact | SHA-256 |
| --- | --- |
| Pre-output `reference/seal.json` | `0844b483c26553da911c2671ca40075795d84771de3a89c95ecd60d02e107603` |
| `reference/closed-reference.json` | `0f0fb513cf84de046d2d57626a91b7d9ae4b86c009aef55f846965c5287510ae` |
| Phase A packet | `7cb53a6977f9b0ab63be7af72f5f5e7cc525736df8912b71dcadeda4127593cd` |
| Phase A reader 1 | `bd37334f959a4a5fa3dbe68b590c221fc774a8ecb95e921ed151d529d3576c30` |
| Phase A reader 2 | `120890b42744a870617930779fa7e612bae290b4ff06f567d381e694520870ba` |
| Phase A dispute packet | `bf517a9d96e3773373461885d1e6c1a3de5677596733edf3411164d2cd1c07f2` |
| Phase A resolver | `8eb087234036f3785761f407625eee5a83af52bfbae10d1134d2f59c2b54bce3` |
| Phase A lock | `eaf25665731b6583e02bfaa2fafac4046f7534e1498eb0bc157e4de063055fd6` |
| Phase M packet | `c2b8dde1457473578bd5b005c15368b4c79ccb86c8d94617e9dc7cfeacd83078` |
| Phase M reader 1 | `1ea6ab56cfd98533de0738470457ed51200219dfd88211a78d8a059bf4b57b53` |
| Phase M reader 2 | `fc1f869c332f3836a2f5c830afa1dcc5fae01b7eb3e047f451b9438b8e2382bd` |
| Phase M dispute packet (empty) | `c1264d65795adab55baeb0f97751d603d8740f946d00fb68874c184cf3b14950` |
| Phase M lock | `8d7876141995f3f6cc05ad593755101cd1c851b5cc3567fe889e2268f80ba8c0` |
| Phase B packet | `1dfe3bda3bd8a89f5d210014c46985bb93fadc41bae06376d12cf899174ddd17` |
| Phase B reader 1 original | `10fc7c61ae9ada9461961023398b7c72170e649db5534e9b204673ae20236c0d` |
| Phase B reader 2 original | `95b3ca6d407a45ae4e85076b927027988edb434d50a066b3c0e586c154af9e26` |
| Phase B reader 1 validated revision | `e70f7437c6e7b3e5f464255af7fa146d96be9583471e99d8297aa368b3447017` |
| Phase B reader 2 validated revision | `0b9252373ac150288bf50917d2a231bf7f6a294236db01f1fd799df1a3ef7e23` |
| Phase B dispute packet | `d7a75514bfa0fd98a07dd73bcfcab2e4ed84270ede07bba92383ee5b9b3cf1dc` |
| Phase B resolver | `2995ea50fb0eabc62d9acd18c8d66ad60d821bc852c9fcd2ef0e2617b0e3fae7` |
| Phase B lock | `ec24d45cac36a18557ef92a0757773e13eb357961373ad9eb97b9d81ed318068` |
| `adjudication/coordinator/score.json` | `47dc62520a2e3246eb2d9977732953d1885d102e34b99f0683529202038f7979` |

## Results

| Outcome | Control | Treatment | Treatment minus control |
| --- | ---: | ---: | ---: |
| Final rows | 40 | 38 | -2 |
| Supported final rows | 32 | 31 | -1 |
| Unsupported final rows | 8 | 7 | -1 |
| Unresolved support labels | 0 | 0 | 0 |
| Review flags | 16 | 15 | -1 |
| Strong review flags | 0 | 0 | 0 |
| Supported rows with supporting evidence from snapshots over 60,000 characters | 11 | 10 | -1 |
| Unflagged unsupported rows | 0 | 1 | +1 |
| Distinct genuine issues on flagged rows | 9 | 7 | -2 |
| Flagged rows with a genuine warrant | 6 | 5 | -1 |
| Genuine issues on unflagged rows | 3 | 3 | 0 |
| Unflagged rows with a genuine warrant | 2 | 2 | 0 |
| Confirmed anchors captured | 13 of 20 | 14 of 20 | +1 |
| High-priority anchors captured | 12 of 14 | 13 of 14 | +1 |

The sealed Phase B grades count distinct issues by source, row and issue
identity. One flagged row can account for several issues. The six flagged
and two unflagged control rows with a genuine warrant are row counts.

Review status remained the same in all 27 equivalent supported pairs. Nineteen
pairs were unflagged and eight were flagged in both arms. The 13 unmatched
control rows carried eight flags. The 11 unmatched treatment rows carried
seven. The unmatched rows account for the entire raw flag reduction. Zero
avoidable flags cleared and zero were added, for net savings of zero.

The paired review identified two repaired genuine warrants, five newly
warranted flags and one newly warranted issue that went unflagged. Zero
still-present genuine warrants lost their existing flag. The arms captured
12 anchors in common and both missed five, all standard priority. One
high-priority anchor appeared only in the control. Two high-priority anchors
appeared only in the treatment.

The treatment failed five gates. Net avoidable flag savings had to be strictly
positive. Supported rows overall and supported rows from long snapshots had
to be preserved. Unflagged unsupported rows had to stay at or below the
control count. Every high-priority anchor captured by the control had to
remain captured. Total flags, unsupported rows, unresolved judgments and
flags for still-present genuine warrants met their respective gates.

Every sensitivity interval collapsed to its observed value. Treatment-minus-
control bounds were `[-1, -1]` for total flags, supported rows, supported
long-source rows and unsupported rows, `[1, 1]` for unflagged unsupported
rows, and `[0, 0]` for unresolved rows. Net avoidable savings were `[0, 0]`.
Lost high-priority anchors were `[1, 1]`. Lost still-present genuine warrants
were `[0, 0]`. These bounds leave the failure unchanged. The sealed score
contains the source-level counts and case attributions.

## Completion evidence

The scorer and its synthetic tests were fixed before Phase A publication and
retained in `153acbb7feba2b63aa873d9b80361163b21a49f5`. The scorer SHA-256 is
`909de633c8d2f9cca2ef837e0fc1f794fc47b044cd82bb2e525f9877b78a2205`.

A model-free check replayed one isolated saved same-view case through
deterministic scoring, assembly, page check and reconciliation. Two archived
blind readers independently identified only the primary as supporting the
call. Full replay reproduced the saved source row, typed lineage, authoritative
passages and review reasons. Removing just the unsupported supplemental
passage reduced the retained count from two to one and changed `review` to
`none`. The exact primary evidence, locator, reasoning and scope, primary call,
leaf, view and confidence matched the control. The removed passage carried the
only flagging reason, `checker_unclear`. The replay verified the flag mechanism
in that saved case.

```sh
env PYTHONPATH=src .venv/bin/python -B scripts/compare_task22_evidence.py verify \
  --plan-sha256 808e9bcc2cefc475c0a10686b29a93f0a4b832ac2ed2e70acb36a7743ce85222
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_task22_evidence_adjudication.py tests/unit/test_task22_evidence_launch.py \
  tests/unit/test_task22_evidence_comparison.py tests/unit/test_task22_analyze_prompt.py \
  tests/unit/test_task21_mixed_comparison.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

The repeatable, read-only terminal verification uses the exact run pins.

```bash
task22_terminal_pins=(
  --plan-sha256 808e9bcc2cefc475c0a10686b29a93f0a4b832ac2ed2e70acb36a7743ce85222
  --approval-sha256 b47485304a3fe8d2697ab45917e0d193fddbd5a18a7352cf0646ad17e9c6a20c
  --launcher-sha256 91008909e66ef23182c8162d2d5a3e7e1dd2b7481ae4a516709393a763a4b71d
  --reference-sha256 0844b483c26553da911c2671ca40075795d84771de3a89c95ecd60d02e107603
  --outcome-sha256 88c54a9f7ae6141ab57afcc29e295e81b0b44ea633f3718078c56de378239896
)
env PYTHONPATH=src .venv/bin/python -B scripts/run_task22_evidence.py verify-result \
  "${task22_terminal_pins[@]}"
```

The historical one-use score publication used the same terminal pins and
the three sealed adjudication locks.

```bash
env PYTHONPATH=src .venv/bin/python -B scripts/adjudicate_task22_evidence.py score \
  "${task22_terminal_pins[@]}" \
  --phase-a-sha256 eaf25665731b6583e02bfaa2fafac4046f7534e1498eb0bc157e4de063055fd6 \
  --match-sha256 8d7876141995f3f6cc05ad593755101cd1c851b5cc3567fe889e2268f80ba8c0 \
  --phase-b-sha256 ec24d45cac36a18557ef92a0757773e13eb357961373ad9eb97b9d81ed318068
```

- Independent verification reproduced the draw, structural text ranges, PDF
  inventory and image pins and confirmed the single template difference and
  the sealed neutral routing. Both `verify-result` checks passed. Independent
  offline arithmetic reproduced the sealed decision from the exact three locks.
- All 56 focused tests passed on the final scorer, launcher, plan and prompt
  and Task 21 mixed comparison. Tests covered approval and reference pins,
  package-path verification before billing, cap exhaustion, per-attempt drift,
  terminal digests, blinded receipt closure and scoring safeguards. The
  corrected launcher verified all 44 frozen production pins before billing.
- All 15 seed pins passed. The qv3 host wrapper passed 1,284 unit tests, 588
  subtests, 24 positive qv3 checks and both expected-negative fixture gates.
  It reverified 199 artifacts and 32 intake documents with zero changed file
  entries in the product or POC.
- Strict corrected-control replay matched 42 recorded requests, configurations
  and judgments, checked 19 upstream files and nine projections, and validated
  101 results and 99 failures. The original and mixed-provider Task 21 plans
  still verified. Task 20 retains its original exact-revision verification.
  All checks used zero model calls.
