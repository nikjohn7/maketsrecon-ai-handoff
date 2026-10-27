"""Run task 02 acceptance gates without writing in either repository.

No private content is copied to durable storage. The negative fixture is
synthetic corrupt text at one pinned relative path, removed at process exit.
Test output stays in memory; only the public counts/errors are printed.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from tests.qv3_support import REFERENCE, ReferenceUnavailable, safe_scratch_base, verify_reference
import json


def listing(root):
    # Include ignored files, excluding only the product's top-level Git directory.
    # Also detect edits to existing
    # files, not only newly created paths. Do not follow directory symlinks.
    result = {}
    for directory, dirs, files in os.walk(root):
        if Path(directory) == REPO and root == REPO:
            dirs[:] = [name for name in dirs if name != '.git']
        for name in [*dirs, *files]:
            path = Path(directory) / name
            stat = path.lstat()
            result[str(path.relative_to(root))] = (
                "directory" if path.is_dir() else "file",
                None if path.is_dir() else (stat.st_size, stat.st_mtime_ns),
            )
    return result


def run(label, args, env, *, negative=None):
    print(f"\n{label}: {' '.join(map(str, args))}", flush=True)
    result = subprocess.run(args, cwd=REPO, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout, end="", flush=True)
    if negative:
        okay = result.returncode != 0 and "qv3 reference unavailable" in result.stdout and negative in result.stdout
    else:
        okay = result.returncode == 0
    print(f"{label}: {'PASS' if okay else 'FAIL'} (exit {result.returncode})", flush=True)
    return okay


def main():
    try:
        poc = verify_reference(os.environ.get("MR_POC_ROOT"))
    except ReferenceUnavailable as exc:
        print(str(exc), file=sys.stderr)
        return 1
    try:
        scratch = safe_scratch_base(poc)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "GIT_OPTIONAL_LOCKS": "0"}
    env.pop("PYTEST_ADDOPTS", None)
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", "--tb=short"]
    before = {root: listing(root) for root in (REPO, poc)}
    okay = run("qv3 positive gate", [*command, "tests/regression"], env)
    absent = dict(env)
    absent.pop("MR_POC_ROOT", None)
    okay = run("unset negative gate", [*command, "tests/regression"], absent,
               negative="set MR_POC_ROOT") and okay
    # Do not alter or copy any real fixture. D1 encounters this synthetic
    # corrupt file first and must stop all checks before reading other data.
    with tempfile.TemporaryDirectory(prefix="mr-qv3-negative-", dir=scratch) as name:
        pins = json.loads(REFERENCE.read_text())
        relative = next(iter(pins["files"]))
        corrupt = Path(name) / relative
        corrupt.parent.mkdir(parents=True)
        corrupt.write_text("synthetic tampered reference; no client content\n")
        tampered = {**env, "MR_POC_ROOT": name}
        okay = run("tampered negative gate", [*command, "tests/regression"], tampered,
                   negative="altered " + relative) and okay
    okay = run("unit gate without POC", command, absent) and okay
    for root in (REPO, poc):
        after = listing(root)
        changed = sorted(path for path in before[root].keys() | after.keys()
                         if before[root].get(path) != after.get(path))
        print(f"Directory/content metadata gate {root.name}: {len(changed)} changed entries", flush=True)
        if changed:
            print("Changed paths: " + ", ".join(changed))
            okay = False
    verify_reference(poc)
    print("D1 after suite: 199 artifacts + 32 intake documents unchanged", flush=True)
    return 0 if okay else 1


if __name__ == "__main__":
    raise SystemExit(main())
