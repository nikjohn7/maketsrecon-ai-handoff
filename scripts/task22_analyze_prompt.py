"""Build the single Task 22 extraction prompt change from the pinned control."""

from hashlib import sha256
from pathlib import Path

from marketsrecon.resources import PROMPTS_DIR

BASELINE_PROMPT = PROMPTS_DIR / "analyze_chunk.md"
EVIDENCE_RULE = Path(__file__).with_name("task22_analyze_evidence.md")
BASELINE_SHA256 = "95c0dbdf615c65cab8a3f4655139d4cea69a03a2b712f1ccc557f78e0c34e991"
EVIDENCE_RULE_SHA256 = "86a6d7ce0f93fabf50e90445fb374bfab0873503ce005a30de4e960e6ab7418d"
TREATMENT_SHA256 = "eaccc89d19a8960fb341494d05a409eca1227473fa7949a8e728aca2bce5b965"
EVIDENCE_ANCHOR = b"**Evidence.**\n"


def render_analyze_prompt() -> bytes:
    baseline = BASELINE_PROMPT.read_bytes()
    evidence_rule = EVIDENCE_RULE.read_bytes()
    if sha256(baseline).hexdigest() != BASELINE_SHA256:
        raise ValueError("Task 22 baseline analyze prompt differs from the Task 21 pin")
    if sha256(evidence_rule).hexdigest() != EVIDENCE_RULE_SHA256:
        raise ValueError("Task 22 evidence rule differs from its pin")
    if baseline.count(EVIDENCE_ANCHOR) != 1:
        raise ValueError("Task 22 analyze prompt needs exactly one evidence anchor")
    treatment = baseline.replace(EVIDENCE_ANCHOR, EVIDENCE_ANCHOR + evidence_rule, 1)
    if sha256(treatment).hexdigest() != TREATMENT_SHA256:
        raise ValueError("Task 22 rendered analyze prompt differs from its pin")
    return treatment


def materialize_analyze_prompt(directory: Path) -> Path:
    """Write the treatment in an existing experiment directory exactly once."""
    treatment = render_analyze_prompt()
    path = directory / BASELINE_PROMPT.name
    with path.open("xb") as stream:
        stream.write(treatment)
    return path


def verify_analyze_prompt(path: Path) -> str:
    """Check the frozen file before using it as the experiment override."""
    if path.name != BASELINE_PROMPT.name or path.is_symlink() or path.read_bytes() != render_analyze_prompt():
        raise ValueError("Task 22 frozen analyze prompt differs from the approved treatment")
    return TREATMENT_SHA256
