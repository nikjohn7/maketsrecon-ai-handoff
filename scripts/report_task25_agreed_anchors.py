"""Apply the locked Task 24 row judgments to the Task 25 agreed source anchors."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


FIRST_SHA = "16d2c7d5b842506b22f967567a94eca1e767a02e00829478d7b8cb93a2c1f3ca"
SECOND_SHA = "33dd987661abcb7b10ae594667930800d44ab672d72afb7cdf4d8eca59fd1436"
RESOLVER_SHA = "d08848f3b86bb6fb6511b6c73d56da06afc70857bbcd366ef59825bc1e1b718b"
SOURCE_INPUTS_SHA = "4ea1f0930c7e7a3ee1bbe826157a2f231277d5b874c673ad79831e761055ffb3"
PRIMARY_SHA = "e62b1f5b1682e8b0b7c0babc994ad256800035b5c5d67db7bef73ed120ba51cd"
LOCK_SHA = "de58ab5ea8a347b3ff5d9a13d11361a6680bbf43eb46c96faf09b01485c98227"
SCORE_SHA = "ea3daf62772ad8629e5b937913bd50e4e42dd0f0b566e33ec9c1e1f5791abfc5"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned_bytes(path, expected):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, f"changed anchor-audit input: {path.name}")
    return data


def verify_second_evidence(second, source_inputs, reader_root):
    originals = {source["source_alias"]: source for source in source_inputs["sources"]}
    require(set(second["sources"]) == originals.keys(), "second reader source scope differs")
    anchors_by_source = Counter(anchor["source_folder_id"] for anchor in second["anchors"])
    for alias, metadata in second["sources"].items():
        original = originals[alias]
        snapshot = original["markdown_snapshot"]
        require(metadata["markdown_sha256"] == snapshot["sha256"], "second-reader snapshot pin differs")
        source_dir = reader_root / "sources" / alias
        text = pinned_bytes(source_dir / "markdown-snapshot.txt", snapshot["sha256"]).decode()
        pages = {item["physical_page"]: item for item in original["selected_physical_pages"]}
        require(set(metadata["selected_physical_pages_read"]) == pages.keys(), "page review scope differs")
        require(metadata["anchor_count"] == anchors_by_source[alias], "second-reader anchor count differs")
        for page, proof in pages.items():
            pinned_bytes(source_dir / "physical-pages" / f"physical-page-{page:04d}.png", proof["sha256"])
        for anchor in second["anchors"]:
            if anchor["source_folder_id"] != alias:
                continue
            for proof in anchor["evidence"]:
                if proof["origin"] == "main_text":
                    start, end = proof["start_char"], proof["end_char"]
                    require(0 <= start < end <= len(text) and text[start:end] == proof["excerpt"],
                            f"invalid snapshot excerpt for {anchor['id']}")
                else:
                    require(proof["physical_page"] in pages and bool(proof["region"]),
                            f"invalid PDF locator for {anchor['id']}")


def verify_partition(first, second, resolver):
    require(resolver["status"] == "sealed" and resolver["outputs_observed"] is False,
            "the resolver did not attest to sealing before outcomes")
    require(resolver["inputs_sha256"] == {"first": FIRST_SHA, "second": SECOND_SHA},
            "the resolver used different reader seals")
    pairs = resolver["agreed_pairs"]
    for side, anchors, key, source_key in (
        ("first", first["anchors"], "anchor_id", "source_alias"),
        ("second", second["anchors"], "id", "source_folder_id"),
    ):
        anchor_sources = {anchor[key]: anchor[source_key] for anchor in anchors}
        id_key = f"{side}_anchor_id"
        agreed_ids = [pair[id_key] for pair in pairs]
        single_ids = [anchor[id_key] for anchor in resolver[f"{side}_only"]]
        withheld_ids = [anchor_id for group in resolver["withheld"] for anchor_id in group[f"{side}_anchor_ids"]]
        classified = agreed_ids + single_ids + withheld_ids
        require(len(set(classified)) == len(classified) == len(anchors) and set(classified) == anchor_sources.keys(),
                f"{side} reader anchors are not partitioned exactly once")
        require(all(anchor_sources[pair[id_key]] == pair["source_id"] for pair in pairs),
                "an agreed pair joins different source documents")


def locked_anchor_metrics(arm_rows, labels):
    captured, complete = set(), set()
    for row in arm_rows:
        grade = labels[row["source_alias"]][row["row_id"]]
        if grade["support"] != "supported":
            continue
        for anchor_id, elements in grade["anchors"].items():
            if elements["asset_scope"] and elements["direction"]:
                captured.add(anchor_id)
                if all(elements.values()):
                    complete.add(anchor_id)
    return captured, complete


def report(task24, task25):
    reader = task25 / "anchor-reader"
    first = json.loads(pinned_bytes(task24 / "reference/source-only-anchors.json", FIRST_SHA))
    second = json.loads(pinned_bytes(reader / "second-reader.json", SECOND_SHA))
    resolution = json.loads(pinned_bytes(reader / "resolver.json", RESOLVER_SHA))
    inputs = json.loads(pinned_bytes(task24 / "reference/source-inputs.json", SOURCE_INPUTS_SHA))
    verify_second_evidence(second, inputs, reader)
    verify_partition(first, second, resolution)

    coordinator = task24 / "scoring/coordinator"
    primary = json.loads(pinned_bytes(coordinator / "primary.json", PRIMARY_SHA))
    lock = json.loads(pinned_bytes(coordinator / "primary-lock.json", LOCK_SHA))
    scores = json.loads(pinned_bytes(coordinator / "score.json", SCORE_SHA))
    labels = lock["reviews"]["adjudicated"]
    agreed = {pair["first_anchor_id"]: pair["main_wording_site"]["origin"] for pair in resolution["agreed_pairs"]}
    ever_captured = set()
    arm_counts = {}
    for arm, rows in primary["arm_key"].items():
        captured, complete = locked_anchor_metrics(rows["rows"], labels)
        require(captured == set(scores["arms"][arm]["captured_anchors"])
                and complete == set(scores["arms"][arm]["complete_anchors"]), "locked anchor outcome differs")
        ever_captured.update(captured)
        arm_counts[arm] = {
            "captured": len(captured & agreed.keys()),
            "complete_original_elements": len(complete & agreed.keys()),
        }
    missed = {anchor_id: agreed[anchor_id] for anchor_id in sorted(agreed.keys() - ever_captured)}
    return {
        "reference_counts": resolution["counts"],
        "arm_counts": arm_counts,
        "missed_all_arms": missed,
        "missed_by_wording_site": dict(Counter(missed.values())),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task24", type=Path)
    parser.add_argument("task25", type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.task24, args.task25), indent=2, sort_keys=True))
