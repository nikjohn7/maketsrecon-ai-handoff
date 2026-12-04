"""Score the completed Task 27 blind leaf-mapping answer sheet offline."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path


ARMS = ("R1", "R2", "Q1", "Q2")
REPEAT_PAIRS = ({"R1", "R2"}, {"Q1", "Q2"})
SITE_LABELS = {
    "main_text": "Main text",
    "pdf_page_prose": "PDF prose",
    "designed_layout": "Designed layout",
}
TYPE_LABELS = {
    "leaf_mismatch": "Leaf mismatch",
    "taxonomy_no_match": "Taxonomy no match",
    "never_emitted": "Never emitted",
    "repeat_relabel": "Same-prompt relabel",
}
VERDICTS = (
    "System right", "Readers right", "Both acceptable", "Neither right",
    "Call should have been emitted", "Call should be omitted",
)
ANSWERS = ("item_id", "answer", "note")


def unique_set(values, label, allowed=None):
    if not isinstance(values, list) or any(not isinstance(v, str) or not v for v in values):
        raise ValueError(f"{label} must be a list of nonempty strings")
    members = set(values)
    if len(members) != len(values) or allowed is not None and not members <= set(allowed):
        raise ValueError(f"{label} contains a duplicate or unknown value")
    return members


def load_key(path, expected_sha256):
    data = path.read_bytes()
    if expected_sha256 is not None and sha256(data).hexdigest() != expected_sha256.lower():
        raise ValueError("sealed key SHA-256 differs from the expected hash")
    key = json.loads(data)
    if not isinstance(key, dict) or key.get("schema_version") != 1:
        raise ValueError("unsupported sealed key schema")
    return key


def read_answers(path, items):
    answers = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle, strict=True)
        if rows.fieldnames != list(ANSWERS):
            raise ValueError("expected CSV columns item_id, answer, note")
        for row in rows:
            if None in row or None in row.values():
                raise ValueError(f"invalid CSV row ending on line {rows.line_num}")
            item_id, answer, note = (row[field].strip() for field in ANSWERS)
            if item_id not in items or item_id in answers:
                raise ValueError(f"unknown or duplicate item ID on line {rows.line_num}")
            allowed = ("YES", "NO") if items[item_id]["type"] == "never_emitted" else (
                "A", "B", "BOTH", "NEITHER",
            )
            if answer.upper() not in allowed:
                raise ValueError(f"{item_id} needs one of {', '.join(allowed)}")
            if len(note.splitlines()) > 1:
                raise ValueError(f"{item_id} note must fit on one line")
            answers[item_id] = answer.upper()
    if answers.keys() != items.keys():
        raise ValueError(f"answer sheet is missing {len(items.keys() - answers.keys())} item(s)")
    return answers


def validate_item(item, anchors):
    item_id, kind, site = item["item_id"], item["type"], item["wording_site"]
    if not isinstance(item_id, str) or not item_id or kind not in TYPE_LABELS or site not in SITE_LABELS:
        raise ValueError("sealed key has an invalid item ID, item type or wording site")
    origins = item.get("option_origins", {})
    if kind == "never_emitted":
        valid_origins = not origins
    elif kind == "repeat_relabel":
        valid_origins = origins.keys() == {"A", "B"}
        if valid_origins:
            first, second = (unique_set(origins[option], f"{item_id} {option} origins", ARMS) for option in "AB")
            valid_origins = bool(first and second and not first & second) and all(
                bool(pair & first) == bool(pair & second) for pair in REPEAT_PAIRS
            )
    else:
        valid_origins = origins.keys() == {"A", "B"} and sorted(origins.values()) == [
            ["readers"], ["system"],
        ]
    if not valid_origins:
        raise ValueError(f"{item_id} has invalid option origins")
    if kind != "repeat_relabel" and item.get("anchor_id") not in anchors:
        raise ValueError(f"{item_id} has an unknown anchor ID")
    mapping = unique_set(item.get("mapping_capture_arms", []), f"{item_id} mapping arms", ARMS)
    published = unique_set(item.get("published_capture_arms", []), f"{item_id} published arms", ARMS)
    if not published <= mapping or (kind != "leaf_mismatch" and mapping):
        raise ValueError(f"{item_id} has invalid capture arms")


def verdict(item, answer):
    if item["type"] == "never_emitted":
        return "Call should have been emitted" if answer == "YES" else "Call should be omitted"
    if answer == "BOTH":
        return "Both acceptable"
    if answer == "NEITHER":
        return "Neither right"
    return "Readers right" if item["option_origins"][answer] == ["readers"] else "System right"


def score(key, answer_path):
    anchors = unique_set(key["agreed_anchors"], "agreed anchors")
    if not anchors or set(key["baseline_capture"]) != set(ARMS):
        raise ValueError("expected agreed anchors and baseline captures for all four runs")
    baseline = {arm: unique_set(key["baseline_capture"][arm], f"{arm} baseline", anchors) for arm in ARMS}
    items = {item["item_id"]: item for item in key["items"]}
    if not 1 <= len(items) <= 40 or len(items) != len(key["items"]):
        raise ValueError("expected one to forty unique items in the sealed key")
    for item in items.values():
        validate_item(item, anchors)
    answers = read_answers(answer_path, items)

    counts = defaultdict(Counter)
    mapping = {arm: set(ids) for arm, ids in baseline.items()}
    published = {arm: set(ids) for arm, ids in baseline.items()}
    preferred_runs = Counter()
    for item_id, answer in answers.items():
        item = items[item_id]
        outcome = verdict(item, answer)
        counts[item["type"], item["wording_site"]][outcome] += 1
        if item["type"] == "repeat_relabel" and answer in {"A", "B"}:
            preferred_runs.update(item["option_origins"][answer])
        if item["type"] == "leaf_mismatch" and outcome in {"System right", "Both acceptable"}:
            for arm in item.get("mapping_capture_arms", []):
                mapping[arm].add(item["anchor_id"])
            for arm in item.get("published_capture_arms", []):
                published[arm].add(item["anchor_id"])
    return counts, baseline, mapping, published, len(anchors), preferred_runs


def render(counts, baseline, mapping, published, anchor_total, preferred_runs):
    def verdict_row(label, values):
        return [label, values.total(), *(values[outcome] for outcome in VERDICTS)]

    def table(columns, rows):
        for row in (columns, ("---",) * len(columns), *rows):
            print("| " + " | ".join(map(str, row)) + " |")

    headers = ("Group", "Items", *VERDICTS)
    print("# Task 27 blind leaf-mapping review results\n")
    by_type = defaultdict(Counter)
    by_site = defaultdict(Counter)
    detail = []
    for kind, site in sorted(counts):
        values = counts[kind, site]
        by_type[kind].update(values)
        by_site[site].update(values)
        detail.append(verdict_row(f"{TYPE_LABELS[kind]} / {SITE_LABELS[site]}", values))
    table(headers, [verdict_row("All items", sum(by_type.values(), Counter())),
                    *(verdict_row(label, by_type[kind]) for kind, label in TYPE_LABELS.items()),
                    *(verdict_row(label, by_site[site]) for site, label in SITE_LABELS.items())])
    print("\n## Item type by wording site\n")
    table(headers, detail)
    print("\nA single chosen relabel option counts as a system win. Preferred relabel options appeared in "
          + ", ".join(f"{arm} ({preferred_runs[arm]})" for arm in ARMS) + ".")
    print("\n## Anchor capture after leaf review\n")
    table(("Run", "Agreed anchors", "Saved baseline", "Reviewed published capture", "Reviewed extraction coverage"),
          [(arm, anchor_total, len(baseline[arm]), len(published[arm]), len(mapping[arm])) for arm in ARMS])
    print("\nAn accepted system leaf earns extraction credit where the saved candidate retained scope and direction. "
          "Published capture also requires a supported saved final row under that leaf.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answer_sheet", type=Path)
    parser.add_argument("sealed_key", type=Path)
    parser.add_argument("--key-sha256", required=True, help="expected SHA-256 of the sealed key")
    args = parser.parse_args(argv)
    try:
        render(*score(load_key(args.sealed_key, args.key_sha256), args.answer_sheet))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
