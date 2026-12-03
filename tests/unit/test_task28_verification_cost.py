"""Exercise Task 28 cost accounting on invented pinned attempts."""

from collections import Counter
from hashlib import sha256
import json

import pytest

from marketsrecon.recording import RecordingError, content_hash
from scripts import report_task28_verification_cost as cost


def test_cost_links_repeated_qualifiers_and_counts_repairs_separately(tmp_path, monkeypatch):
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"invented PDF bytes")
    pdf_sha = sha256(pdf.read_bytes()).hexdigest()
    monkeypatch.setattr(cost, "_pdf_page_texts", lambda _path: ["Text already matches.", ""])
    source_id, chunk_id = "invented", "pdf:p1-2"
    leaf, view = "Invented leaf", "O"
    candidate = {
        "source_id": source_id, "chunk_id": chunk_id, "sub_asset_raw": "Invented",
        "sub_asset_class": leaf, "taxonomy_match": "exact", "view": view,
        "call_language": "explicit_stance", "evidence_kind": "visual", "reasoning": "Invented call",
        "locator": "p.1", "evidence_quote": "Separate supporting quote",
        "qualifiers": [{"kind": "risk", "quote": "Same quote"}] * 2
        + [{"kind": "risk", "quote": "Text already matches"}],
    }
    payload = {"candidates": [candidate], "summary": ""}
    pdf_scope = {
        "pdf_path": str(pdf), "pdf_sha256": pdf_sha, "page_scope_complete": True,
    }

    def attempt(stage, call, inputs, raw, *, pages=None, n=1, status="success"):
        row = {
            "stage": stage, "call_id": call, "attempt": n, "source_id": source_id,
            "chunk_id": chunk_id, "inputs": inputs, "inputs_hash": content_hash(inputs),
            "response_text": json.dumps(raw), "raw_response_json": raw,
            "parsed_payload": raw.get("judgment"), "status": status,
            "input_file_hashes": {str(pdf): pdf_sha},
        }
        if pages is not None:
            row["visual_pdf"] = {**pdf_scope, "requested_pages": pages}
        return row

    def verifier(call, page, quote, judgment, n=1, status="success"):
        return attempt(cost.VISUAL, call, {
            "source_id": source_id, "sub_asset_class": leaf, "view": view,
            "evidence_quote": quote, "locator": f"p.{page}", "native_source_path": str(pdf),
        }, {"judgment": judgment}, pages=[page], n=n, status=status)

    records = [
        attempt("analyze", "analysis", {"source_id": source_id, "chunk_id": chunk_id}, payload, pages=[1, 2]),
        verifier("first_page", 1, "Same quote", "absent"),
        verifier("second_page", 2, "Same quote", "broken", status="parse_error"),
        verifier("second_page", 2, "Same quote", cost.VERBATIM, n=2),
        verifier("repeated", 1, "Same quote", cost.VERBATIM),
        attempt("checker", "checker", {}, {}),
        verifier("call_quote", 1, candidate["evidence_quote"], cost.VERBATIM),
    ]
    aliases = [cost.DOMINANT_ALIAS] + [f"other-{i}" for i in range(1, 6)]
    sources = [{
        "source_id": source_id if i == 0 else alias, "source_alias": alias,
        "pdf": {"path": str(pdf), "sha256": pdf_sha},
        "archived_analyze_geometry": {"chunks": [{"chunk_id": chunk_id, "physical_pages": [1, 2]}] if i == 0 else []},
    } for i, alias in enumerate(aliases)]

    def write(path, data):
        encoded = json.dumps(data).encode()
        path.write_bytes(encoded)
        return sha256(encoded).hexdigest()

    root = tmp_path / "arm"
    (root / "model-records").mkdir(parents=True)
    (root / "reconciled").mkdir()
    pins, entries = {}, []
    for i, row in enumerate(records):
        name = f"attempt-{i}.json"
        pins[name] = write(root / "model-records" / name, row)
        entries.append(dict(row, file=name))
    receipt = {
        "attempt_record_sha256": pins, "launches": len(entries),
        "launches_by_stage": dict(Counter(row["stage"] for row in records)),
        "recorder_index_sha256": write(root / "model-records/index.json",
                                       {"attempts": entries, "record_count": len(entries)}),
        "results_sha256": write(root / "reconciled/results.json", {}),
    }
    report = cost.verification_cost({"selected_sources": sources}, {"arms": dict.fromkeys(("Q1", "Q2"), receipt)},
                                    dict.fromkeys(("Q1", "Q2"), root))
    stats = report["public"]["all_six"]["Q1"]["totals"]
    assert stats["qualifier_probes_per_proposal"] == {0: 1, 1: 1, 2: 1}
    assert stats["qualifier_launches_per_proposal"] == {0: 1, 1: 1, 3: 1}
    assert stats["all_visual_provider_launches"] == 5
    assert stats["one_launch_per_probed_page"] == 2
    assert stats["repeat_page_probes"] == 2
    assert stats["parser_repair_launches"] == 1
    assert stats["qualifier_verbatim"] == 2
    assert stats["call_quote_verbatim"] == 1
    assert stats["verbatim_quotes_on_shared_pages"] == 2
    assert report["public"]["excluding_dominant"]["Q1"]["totals"]["documents"] == 5
    assert report["public"]["excluding_dominant"]["Q1"]["totals"]["qualifier_min_max_probes"] is None
    qualifiers = report["private"]["Q1"][cost.DOMINANT_ALIAS]["qualifiers"]
    assert [[p["page"] for p in q["probes"]] for q in qualifiers] == [[1, 2], [1], []]
    assert all(alias in report["public"]["all_six"]["Q2"]["by_document"] for alias in aliases)

    with pytest.raises(RecordingError, match="next proposal occurrence"):
        cost._document_workload({s["source_id"]: s for s in sources}, records[:1] + records[2:], {})


def test_verbatim_judgment_for_page_range_has_no_single_page_attribution():
    probe = {"pages": [1, 2], "judgment": cost.VERBATIM, "quote": "Invented",
             "provider_launches": 1, "parser_repairs": 0}
    stats = cost._summary({"alias": {"qualifiers": [], "call_quote_probes": [probe]}})
    assert stats["call_quote_requests"] == stats["call_quote_verbatim"] == 1
    assert stats["call_quote_page_probes"] == stats["one_launch_per_probed_page"] == 2
    assert stats["physical_pages_with_verbatim_quotes"] == 0
    assert stats["verbatim_judgments_without_single_page_attribution"] == 1
