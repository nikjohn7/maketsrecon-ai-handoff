"""Trace Task 24 repeat differences through the saved candidate and call lineage."""

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from marketsrecon import results as rc
from marketsrecon.schemas import CandidateCall


PINS = {
    "scoring/coordinator/score.json": "ea3daf62772ad8629e5b937913bd50e4e42dd0f0b566e33ec9c1e1f5791abfc5",
    "scoring/coordinator/primary.json": "e62b1f5b1682e8b0b7c0babc994ad256800035b5c5d67db7bef73ed120ba51cd",
    "scoring/coordinator/primary-lock.json": "de58ab5ea8a347b3ff5d9a13d11361a6680bbf43eb46c96faf09b01485c98227",
}
PAIRS = (("R1", "R2"), ("Q1", "Q2"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canon(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def digest(value):
    return sha(canon(value))


def read(path, pin=None, receipts=None):
    data = path.read_bytes()
    h = sha(data)
    if pin is not None:
        if h != pin:
            raise ValueError(f"integrity mismatch: {path.name}")
    if receipts is not None:
        receipts[digest(str(path.name)) + ":" + h[:16]] = h
    return json.loads(data)


def spans(value):
    return tuple(rc.normalized_spans(value))


def group(items, key):
    out = collections.defaultdict(list)
    for item in items:
        out[key(item)].append(item)
    return out


def index(items, key):
    return {item[key]: item for item in items}


def normloc(candidate):
    # Physical/printed semantics remain as supplied by the dry-run route.
    # On PDF requests, additionally require the same cited page(s).
    return tuple(candidate["cited_pages"]) if candidate["chunk"]["chunk_id"].startswith("pdf:") else ()


def grounding(c):
    return (spans(c["evidence_spans"]), normloc(c))


def raw_key(c):
    return (c["alias"], c["chunk"]["chunk_id"], c["sub_asset_class"], c["view"], grounding(c))


def model_candidate_fields(c):
    return {k: c.get(k) for k in ("basis", "call_language", "conflict", "delta_unit", "delta_value",
                                   "evidence_kind", "evidence_spans", "reasoning", "sub_asset_class",
                                   "sub_asset_raw", "taxonomy_match", "view", "scope", "horizon", "qualifiers")}


def checker_signature(c, meta):
    return digest({
        "sub_asset_raw": c["sub_asset_raw"], "sub_asset_class": c["sub_asset_class"], "view": c["view"],
        "call_language": c["call_language"], "evidence_kind": c["evidence_kind"],
        "evidence_quote": " ... ".join(c["evidence_spans"]), "locator": c["locator_text"],
        "reasoning": c["reasoning"], "basis": c["basis"],
    } if not meta else {k: c[k] for k in ("sub_asset_raw", "sub_asset_class", "view", "call_language",
                                          "evidence_kind", "evidence_quote", "locator", "reasoning", "basis")})


def req_kind(chunk):
    if chunk.startswith("pdf:"):
        return "pdf_request"
    if chunk.startswith("char:0-"):
        return "text_part_1"
    if chunk.startswith("char:"):
        return "text_part_2"
    raise ValueError("unexpected pilot request")


class Run:
    def __init__(self, root, arm, relative, terminal, aliases, receipts, results_pin):
        self.arm = arm
        output = root / "runs" / Path(relative).name / "live" / "whole_document"
        require(terminal["results_sha256"] == results_pin, 'terminal result digest differs from the pinned result')
        self.final = read(output / "reconciled" / "results.json", results_pin, receipts)
        source = read(output / "whole_document" / "source_records.json", receipts=receipts)
        for field in ("documents", "candidates"):
            require(self.final[field] == source[field], 'source record field differs from the final result')
        self.rows = index(self.final["results"], "result_id")
        self.calls = index(self.final["validated_calls"], "call_id")
        self.sources = index(self.final["documents"], "document_version_id")
        self.passages = index(self.final["passages"], "passage_id")
        self.candidates = index(self.final["candidates"], "candidate_id")
        self.call_by_cand = index(self.final["validated_calls"], "candidate_id")
        self.failures_by = group(self.final["failures"], lambda f: f["candidate_id"])
        require(set(self.calls) == {c["call_id"] for c in source["validated_calls"]}, 'validated call IDs differ between source and final records')
        require({d["decision_id"] for d in source["decisions"]} <= {d["decision_id"] for d in self.final["decisions"]}, 'source decisions are missing from the final result')
        self.source_contributing = self.memberships(source["rows"], "contributing_call_ids")
        self.final_contributing = self.memberships(self.rows.values(), "contributing_call_ids", final=True)
        self.final_displaced = self.memberships(self.rows.values(), "displaced_call_ids", final=True)
        self.decisions = index(self.final["decisions"], "decision_id")
        self.decisions_by = collections.defaultdict(list)
        for d in self.decisions.values():
            for c in {cid for m in d["members"] for cid in m["call_ids"]}:
                self.decisions_by[c].append(d)
        read(output / "model-records" / "index.json", terminal["recorder_index_sha256"])
        self.requests, self.checker = {}, {}
        candidates_by_record = group(self.candidates.values(),
                                     lambda c: (c["model_record"]["attempt"], c["model_record"]["call_id"]))
        chunk_tapes = {}
        for tape_path in output.glob("work/whole_document/*/candidates/chunk-*.json"):
            tape = read(tape_path, receipts=receipts)
            key = (tape_path.parents[1].name, tape["chunk_id"])
            if key in chunk_tapes:
                raise ValueError('duplicate extraction tape for the same chunk')
            chunk_tapes[key] = tape
        for filename, pin in terminal["attempt_record_sha256"].items():
            record = read(output / "model-records" / filename, pin, receipts)
            if record["status"] != "success":
                continue
            source_id = record["source_id"]
            if record["stage"] == "checker":
                if source_id in self.checker:
                    raise ValueError('duplicate checker record for the same source')
                self.checker[source_id] = record
            if record["stage"] != "analyze":
                continue
            chunk_id = record["chunk_id"]
            record_key = (record["attempt"], record["call_id"])
            observed = candidates_by_record[record_key]
            parsed = record["parsed_payload"][0]
            raw = record["raw_response_json"]["candidates"]
            tape = chunk_tapes.pop((source_id, chunk_id))
            require(tape["candidates"] == parsed and tape["returned_payload"] == record["raw_response_json"], 'candidate tape differs from the recorded response')
            require(len(raw) == len(parsed) == len(observed), 'raw, parsed and persisted candidate counts differ')
            match = group(observed, lambda c: digest(model_candidate_fields(c) | {"locator": c["locator_text"]}))
            request = {"source_alias": aliases[source_id], "chunk": chunk_id, "kind": req_kind(chunk_id),
                       "attempt_id": record["call_id"], "attempt": record["attempt"],
                       "request_sha256": pin, "slots": [],
                       "body_sha256": digest(record["template_variables"]["chunk_content"])}
            if (aliases[source_id], chunk_id) in self.requests:
                raise ValueError('duplicate extraction request for the same source and chunk')
            self.requests[aliases[source_id], chunk_id] = request
            for i, (item, p) in enumerate(zip(raw, parsed, strict=True)):
                p2 = CandidateCall.from_mapping(item, include_qualifiers=arm.startswith("Q"))
                require(all(getattr(p2, k) == p[k] or list(getattr(p2, k)) == p[k]
                           for k in ("sub_asset_class", "view", "evidence_spans", "locator", "reasoning")), 'persisted candidate differs from the parsed response')
                key = digest(model_candidate_fields(p) | {"locator": p["locator"]})
                c = match[key].pop(0)
                c.update(alias=aliases[source_id], request=request, raw_slot=i,
                         raw_sha256=digest(item), raw_leaf=item["sub_asset_class"], raw_view=item["view"],
                         raw_qualifier_sha256=digest(item.get("qualifiers", [])))
                request["slots"].append(c)
            if any(match.values()):
                raise ValueError('some parsed candidates have no persisted match')
        require(not chunk_tapes and len(self.requests) == 9 and all("raw_slot" in c for c in self.candidates.values()), 'extraction tapes, requests or candidate slots are incomplete')
        require(set(self.checker) == set(aliases), 'checker records do not cover the source aliases')
        for source_id, record in self.checker.items():
            tape = read(output / "work" / "whole_document" / source_id / "checker-verdicts.json",
                        receipts=receipts)
            require(tape["verdicts"] == record["parsed_payload"], 'checker verdict tape differs from the recorded response')
            options = group(record["inputs"]["candidates"], lambda c: checker_signature(c, True))
            verdicts = index(record["parsed_payload"], "index")
            source_cands = [c for c in self.candidates.values() if c["alias"] == aliases[source_id]]
            require(len(source_cands) == len(record["inputs"]["candidates"]), 'checker candidate count differs from the recorded input')
            for c in source_cands:
                mapped = options[checker_signature(c, False)]
                require(len(mapped) == 1, 'checker input does not map uniquely to a candidate')
                inp = mapped[0]
                i = inp["index"]
                verdict = verdicts.get(i)
                c["checker"] = {"attempt_id": record["call_id"], "attempt": record["attempt"], "index": i,
                                "verdict": {k: v for k, v in verdict.items() if k not in {"index", "note"}}
                                if verdict else None,
                                "note_sha256": digest(verdict["note"]) if verdict else None}
            require(len({c["checker"]["index"] for c in source_cands}) == len(source_cands), 'multiple candidates map to the same checker index')

    @staticmethod
    def memberships(rows, field, final=False):
        out = collections.defaultdict(list)
        for row in rows:
            links = row["lineage"] if final else row
            for cid in links[field]:
                out[cid].append(row)
        return out

    def lineage(self, result):
        row = self.rows[result["result_id"]]
        ids = row["lineage"]["contributing_call_ids"]
        return [(cid, self.candidates[self.calls[cid]["candidate_id"]]) for cid in ids]

    def candidate_tape(self, c):
        cid = c["candidate_id"]
        call = self.call_by_cand.get(cid)
        call_id = call["call_id"] if call else None
        decs = self.decisions_by[call_id]
        passage = self.passages[call["passage_id"]] if call else None
        return {
            "candidate_id": cid, "request": c["request"]["chunk"], "request_kind": c["request"]["kind"],
            "record": [c["request"]["attempt_id"], c["request"]["attempt"], c["raw_slot"]],
            "exact_grounding_sha256": digest(grounding(c)), "raw_item_sha256": c["raw_sha256"],
            "labels_sha256": digest([c["sub_asset_class"], c["view"]]), "cited_pages": c["cited_pages"],
            "claim_fields_sha256": {k: digest(c.get(k)) for k in ("scope", "horizon", "reasoning", "qualifiers")},
            "extraction_attributes": {k: c[k] for k in ("view", "taxonomy_match", "basis", "call_language", "evidence_kind", "conflict")},
            "checker": c["checker"],
            "failure_ids": [{"id": f["failure_id"], "stage": f["stage"], "reason": f["reason_code"],
                             "decision_id": f["decision_id"], "message_sha256": digest(f["message"])}
                            for f in self.failures_by[cid]],
            "call_id": call_id,
            "passage": {"id": passage["passage_id"], "origin": passage["evidence_origin"],
                        "match_basis": passage["match_basis"], "quote_match": passage["quote_match"],
                        "page_outcome": passage["page_outcome"],
                        "span_sha256": [digest(s) for s in spans(passage["spans"])]} if passage else None,
            "assembly_primary_call": [r["primary_call_id"] for r in self.source_contributing[call_id]],
            "final_results": [r["result_id"] for r in self.final_contributing[call_id]],
            "displaced_by_results": [r["result_id"] for r in self.final_displaced[call_id]],
            "decisions": [{"id": d["decision_id"], "stage": d["stage"],
                           "kind": d["kind"], "rule": d["rule"],
                           "members": [{"role": m["role"], "call_ids": m["call_ids"]} for m in d["members"]],
                           "record": d["model_record"]} for d in decs],
        }


def exact_raw(a, b):
    requests = []
    for key, left in sorted(a.requests.items()):
        right = b.requests[key]
        require(left["body_sha256"] == right["body_sha256"], 'paired source body digests differ')
        lg, rg = (group(req["slots"], raw_key) for req in (left, right))
        pairs = []
        for k in sorted(lg.keys() & rg.keys()):
            for l, r in zip(lg[k], rg[k]):
                pairs.append({"left_slot": l["raw_slot"], "right_slot": r["raw_slot"], "key_sha256": digest(k)})
        requests.append({"source_alias": key[0], "request": key[1], "kind": left["kind"],
                         "left_attempt_id": left["attempt_id"], "right_attempt_id": right["attempt_id"],
                         "left_candidates": len(left["slots"]), "right_candidates": len(right["slots"]),
                         "matched": len(pairs), "match_slots": pairs})
    require(len(a.requests) == len(b.requests), 'paired runs have different extraction request counts')
    return requests


def labels_same(a, b):
    return (a["sub_asset_class"], a["view"]) == (b["sub_asset_class"], b["view"])


def shared_spans(a, b):
    # Exact strings and literal containment are positive evidence only.  For
    # chart transcription or scope identity, lexical overlap alone is weak.
    aa = spans(a["evidence_spans"])
    bb = spans(b["evidence_spans"])
    exact = set(aa) & set(bb)
    contained = {min((x, y), key=len) for x in aa for y in bb
                 if min(len(x), len(y)) >= 28 and (x in y or y in x)}
    return sorted(digest(s) for s in exact | contained)


def lexical(a, b):
    def tokens(s):
        return set(re.findall(r"[\w.-]+", s.lower()))
    scores = []
    for x in a["evidence_spans"]:
        sx = tokens(x)
        for y in b["evidence_spans"]:
            sy = tokens(y)
            if len(sx & sy) >= 4:
                scores.append(len(sx & sy) / len(sx | sy))
    return round(max(scores, default=0), 3)


def relation(a, b):
    literal = shared_spans(a, b)
    same_source = a["alias"] == b["alias"]
    require(same_source, 'paired candidate paths refer to different sources')
    pages = sorted(set(a["cited_pages"]) & set(b["cited_pages"]))
    same_request = a["chunk"]["chunk_id"] == b["chunk"]["chunk_id"]
    same_stance = labels_same(a, b)
    similar = lexical(a, b)
    same_ground = grounding(a) == grounding(b)
    if (same_stance or same_ground or literal or
            (similar >= .36 and (same_request or pages))):
        return {"same_stance": same_stance, "same_grounding": same_ground,
                "same_request": same_request, "shared_cited_pages": pages,
                "shared_span_sha256": literal, "max_token_jaccard": similar}
    return None


def counterpart_fate(other, c):
    call = other.call_by_cand.get(c["candidate_id"])
    call_id = call["call_id"] if call else None
    failures = other.failures_by[c["candidate_id"]]
    if other.final_contributing[call_id]:
        return ("final", None)
    if other.source_contributing[call_id]:
        if other.final_displaced[call_id] and any(
                d["stage"] in {"exact_scope", "near_leaf"} for d in other.decisions_by[call_id]):
            return ("reconciliation", None)
        return ("uncertain", "assembly_survivor_without_proven_reconciliation_disposition")
    if not call:
        reasons = [f["reason_code"] for f in failures if f["stage"] == "validation"
                   and not f["reason_code"].startswith("qualifier_")]
        if reasons:
            reason = reasons[0]
            if reason.startswith("checker_"):
                return ("checker", reason)
            return ("validation", reason)
    for f in failures:
        if f["stage"] in {"assembly", "shared_evidence"}:
            return (f["stage"], f["reason_code"])
    return ("uncertain", None)


def row_mapped(run, records, labels):
    return {r["result_id"]: (r, labels[r["source_alias"]][r["row_id"]]) for r in records}


def classify(cur, other, c, links, current_row, other_labels):
    exact = [(x, rel) for x, rel in links if rel["same_stance"] and rel["same_grounding"] and rel["same_request"]]
    same_stance_literal = [(x, rel) for x, rel in links if rel["same_stance"] and rel["shared_span_sha256"]]
    relabel = [(x, rel) for x, rel in links if not rel["same_stance"] and
               (rel["same_grounding"] or (rel["same_request"] and rel["shared_span_sha256"]))]
    # An exact counterpart has higher evidentiary weight than any paraphrase.
    if exact:
        fates = {counterpart_fate(other, x) for x, _ in exact}
        if len(fates) != 1:
            return "uncertain", "exact_counterparts_have_different_fates"
        fate, reason = next(iter(fates))
        if fate == "final":
            label = current_row[1]
            equivalent = any(other_labels[r["result_id"]][1]["claim_class"] == label["claim_class"]
                             for x, _ in exact for r in other.final_contributing[other.call_by_cand[x["candidate_id"]]["call_id"]])
            if equivalent:
                return "uncertain", "equivalent_claim_survives_check_multiplicity"
            return "uncertain", "same_raw_grounding_survives_but_locked_claim_differs"
        same_nonwording = [
            all(x.get(k) == c.get(k) for k in ("taxonomy_match", "evidence_kind", "basis", "call_language",
                                              "scope", "horizon", "conflict", "cited_pages"))
            for x, _ in exact
        ]
        if fate == "validation" and reason == "taxonomy_no_match" and all(
                x["taxonomy_match"] != c["taxonomy_match"] for x, _ in exact):
            return "extraction", "same_grounding_taxonomy_match_changed"
        if not any(same_nonwording):
            return "uncertain", "exact_grounding_but_extractor_attributes_and_downstream_fates_differ"
        if fate == "checker" and all(
                c["checker"]["verdict"] != x["checker"]["verdict"] for x, _ in exact):
            return "checker", reason
        if fate in {"assembly", "shared_evidence", "reconciliation", "validation"}:
            return fate, reason or "validated_assembly_survivor_displaced_in_reconciliation"
        return "uncertain", "exact_counterpart_downstream_fate_unresolved"
    if same_stance_literal:
        return "extraction", "same_stance_partly_shared_grounding_changed"
    if relabel:
        return "extraction", "same_passage_under_different_leaf_or_view"
    same_stance = [(x, rel) for x, rel in links if rel["same_stance"]]
    if same_stance:
        return "extraction", "same_stance_other_grounding_only_semantic_link_uncertain"
    if any(rel["max_token_jaccard"] >= .36 for _, rel in links):
        return "extraction", "no_exact_counterpart_possible_related_paraphrase"
    return "extraction", "no_exact_or_literal_counterpart"


def compare_row(a, b, result, graded, counterpart_grades):
    row_info = a.rows[result["result_id"]]
    graded_info = graded[result["result_id"]]
    out = {"row_id": result["row_id"], "result_id": result["result_id"], "source_alias": result["source_alias"],
           "ordinal": result["ordinal"], "claim_class_sha256": digest(graded_info[1]["claim_class"]),
           "support": graded_info[1]["support"],
           "primary_call_id": row_info["lineage"]["primary_call_id"],
           "result_decision_ids": row_info["lineage"]["decision_ids"],
           "result_displaced_call_ids": row_info["lineage"]["displaced_call_ids"], "trace": []}
    candidates = [x for x in b.candidates.values() if x["alias"] == result["source_alias"]]
    for call_id, c in a.lineage(result):
        links = [(x, rel) for x in candidates if (rel := relation(c, x))]
        stage, detail = classify(a, b, c, links, graded_info, counterpart_grades)
        possible_checker_losses = [
            x["candidate_id"] for x, rel in links if rel["same_stance"] and rel["same_request"] and
            rel["shared_span_sha256"] and counterpart_fate(b, x)[0] == "checker"
        ]
        tape = {
            "role": "primary" if call_id == out["primary_call_id"] else "contributing",
            "here": a.candidate_tape(c), "first_stage": stage, "detail": detail,
            "related_counterpart_checker_losses": possible_checker_losses,
            "counterparts": [{"relation": rel, "fate": counterpart_fate(b, x),
                              "tape": b.candidate_tape(x)} for x, rel in links],
        }
        out["trace"].append(tape)
    primary = next(trace for trace in out["trace"] if trace["role"] == "primary")
    firsts = {(t["first_stage"], t["detail"]) for t in out["trace"]}
    # Record the primary first-difference, and every contributing input's
    # earlier or different evidence separately.  A row-level equivalence is
    # never inferred from an upstream per-candidate match.
    out |= {"first_stage": primary["first_stage"], "detail": primary["detail"],
            "request_kind": primary["here"]["request_kind"],
            "multiple_contributor_fates": len(firsts) > 1}
    return out


def qualifying_anchors(label):
    if label["support"] != "supported":
        return set()
    return {anchor for anchor, elements in label["anchors"].items()
            if elements["asset_scope"] and elements["direction"]}


def row_and_anchor_metrics(comparison, la, lb):
    # Agreement support requires both readings supported.  In the union a
    # matched claim slot is supported if at least one version was supported.
    # Keep all cross-grades to distinguish mixed support from double failure.
    def by_id(es, rid):
        return es[rid["result_id"]][1]
    grades = collections.Counter()
    union, agreement = collections.Counter(), collections.Counter()
    anchor_agreed_left, anchor_agreed_right, anchored_union, paired_anchor_slots = set(), set(), set(), set()
    matched_anchored_both = matched_anchored_either = unmatched_anchored = 0
    for pair in comparison["matches"]:
        a, b = by_id(la, pair["left"]), by_id(lb, pair["right"])
        sa, sb = a["support"], b["support"]
        grades[(sa, sb)] += 1
        union["supported" if "supported" in (sa, sb) else "unsupported"] += 1
        agreement["supported" if sa == sb == "supported" else "unsupported"] += 1
        aa, ab = qualifying_anchors(a), qualifying_anchors(b)
        anchor_agreed_left |= aa
        anchor_agreed_right |= ab
        paired_anchor_slots |= aa & ab
        matched_anchored_both += bool(aa & ab)
        matched_anchored_either += bool(aa | ab)
    anchored_union |= anchor_agreed_left | anchor_agreed_right
    for side, labels in [("left", la), ("right", lb)]:
        for row in comparison[f"unmatched_{side}_rows"]:
            label = by_id(labels, row)
            union[label["support"]] += 1
            captured = qualifying_anchors(label)
            anchored_union |= captured
            unmatched_anchored += bool(captured)
    cap_sets = [set().union(*(qualifying_anchors(x) for _, x in labels.values())) for labels in [la, lb]]
    return {
        "union": {"rows": sum(union.values()), **union, "captured_anchors": len(anchored_union),
                  "anchored_row_slots": matched_anchored_either + unmatched_anchored},
        "agreement": {"rows": sum(agreement.values()), **agreement,
                      "row_pairs_capturing_a_shared_anchor": matched_anchored_both,
                      "row_pairs_capturing_an_anchor_in_either_arm": matched_anchored_either,
                      "captured_anchors_at_arm_level": len(cap_sets[0] & cap_sets[1]),
                      "captured_by_the_same_matched_row_pair": len(paired_anchor_slots),
                      "captured_on_matched_rows_in_both_arms": len(anchor_agreed_left & anchor_agreed_right),
                      "captured_on_matched_rows_in_either_arm": len(anchor_agreed_left | anchor_agreed_right),
                      "captured_on_matched_rows_left": len(anchor_agreed_left),
                      "captured_on_matched_rows_right": len(anchor_agreed_right)},
        "matched_grades": [{"left": a, "right": b, "rows": n} for (a, b), n in sorted(grades.items())],
    }


def anchor_matches(anchor, c):
    chunks = c["chunk"]
    refs = []
    for proof in anchor["evidence"]:
        if proof["element"] not in {"asset_scope", "direction", "claim"}:
            continue
        text = proof.get("quote")
        if not text:
            continue
        literal = shared_spans({"evidence_spans": [text]}, c)
        if literal:
            refs.append({"element": proof["element"], "quote_sha256": digest(text), "literal_overlap": literal})
    return refs


def trace_anchor(a, b, anchor_id, anchor, alias, graded, other_graded):
    witnesses = [(r, l) for r, l in graded.values() if anchor_id in qualifying_anchors(l)]
    near_rows = [{"row_id": r["row_id"], "result_id": r["result_id"],
                  "support": l["support"], "anchor_elements": l["anchors"][anchor_id]}
                 for r, l in other_graded.values() if anchor_id in l["anchors"]]
    traces = [compare_row(a, b, r, graded, other_graded) for r, l in witnesses]
    anchor_cands = []
    for c in b.candidates.values():
        if c["alias"] != alias:
            continue
        matches = anchor_matches(anchor, c)
        if matches:
            anchor_cands.append({"tape": b.candidate_tape(c), "sealed_evidence_overlap": matches,
                                 "same_anchor_leaf": c["sub_asset_class"] == anchor["asset_leaf"],
                                 "same_anchor_direction": c["view"] == anchor["direction"]})
    attrib = {(t["request_kind"], t["first_stage"], t["detail"]) for t in traces}
    stage = next(iter(attrib)) if len(attrib) == 1 else (None, "uncertain", "multiple_witnesses_different_fates")
    if near_rows:
        stage = (stage[0], "uncertain", "counterpart_final_rows_linked_but_did_not_capture")
    return {"anchor_id": anchor_id, "source_alias": alias, "request_kind": stage[0],
            "first_stage": stage[1], "detail": stage[2],
            "existing_arms_capture_witnesses": traces, "other_arm_related_final_rows": near_rows,
            "other_arm_raw_anchor_evidence_candidates": anchor_cands}


def summarise(items):
    return [{"request_kind": k or "multiple", "stage": s, "detail": d, "count": n}
            for (k, s, d), n in sorted(collections.Counter(
                (i["request_kind"], i["first_stage"], i["detail"]) for i in items).items(),
                key=lambda x: tuple(y or "" for y in x[0]))]


def run(root):
    receipts = {}
    pinned = {key: read(root / key, pin, receipts) for key, pin in PINS.items()}
    score = pinned["scoring/coordinator/score.json"]
    primary = pinned["scoring/coordinator/primary.json"]
    lock = pinned["scoring/coordinator/primary-lock.json"]
    require(score["primary_lock_sha256"] == PINS["scoring/coordinator/primary-lock.json"], 'scoring receipt does not match the pinned primary lock')
    require(score["primary_receipt_sha256"] == PINS["scoring/coordinator/primary.json"] == lock["primary_receipt_sha256"], 'primary receipt does not match the pin and lock')
    scope = read(root / "scope.json", score["provenance"]["scope_sha256"], receipts)
    terminal = read(root / "live" / "outcome.json", score["provenance"]["outcome_sha256"], receipts)
    lookup = {source["source_id"]: source["source_alias"] for source in scope["selected_sources"]}
    labels = lock["reviews"]["adjudicated"]
    packets = {alias: read(root / "scoring" / "primary" / f"{alias}.json", pin, receipts)
               for alias, pin in lock["primary_packet_sha256"].items()}
    anchors = {anchor["anchor_id"]: (anchor, alias) for alias, pkt in packets.items() for anchor in pkt["anchors"]}
    runs = {arm: Run(root, arm, path, terminal["arms"][arm], lookup, receipts,
                     score["provenance"]["authoritative_results_sha256"][arm])
            for arm, path in scope["routing"]["root_by_arm"].items()}
    rows = {arm: row_mapped(runs[arm], primary["arm_key"][arm]["rows"], labels) for arm in runs}
    result = {}
    for left, right in PAIRS:
        comparison = score["comparisons"][f"{left}/{right}"]
        for pair in comparison["matches"]:
            require(rows[left][pair["left"]["result_id"]][1]["claim_class"] == rows[right][pair["right"]["result_id"]][1]["claim_class"], 'matched rows have different reviewed claim classes')
        raw = exact_raw(runs[left], runs[right])
        traces, one_sided = {}, {}
        for side, a, b in (("left", left, right), ("right", right, left)):
            traces[a] = [compare_row(runs[a], runs[b], r, rows[a], rows[b])
                         for r in comparison[f"unmatched_{side}_rows"]]
            one_sided[a] = [trace_anchor(runs[a], runs[b], i, *anchors[i], rows[a], rows[b])
                            for i in comparison[f"anchors_only_{side}"]]
        result[f"{left}/{right}"] = {
            "raw_requests": raw, "final_counts": row_and_anchor_metrics(comparison, rows[left], rows[right]),
            "unmatched_rows": traces, "one_sided_anchors": one_sided,
            "summary": {"rows": {k: summarise(v) for k, v in traces.items()},
                        "anchors": {k: summarise(v) for k, v in one_sided.items()}},
        }
    return {"schema_version": 1, "inputs": receipts, "pairs": result,
            "methods": {
                "raw": "Multiset intersection by source alias, recorded request ID, emitted leaf/view as parsed, ordered evidence spans normalized with Task 24 results identity, and parsed cited page list for PDF requests. Duplicate keys pair by raw response slot order. Candidate count includes all candidate entries and excludes qualifier-only proposals.",
                "support": "Union coalesces locked matches and credits support from either version. Agreement counts the locked match slots and requires both versions supported. Non-double-supported matched grades are provided separately.",
                "anchors": "Locked support plus asset scope and direction. An anchored union row slot captures an anchor in either constituent row. Agreement anchor coverage is reported for any row per arm, matched rows in both arms, and the same matched row pair.",
                "trace": "Successful pinned raw responses are linked to persisted candidates by attempt, payload and occurrence and to checker verdicts by the exact checker payload key and index. Candidate-to-call/source membership/final lineage/failure/decision paths use stable IDs. First stage is the first observed difference on the candidate path. Exact grounding with recorded downstream disposition can support attribution to that gate, but cannot exclude influence from changed competitor inputs. Literal overlap and lexical resemblance supply leads only. Extraction attribution identifies a different emitted payload and does not establish a missing semantic claim or causal responsibility for the unmatched final row. The primary lineage assigns the row's request bucket. Every contributing lineage's separate stage and candidate alternatives are retained."
            }}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run(args.root.resolve())
    for pair, val in result["pairs"].items():
        print(pair, json.dumps(val["final_counts"], sort_keys=True))
        print("raw totals", {k: sum(r[k] for r in val["raw_requests"])
                             for k in ("left_candidates", "right_candidates", "matched")})
        print(json.dumps(val["summary"], sort_keys=True))
    if args.output:
        path = args.output
        require(path.is_absolute() and path.resolve() == path, 'output path must be absolute and resolved')
        require(stat.S_IMODE(path.parent.stat().st_mode) == 0o700, 'output parent directory must have mode 0700')
        require(path.parent.stat().st_uid == os.getuid(), 'output parent directory must be owned by the current user')
        data = json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2).encode() + b"\n"
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        print("output_sha256", sha(data))


if __name__ == "__main__":
    main()
