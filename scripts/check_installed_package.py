"""Run from outside the checkout with a fresh installed environment; no models."""
import importlib
import importlib.util
from pathlib import Path
import subprocess
import sys

from marketsrecon import provenance
from marketsrecon.resources import PACKAGE_ROOT
from marketsrecon.taxonomy import load_taxonomy


MODULES = ("run", "reconcile", "export", "pagecheck", "pdfinventory", "preflight", "summarize")
DEFERRED = ("eval", "crosscheck", "scout", "datefill")


def main():
    taxonomy = load_taxonomy()
    assert len(taxonomy) == 396
    paths = set()
    for name in (*MODULES, "sharedevidence", "taxonomy"):
        module = importlib.import_module(f"marketsrecon.{name}")
        for key, value in vars(module).items():
            if key.isupper() and isinstance(value, Path) and value.suffix in (".md", ".csv"):
                assert value.is_file(), (name, key, value)
                assert value.is_relative_to(PACKAGE_ROOT), value
                paths.add(value)
    hashes = provenance.collect()["files"]
    assert len([p for p in hashes if p.startswith("prompts/")]) == 13
    assert "taxonomy/Asset Class List - Locked.csv" in hashes
    assert "prompts/REGISTRY.md" not in hashes
    for name in DEFERRED:
        assert importlib.util.find_spec(f"marketsrecon.{name}") is None
    assert not any(f"marketsrecon.{name}" in sys.modules for name in DEFERRED)
    for name in MODULES:
        subprocess.run([sys.executable, "-m", f"marketsrecon.{name}", "--help"], check=True, stdout=subprocess.DEVNULL)
    print(f"PASS: 7 CLI help entry points; 396 leaves; {len(paths)} asset constants; {len(hashes)} provenance inputs; no deferred modules")


if __name__ == "__main__":
    main()
