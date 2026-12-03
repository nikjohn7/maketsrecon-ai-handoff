"""Scoring checks for a treatment compared with the adjudicated historical baseline."""

import pytest

from scripts import compare_task21_mixed as mixed, task21_mixed_adjudication as adjudication


def test_scoring_reuses_fixed_baseline_and_counts_only_verified_long_support():
    tasks = {"claim": {"retained_evidence": [{"evidence_id": "exact", "source_id": "long"}]}}
    rows = [{"blind_id": "claim", "review_flag": True}]
    labels = {"claim": {"verdict": "supported", "supporting_evidence_ids": ["exact"]}}
    plan = {"gates": mixed.task21.PROFILE["scoring_gates"], "historical_baseline_counts": mixed.HISTORICAL_COUNTS,
            "selected_sources": [{"source_id": "long", "rendered_chars": 60_001}]}
    report = adjudication.treatment_report(plan, rows, tasks, labels)
    assert report["counts"]["historical_fixed_8k"] == mixed.HISTORICAL_COUNTS
    assert report["counts"]["mixed_provider_30k"]["supported_above_60000_chars"] == 1
    assert report["treatment_minus_fixed"]["supported_above_60000_chars"] == -74
    assert report["gates"] == {"supported_delta_at_least_zero": False, "unsupported_delta_at_most_zero": True,
                               "flag_delta_at_most_two": True, "supported_delta_above_60000_chars_at_least_zero": False}
    assert report["sensitivity_if_unresolved_were_later_adjudicated"]["supported_delta"] == [-120, -120]


def test_scoring_excludes_exact_length_threshold_and_tracks_unresolved_sensitivity():
    tasks = {"boundary": {"retained_evidence": [{"evidence_id": "limit", "source_id": "boundary"}]},
             "unresolved": {"retained_evidence": [{"evidence_id": "long", "source_id": "long"}]}}
    labels = {"boundary": {"verdict": "supported", "supporting_evidence_ids": ["limit"]},
              "unresolved": {"verdict": "unresolved", "supporting_evidence_ids": []}}
    rows = [{"blind_id": key, "review_flag": False} for key in tasks]
    plan = {"gates": mixed.task21.PROFILE["scoring_gates"], "historical_baseline_counts": mixed.HISTORICAL_COUNTS,
            "selected_sources": [{"source_id": "boundary", "rendered_chars": 60_000},
                                 {"source_id": "long", "rendered_chars": 60_001}]}
    report = adjudication.treatment_report(plan, rows, tasks, labels)
    assert report["counts"]["mixed_provider_30k"]["supported_above_60000_chars"] == 0
    assert report["sensitivity_if_unresolved_were_later_adjudicated"] == {
        "supported_delta": [-120, -119], "unsupported_delta": [-8, -7],
        "supported_delta_above_60000_chars": [-75, -74],
    }


def test_disputes_seal_reader_receipts_even_when_membership_is_unchanged(tmp_path, monkeypatch, capsys):
    pins = {"completion_outcome_sha256": "a" * 64, "continuation_journal_sha256": "b" * 64}
    frame = {"schema_version": 1, "rubric_sha256": "rubric", "conventions_sha256": "conventions",
             "sources": {}, "tasks": [
                 {"blind_id": "agreed", "retained_evidence": [{"evidence_id": "abc", "source_id": "long"}]},
                 {"blind_id": "disputed", "retained_evidence": [{"evidence_id": "xyz", "source_id": "long"}]},
             ]}
    crosswalk = {"plan_sha256": "plan", "treatment_result_sha256": "treatment-result",
                 "historical_baseline_files": {"historical-result": "baseline-result"},
                 "completion_pins": pins,
                 "rows": [{"blind_id": key, "review_flag": False} for key in ("agreed", "disputed")]}
    plan = {"rubric_sha256": "rubric", "gates": mixed.task21.PROFILE["scoring_gates"],
            "historical_baseline_counts": mixed.HISTORICAL_COUNTS,
            "selected_sources": [{"source_id": "long", "rendered_chars": 60_001}]}
    def frame_payloads(_, __, ___, terminal_hashes):
        return frame, {**crosswalk, "completion_pins": terminal_hashes}

    monkeypatch.setattr(adjudication, "frame_payloads", frame_payloads)
    monkeypatch.setattr(adjudication.os, "umask", lambda _: 0o077)
    monkeypatch.setattr(mixed, "ROOT", tmp_path)
    monkeypatch.setattr(mixed, "verify_plan", lambda *_: plan)

    with pytest.raises(SystemExit) as missing_pins:
        adjudication.main(["blind-frame", "--plan-sha256", "plan"])
    assert missing_pins.value.code == 2
    terminal = ["--completion-outcome-sha256", pins["completion_outcome_sha256"],
                "--continuation-journal-sha256", pins["continuation_journal_sha256"]]
    assert adjudication.main(["blind-frame", "--plan-sha256", "plan", *terminal]) == 0
    blind_frame = tmp_path / "adjudication/blind-frame.json"
    frame_sha = mixed.digest(blind_frame)
    reader_one, reader_two, resolver = (tmp_path / name for name in ("one.json", "two.json", "resolver.json"))

    def judgment(verdict, evidence=None):
        return {"verdict": verdict, "supporting_evidence_ids": [evidence] if evidence else [],
                "verified_source_locations": ["Physical PDF page 3"], "explanation": "Synthetic evidence review"}

    def write_reader(path, reader, packet_sha, labels):
        mixed.atomic_json(path, {"reader": reader, "blind_frame_sha256": packet_sha,
                                "rubric_sha256": "rubric", "judgments": labels})

    first_labels = {"agreed": judgment("supported", "abc"), "disputed": judgment("unsupported")}
    second_labels = {"agreed": judgment("supported", "abc"), "disputed": judgment("supported", "xyz")}
    write_reader(reader_one, "First", frame_sha, first_labels)
    write_reader(reader_two, "Second", frame_sha, second_labels)
    options = ["--plan-sha256", "plan", "--reader-one", str(reader_one), "--reader-two", str(reader_two)]
    assert adjudication.main(["blind-disputes", *options, *terminal[:-1], "c" * 64]) == 1
    assert "frozen reviewer packet or crosswalk changed" in capsys.readouterr().err
    options += terminal
    assert adjudication.main(["blind-disputes", *options]) == 0
    dispute_packet = tmp_path / "adjudication/blind-disputes.json"
    frozen_disputes = mixed.read_json(dispute_packet)
    assert frozen_disputes == {**frame, "tasks": frame["tasks"][1:], "blind_frame_sha256": frame_sha}
    write_reader(resolver, "Independent Third", mixed.digest(dispute_packet), {"disputed": judgment("unresolved")})

    scorer = ["score", *options, "--resolver", str(resolver)]
    write_reader(reader_one, "First", frame_sha, {**first_labels, "agreed": judgment("unsupported")})
    write_reader(reader_two, "Second", frame_sha, {**second_labels, "agreed": judgment("unsupported")})
    assert adjudication.main(scorer) == 1
    assert "frozen dispute or reader receipts changed" in capsys.readouterr().err
    score_file = tmp_path / "adjudication/coordinator/score.json"
    assert not score_file.exists()

    write_reader(reader_one, "First", frame_sha, first_labels)
    write_reader(reader_two, "Second", frame_sha, second_labels)
    assert adjudication.main(scorer) == 0
    score = mixed.read_json(score_file)
    assert score["treatment_result_sha256"] == crosswalk["treatment_result_sha256"]
    assert score["historical_baseline_files"] == crosswalk["historical_baseline_files"]
    assert score["completion_pins"] == pins
    assert score["blind_disputes_sha256"] == mixed.digest(dispute_packet)
    assert score["reader_file_digests"] == [mixed.digest(path) for path in (reader_one, reader_two, resolver)]
    assert score["counts"]["mixed_provider_30k"]["unresolved"] == 1


@pytest.fixture
def completed_continuation(tmp_path, monkeypatch):
    live = tmp_path / "live"
    live.mkdir()
    original = live / "outcome.json"
    mixed.atomic_json(original, {"status": "stopped", "plan_sha256": "plan"})
    monkeypatch.setitem(adjudication.continuation.ORIGINAL_FILES, "live/outcome.json", mixed.digest(original))
    recovery = tmp_path / adjudication.continuation.CONTINUATION
    recovery.mkdir(mode=0o700)
    billing = recovery / "mixed-provider-billing-preflight.json"
    billing.write_text("synthetic billing preflight", encoding="utf-8")
    plan = {"budget": {"combined_launch_limit": 2, "attempts_by_provider": {"codex": 2},
                       "arms": {mixed.TREATMENT: {"attempts_by_stage": {"analyze": 2}}}},
            "stage_settings": {"analyze": {"engine": "codex", "model": mixed.SOL, "effort": "high"}},
            "transport": {"codex_output_token_reserve": 128_000}}
    outcome = {"status": "complete", "original_completion_replayed_offline": True, "prior_launches_included": 1,
               "original_dispatch_outcome_sha256": adjudication.continuation.ORIGINAL_FILES["live/outcome.json"],
               "launch_reservations": 2, "launch_reservations_by_stage": {"analyze": 2},
               "launch_reservations_by_provider": {"codex": 2}}
    mixed.atomic_json(recovery / "outcome.json", outcome)
    original_pins = {"synthetic-original": "expected-original"}
    mixed.atomic_json(recovery / "continuation-plan.json", {
        "approval_sha256": "approval", "continuation_code_sha256": "recovery-code", "plan_sha256": "plan",
        "budget": plan["budget"], "original_artifacts": original_pins, "prior_launches_included": 1,
        "replay_additional_launches": 0, "startup_notice_sha256": sorted(adjudication.continuation.STARTUP_NOTICES),
        "billing_preflight_sha256": mixed.digest(billing),
    })
    returned = {"stage": "analyze", "engine": "codex", "arm": mixed.TREATMENT, "attempt": 1,
                "status": "returned", "returncode": 0, "planned_model": mixed.SOL, "planned_effort": "high",
                "provider_reported_turns": 1, "provider_stop_reasons": None, "provider_reported_output_tokens": 500}
    first = {**returned, "sequence": 1, "source_id": "source", "chunk_id": "chunk-1", "reuses_prior_started_cli": True}
    second = {**returned, "sequence": 2, "source_id": "source", "chunk_id": "chunk-2"}

    def verify_original(root, saved, plan_sha, approval_sha, code_sha):
        assert (root, saved, plan_sha, approval_sha, code_sha) == (tmp_path, plan, "plan", "approval", "recovery-code")
        return None, first, None, original_pins

    monkeypatch.setattr(adjudication.continuation, "recovery_verification", verify_original)
    journal = recovery / "launches.json"
    mixed.atomic_json(journal, [first, second])
    index = recovery / "model-records/index.json"
    mixed.atomic_json(index, {"run_id": mixed.TREATMENT, "record_count": 2, "attempts": [
        {**{key: row[key] for key in ("stage", "source_id", "chunk_id", "attempt")}, "status": "success"}
        for row in (first, second)
    ]})
    terminal = {"completion_outcome_sha256": mixed.digest(recovery / "outcome.json"),
                "continuation_journal_sha256": mixed.digest(journal), "recorder_index_sha256": mixed.digest(index)}
    return plan, outcome, original, recovery, terminal


def test_completed_continuation_binds_original_attempt_and_aggregate_journal(tmp_path, completed_continuation):
    plan, outcome, _, recovery, terminal = completed_continuation
    receipt, pins = adjudication.completed_outcome(tmp_path, plan, "plan", terminal)
    assert receipt == outcome
    assert all(pins[key] == expected for key, expected in terminal.items())
    journal = recovery / "launches.json"
    first, second = mixed.read_json(journal)
    mixed.atomic_json(journal, [first, {**second, "planned_effort": "medium"}])
    with pytest.raises(mixed.prior.ComparisonError, match="private frozen file is missing or changed"):
        adjudication.completed_outcome(tmp_path, plan, "plan", terminal)
    terminal["continuation_journal_sha256"] = mixed.digest(journal)
    with pytest.raises(mixed.prior.ComparisonError, match="continuation journal differs"):
        adjudication.completed_outcome(tmp_path, plan, "plan", terminal)


def test_existing_recorder_requires_pin(tmp_path, completed_continuation):
    plan, _, _, _, terminal = completed_continuation
    del terminal["recorder_index_sha256"]
    with pytest.raises(mixed.prior.ComparisonError, match="recorder index exists"):
        adjudication.completed_outcome(tmp_path, plan, "plan", terminal)


def test_replaced_original_completion_never_bypasses_continuation(tmp_path, completed_continuation):
    plan, _, original, _, terminal = completed_continuation
    mixed.atomic_json(original, {"status": "complete", "plan_sha256": "plan"})
    terminal["completion_outcome_sha256"] = mixed.digest(original)
    with pytest.raises(mixed.prior.ComparisonError, match="private frozen file is missing or changed"):
        adjudication.completed_outcome(tmp_path, plan, "plan", terminal)


def test_changed_terminal_outcome_rejected_before_rendering(tmp_path, completed_continuation):
    plan, outcome, _, recovery, terminal = completed_continuation
    mixed.atomic_json(recovery / "outcome.json", {**outcome, "launch_reservations": 1})
    with pytest.raises(mixed.prior.ComparisonError, match="private frozen file is missing or changed"):
        adjudication.completed_outcome(tmp_path, plan, "plan", terminal)


def test_claude_return_requires_approved_route_and_no_truncation():
    settings = {"engine": "claude", "model": "claude-haiku-5-5", "effort": "high"}
    policy = {"claude_output_tokens": {"scoped_pdf": 32_000, "text": 128_000}}
    row = {"engine": "claude", "planned_model": settings["model"], "planned_effort": "high",
           "status": "returned", "returncode": 0, "requested_physical_pages": [8],
           "provider_reported_turns": 2, "provider_stop_reasons": ["tool_use", "end_turn"],
           "provider_reported_output_tokens": 40_000}
    assert adjudication.verified_return(row, settings, policy)
    assert not adjudication.verified_return({**row, "requested_physical_pages": []}, settings, policy)
    assert not adjudication.verified_return({**row, "provider_stop_reasons": ["max_tokens", "end_turn"]}, settings, policy)
