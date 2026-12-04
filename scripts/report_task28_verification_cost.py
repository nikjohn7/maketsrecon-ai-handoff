"""Account for Task 28 visual quote verification from pinned recorder attempts."""

from collections import Counter, defaultdict, deque
from hashlib import file_digest, sha256
import json
from pathlib import Path
from typing import NamedTuple

from marketsrecon.llm import _parse_qualifier_only, parse_qualifier_response, parse_quote_visual_verification
from marketsrecon.pagecheck import cited_pages
from marketsrecon.recording import RecordingError, content_hash
from marketsrecon.run import _pdf_page_texts, _pdf_qualifier_page, _pdf_qualifier_text_forms

DOMINANT_ALIAS = "fe1b3d8f5776a2c3"
VISUAL = "visual_verifier"
VERBATIM = "present_verbatim"


class Quote(NamedTuple):
    leaf: str
    view: str
    text: str
    locator: str


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _pinned_bytes(path, digest):
    data = path.read_bytes()
    _require(not path.is_symlink() and sha256(data).hexdigest() == digest,
             f"Task 28 receipt differs for {path.name}")
    return data


def _pinned_json(path, digest):
    return json.loads(_pinned_bytes(path, digest))


def _records(output, receipt):
    root = Path(output) / "model-records"
    index = _pinned_json(root / "index.json", receipt["recorder_index_sha256"])
    _pinned_bytes(Path(output) / "reconciled/results.json", receipt["results_sha256"])
    pins = receipt["attempt_record_sha256"]
    seen = set()
    entries = []
    for item in index["attempts"]:
        name = item["file"]
        _require(Path(name).name == name and name not in seen and name in pins,
                 "Task 28 recorder index contains an unexpected attempt")
        seen.add(name)
        record = _pinned_json(root / name, pins[name])
        _require(all(item[key] == record[key] for key in
                     ("call_id", "attempt", "source_id", "chunk_id", "stage", "status"))
                 and content_hash(record["inputs"]) == record["inputs_hash"],
                 "Task 28 attempt metadata differs from recorder index")
        entries.append(record)
    _require(len(seen) == len(pins) == index["record_count"] == receipt["launches"]
             and Counter(r["stage"] for r in entries) == receipt["launches_by_stage"],
             "Task 28 attempt counts differ from receipt")
    return entries


def _logical_requests(records):
    """Reassemble sequential parser repairs without counting them as page probes."""
    groups = []
    for record in records:
        if record["attempt"] == 1:
            groups.append([record])
            continue
        _require(groups and groups[-1][-1]["status"] == "parse_error"
                 and record["attempt"] == len(groups[-1]) + 1
                 and all(record.get(key) == groups[-1][0].get(key) for key in
                         ("call_id", "stage", "source_id", "chunk_id", "inputs", "visual_pdf")),
                 "Task 28 parser repair differs from its original request")
        groups[-1].append(record)
    _require(len({group[0]["call_id"] for group in groups}) == len(groups),
             "Task 28 call ID occurs in multiple logical requests")
    return groups


def _quote_input(record):
    fields = record["inputs"]
    _require(fields["source_id"] == record["source_id"], "Task 28 verifier source differs")
    return Quote(fields["sub_asset_class"], fields["view"], fields["evidence_quote"], fields["locator"])


def _probe(group, chunk, source):
    record = group[-1]
    pdf = source["pdf"]
    visual = record["visual_pdf"]
    pages = visual["requested_pages"]
    _require(pages and len(pages) == len(set(pages)) and set(pages) <= set(chunk["physical_pages"])
             and visual["page_scope_complete"] is True
             and visual["pdf_path"] == record["inputs"]["native_source_path"] == pdf["path"]
             and visual["pdf_sha256"] == record["input_file_hashes"][pdf["path"]] == pdf["sha256"],
             "Task 28 verifier is outside the frozen physical-page scope")
    _require(record["status"] == "success", "Task 28 verification lacks a parsed result")
    judgment = parse_quote_visual_verification(record["response_text"])
    _require(judgment == record["parsed_payload"], "Task 28 verifier judgment differs from response")
    return {"call_id": record["call_id"], "pages": pages, "judgment": judgment,
            "provider_launches": len(group), "parser_repairs": len(group) - 1}


def _page_text(pdf, cache):
    path = Path(pdf["path"])
    if path not in cache:
        with path.open("rb") as handle:
            _require(file_digest(handle, "sha256").hexdigest() == pdf["sha256"],
                     "Task 28 source PDF differs from frozen bytes")
        texts = _pdf_page_texts(path)
        _require(texts is not None, "Task 28 source PDF text could not be replayed")
        cache[path] = [_pdf_qualifier_text_forms(page) for page in texts]
    return cache[path]


def _qualifiers(proposals, groups, chunk, source, cache):
    """Replay the original loop so identical quote occurrences get their own probes."""
    requests = deque(groups)
    rows = []
    pages = chunk["physical_pages"]
    for proposal in proposals:
        row = {**proposal, "probes": [], "visual_launches": 0}
        rows.append(row)
        if not pages:
            continue
        pdf = source["pdf"]
        texts = _page_text(pdf, cache)
        _require(all(1 <= page <= len(texts) for page in pages),
                 "Task 28 PDF no longer covers its frozen chunk")
        forms = {page: texts[page - 1] for page in pages}
        ordered = sorted(pages, key=lambda page: page not in proposal["cited_pages"])

        def recorded_judgment(expected, _path):
            try:
                _require(requests, "Task 28 qualifier is missing a recorded page probe")
                group = requests.popleft()
                actual = _probe(group, chunk, source)
                _require(_quote_input(group[-1]) == Quote(expected.sub_asset_class, expected.view,
                                                         expected.evidence_quote, expected.locator)
                         and actual["pages"] == [expected.page],
                         "Task 28 qualifier page probe differs from the next proposal occurrence")
            except (ValueError, KeyError, TypeError) as exc:
                # The product verifier loop swallows ordinary failures and moves
                # to the next page. RecordingError preserves the strict audit.
                raise RecordingError(str(exc)) from exc
            row["probes"].append({**actual, "page": expected.page})
            row["visual_launches"] += actual["provider_launches"]
            return actual["judgment"]

        _pdf_qualifier_page(proposal["quote"], proposal["leaf"], proposal["view"], chunk["chunk_id"],
                            Path(pdf["path"]), ordered, forms, recorded_judgment)
    _require(not requests, "Task 28 contains an unmatched qualifier page probe")
    return rows


def _proposal_rows(record):
    candidates, _summary = parse_qualifier_response(record["response_text"])
    qualifier_only = _parse_qualifier_only(record["raw_response_json"])
    entries = [(c, c.cited_pages, "candidate") for c in candidates]
    entries.extend((c, (), "qualifier_only") for c in qualifier_only)
    proposals = [
        {"kind": item.kind, "quote": item.quote, "leaf": c.sub_asset_class, "view": c.view,
         "cited_pages": list(cited), "emitter": emitter, "emitter_index": index,
         "proposal_index": position, "chunk_id": record["chunk_id"]}
        for index, (c, cited, emitter) in enumerate(entries, 1)
        for position, item in enumerate(c.qualifiers, 1)
    ]
    quotes = Counter(Quote(c.sub_asset_class, c.view, c.evidence_quote, c.locator) for c in candidates)
    return proposals, quotes


def _document_workload(sources, records, cache):
    chunks = {(s["source_id"], c["chunk_id"]): c for s in sources.values()
              for c in s["archived_analyze_geometry"]["chunks"]}
    pending_chunks = set(chunks)
    qualifiers, call_probes = defaultdict(list), defaultdict(list)
    groups = _logical_requests(records)
    quotes = {}
    cursor = 0
    last_analysis = max(i for i, group in enumerate(groups) if group[-1]["stage"] == "analyze")
    while cursor < len(groups):
        group = groups[cursor]
        record = group[-1]
        source_id = record["source_id"]
        key = source_id, record["chunk_id"]
        cursor += 1
        if record["stage"] == "analyze":
            _require(key in pending_chunks and record["status"] == "success"
                     and record["inputs"] == {"source_id": source_id, "chunk_id": key[1]},
                     "Task 28 analysis differs from frozen chunk coverage")
            pending_chunks.remove(key)
            chunk = chunks[key]
            visual = record.get("visual_pdf", {})
            _require(visual.get("requested_pages", []) == chunk["physical_pages"],
                     "Task 28 analysis page request differs from frozen chunk")
            if chunk["physical_pages"]:
                pdf = sources[source_id]["pdf"]
                _require(visual["pdf_path"] == pdf["path"]
                         and visual["pdf_sha256"] == record["input_file_hashes"][pdf["path"]] == pdf["sha256"],
                         "Task 28 analysis PDF differs from the frozen source")
            proposals, quotes[key] = _proposal_rows(record)
            probes = []
            while cursor < len(groups):
                next_record = groups[cursor][-1]
                if (next_record["stage"] != VISUAL
                        or (next_record["source_id"], next_record["chunk_id"]) != key):
                    break
                probes.append(groups[cursor])
                cursor += 1
            qualifiers[source_id].extend(_qualifiers(proposals, probes, chunk, sources[source_id], cache))
        elif record["stage"] == VISUAL:
            quote = _quote_input(record)
            _require(cursor - 1 > last_analysis and quotes.get(key, {}).get(quote, 0) > 0,
                     "Task 28 call quote probe does not match an emitted candidate")
            quotes[key][quote] -= 1
            probe = _probe(group, chunks[key], sources[source_id])
            _require(probe["pages"] == [page for page in cited_pages(quote.locator) if page >= 1],
                     "Task 28 call quote request differs from the candidate locator")
            call_probes[source_id].append({**probe, "quote": quote.text, "chunk_id": key[1]})
    _require(not pending_chunks, "Task 28 arm is missing frozen analysis chunks")
    return {source_id: {"qualifiers": qualifiers[source_id], "call_quote_probes": call_probes[source_id]}
            for source_id in sources}


def _summary(documents):
    proposals = [q for doc in documents.values() for q in doc["qualifiers"]]
    counts = [len(q["probes"]) for q in proposals]
    nonzero = [n for n in counts if n]
    proposal_launches = [q["visual_launches"] for q in proposals]
    doc_probe_counts = [sum(len(q["probes"]) for q in doc["qualifiers"])
                        + sum(len(p["pages"]) for p in doc["call_quote_probes"])
                        for doc in documents.values()]
    qualifiers = [(alias, q["quote"], probe) for alias, doc in documents.items()
                  for q in doc["qualifiers"] for probe in q["probes"]]
    calls = [(alias, probe["quote"], probe) for alias, doc in documents.items()
             for probe in doc["call_quote_probes"]]
    combined = qualifiers + calls
    qualifier_pages = {(alias, p["page"]) for alias, _, p in qualifiers}
    attempts_by_page = Counter((alias, page) for alias, _, p in combined for page in p["pages"])
    accepted = Counter()
    distinct_accepted = defaultdict(set)
    for alias, text, probe in combined:
        if probe["judgment"] == VERBATIM and len(probe["pages"]) == 1:
            page = alias, probe["pages"][0]
            accepted[page] += 1
            distinct_accepted[page].add(text)
    launches = sum(p["provider_launches"] for _, _, p in combined)
    return {
        "documents": len(documents),
        "qualifier_proposals": len(counts),
        "qualifier_proposals_with_zero_probes": counts.count(0),
        "qualifier_proposals_with_probes": len(nonzero),
        "qualifier_probes_per_proposal": dict(sorted(Counter(counts).items())),
        "qualifier_min_max_probes": [min(counts), max(counts)] if counts else None,
        "qualifier_min_max_probes_among_probed": [min(nonzero), max(nonzero)] if nonzero else None,
        "qualifier_launches_per_proposal": dict(sorted(Counter(proposal_launches).items())),
        "qualifier_page_probes": len(qualifiers),
        "qualifier_provider_launches": sum(p["provider_launches"] for _, _, p in qualifiers),
        "qualifier_verbatim": sum(p["judgment"] == VERBATIM for _, _, p in qualifiers),
        "qualifier_one_launch_per_probed_page": len(qualifier_pages),
        "call_quote_requests": len(calls),
        "call_quote_page_probes": sum(len(p["pages"]) for _, _, p in calls),
        "call_quote_provider_launches": sum(p["provider_launches"] for _, _, p in calls),
        "call_quote_verbatim": sum(p["judgment"] == VERBATIM for _, _, p in calls),
        "all_visual_provider_launches": launches,
        "all_visual_requests": len(combined),
        "all_visual_page_probes": sum(attempts_by_page.values()),
        "all_visual_min_max_probes_per_document": [min(doc_probe_counts), max(doc_probe_counts)],
        "all_visual_judgments": dict(Counter(p["judgment"] for _, _, p in combined)),
        "parser_repair_launches": sum(p["parser_repairs"] for _, _, p in combined),
        "repeat_page_probes": sum(attempts_by_page.values()) - len(attempts_by_page),
        "pages_with_multiple_probes": sum(n > 1 for n in attempts_by_page.values()),
        "physical_pages_with_verbatim_quotes": len(accepted),
        "verbatim_judgments_without_single_page_attribution": sum(
            p["judgment"] == VERBATIM and len(p["pages"]) > 1 for _, _, p in combined
        ),
        "pages_with_multiple_verbatim_quotes": sum(n > 1 for n in accepted.values()),
        "pages_with_multiple_distinct_verbatim_quotes": sum(len(texts) > 1 for texts in distinct_accepted.values()),
        "verbatim_quotes_on_shared_pages": sum(n for n in accepted.values() if n > 1),
        "distinct_verbatim_quotes_on_shared_pages": sum(len(distinct_accepted[key])
                                                       for key, n in accepted.items() if n > 1),
        "one_launch_per_probed_page": len(attempts_by_page),
        "launches_saved_with_one_per_probed_page": launches - len(attempts_by_page),
    }


def _public_arm(documents):
    return {"totals": _summary(documents),
            "by_document": {alias: _summary({alias: doc}) for alias, doc in documents.items()}}


def verification_cost(scope, state, output_roots):
    """Return alias-level counts and private quote occurrences for the two completed Q arms.

    A page batch is one logical launch per arm, source and physical page in the
    observed verifier requests. This assumes one successful response per batch
    and measures launch counts only. Shared-page counts include only verbatim
    judgments with an exact page attribution. The mapping under "private"
    contains source-derived quotes and belongs in the private trial directory.
    """
    sources = {s["source_id"]: s for s in scope["selected_sources"]}
    _require(len(sources) == len({s["source_alias"] for s in sources.values()}) == 6
             and DOMINANT_ALIAS in {s["source_alias"] for s in sources.values()},
             "Task 28 report requires the six frozen document aliases")
    public = {"all_six": {}, "excluding_dominant": {}}
    private = {}
    cache = {}
    for arm in ("Q1", "Q2"):
        records = _records(output_roots[arm], state["arms"][arm])
        measured = _document_workload(sources, records, cache)
        documents = {s["source_alias"]: measured[source_id] for source_id, s in sources.items()}
        public["all_six"][arm] = _public_arm(documents)
        public["excluding_dominant"][arm] = _public_arm(
            {alias: doc for alias, doc in documents.items() if alias != DOMINANT_ALIAS})
        private[arm] = documents
    return {"public": public, "private": private}
