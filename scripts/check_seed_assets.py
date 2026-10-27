"""Verify installed prompts/taxonomy against full seed hashes and inventory prefixes."""
import hashlib
import json
from pathlib import Path
import re

from marketsrecon.resources import PACKAGE_ROOT

# The user authorized the RE - Canada category correction on 2026-10-27.
AUTHORIZED_TAXONOMY_SHA256 = "473634db23795abbab6d8ed5424aa0d5bfdfe087795b3964054eb8a3d8b6b865"

def main():
    repo = Path(__file__).resolve().parents[1]
    provenance = (repo / "SEED_PROVENANCE.md").read_text()
    inventory = (repo / "MIGRATION_INVENTORY.md").read_text()
    current = json.loads((repo / "CURRENT_ASSET_HASHES.json").read_text())
    count = 0
    for source, target, expected in re.findall(
        r"^\| `([^`]+)` \| `([^`]+)` \| `([0-9a-f]{64})` \|", provenance, re.M
    ):
        if not target.startswith("src/marketsrecon/") or not target.endswith((".md", ".csv")):
            continue
        actual = hashlib.sha256((PACKAGE_ROOT / target.removeprefix("src/marketsrecon/")).read_bytes()).hexdigest()
        if actual != current.get(target):
            raise SystemExit(f"seed asset mismatch: {target}")
        if source.startswith("excel-file/") and actual != AUTHORIZED_TAXONOMY_SHA256:
            raise SystemExit(f"locked taxonomy differs from authorized version: {source}")
        if source != "prompts/REGISTRY.md":
            rows = [line for line in inventory.splitlines() if line.startswith(f"| `{source}` |")]
            if len(rows) != 1:
                raise SystemExit(f"inventory entry missing or duplicated: {source}")
            columns = [cell.strip() for cell in rows[0].strip("|").split("|")]
            prefix_field = columns[4]
            if (prefix_field != f"`{expected[:12]}`" if source.startswith("prompts/") else f"Manifest hash prefix `{expected[:12]}`" not in prefix_field):
                raise SystemExit(f"inventory prefix mismatch: {source}")
        print(f"{source}: {actual}")
        count += 1
    if count != 15:
        raise SystemExit(f"expected 15 seed assets, checked {count}")
    print("PASS: source-specific seed prefixes and current asset hashes match")


if __name__ == "__main__":
    main()
