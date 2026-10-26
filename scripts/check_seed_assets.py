"""Verify installed prompts/taxonomy against full seed hashes and inventory prefixes."""
import hashlib
from pathlib import Path
import re

from marketsrecon.resources import PACKAGE_ROOT


def main():
    repo = Path(__file__).resolve().parents[1]
    provenance = (repo / "SEED_PROVENANCE.md").read_text()
    inventory = (repo / "MIGRATION_INVENTORY.md").read_text()
    count = 0
    for source, target, expected in re.findall(
        r"^\| `([^`]+)` \| `([^`]+)` \| `([0-9a-f]{64})` \|", provenance, re.M
    ):
        if not target.startswith("src/marketsrecon/") or not target.endswith((".md", ".csv")):
            continue
        actual = hashlib.sha256((PACKAGE_ROOT / target.removeprefix("src/marketsrecon/")).read_bytes()).hexdigest()
        if source == "prompts/REGISTRY.md":
            expected = re.search(r"Product registry SHA-256: `([0-9a-f]{64})`", provenance).group(1)
        if actual != expected:
            raise SystemExit(f"seed asset mismatch: {target}")
        if source != "prompts/REGISTRY.md" and f"`{actual[:12]}`" not in inventory:
            raise SystemExit(f"inventory prefix missing: {source}")
        print(f"{source}: {actual}")
        count += 1
    if count != 15:
        raise SystemExit(f"expected 15 seed assets, checked {count}")
    print("PASS: 13 runtime prompts and locked taxonomy are hash-identical; product catalog hash matches")


if __name__ == "__main__":
    main()
