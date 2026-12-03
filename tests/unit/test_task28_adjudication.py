"""Check the blind adjudicator's reader-agreement rules on invented data."""
import pytest

from scripts import adjudicate_task28_qualifier_trial as review
from scripts import run_task28_qualifier_trial as trial


def test_resolver_can_change_a_disputed_limit_but_must_keep_the_agreed_ones():
    a = {"support": True, "anchors": {"first": {"limits": [True, True]}}}
    b = {"support": True, "anchors": {"first": {"limits": [False, True]}}}
    review.preserve_agreed(a, b, b)
    with pytest.raises(trial.prior.ComparisonError, match="changed an agreed judgment"):
        review.preserve_agreed(a, b, {"support": True, "anchors": {"first": {"limits": [False, False]}}})


def test_reference_requires_a_distinct_matching_witness_from_each_reader():
    source = {"source_alias": "source", "direction": "O"}
    readers = {role: {"anchors": [dict(source, anchor_id="one")]} for role in ("reader-a", "reader-b")}
    anchor = dict(source, evidence_type="pdf_prose", reader_anchor_ids={"reader-a": "one", "reader-b": "one"})
    trial.verify_agreement([anchor], readers)
    for invalid in ([anchor, anchor], [dict(anchor, source_alias="another")], [dict(anchor, direction="N")]):
        with pytest.raises(trial.prior.ComparisonError, match="distinct independent witnesses"):
            trial.verify_agreement(invalid, readers)
