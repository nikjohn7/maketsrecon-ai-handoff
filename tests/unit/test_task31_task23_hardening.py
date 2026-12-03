from types import SimpleNamespace

import pytest

from scripts import adjudicate_task23_review_savings as task23


@pytest.mark.parametrize('field,changed', [
    ('scope', 'different'), ('horizon', 'different'),
    ('material_conditions', ['different']), ('material_qualifiers', ['different']),
])
def test_material_signature_rejects_different_material_terms(field, changed):
    anchor = {'leaf': 'asset', 'view': 'O', 'scope': 'local', 'horizon': 'annual',
              'material_conditions': ['a'], 'material_qualifiers': ['b']}
    assert task23.material_signature(anchor) != task23.material_signature({**anchor, field: changed})


def test_unresolved_null_claim_fails_closed():
    label = {'claim': None, 'verdict': 'unresolved', 'supporting_evidence_ids': [], 'anchor_matches': {}}
    with pytest.raises(task23.launcher.prior.ComparisonError, match='structured claim'):
        list(task23.support_choices(SimpleNamespace(tasks={}), 'x', label, {}))


@pytest.mark.parametrize('field,value', [
    ('scope', 'other'), ('horizon', 'other'),
    ('material_conditions', ['other']), ('material_qualifiers', ['other']),
])
def test_consensus_mismatch_requires_resolver(monkeypatch, field, value):
    monkeypatch.setattr(task23, 'sealed_location_list', lambda *args: None)
    anchor = {'anchor_id': 'a', 'status': 'supported', 'priority': 'high',
              'leaf': 'asset', 'view': 'O', 'scope': 'local', 'horizon': 'annual',
              'material_conditions': ['condition'], 'material_qualifiers': ['qualifier'], 'locators': []}
    seal = {'readers': [{'file': 'r1'}, {'file': 'r2'}], 'disputes': {'packet': {'sha256': 'packet'}}}
    readers = [{'reader_id': name, 'sources': {'source': {'anchors': [item]}}}
               for name, item in [('one', anchor), ('two', {**anchor, field: value})]]
    packet = {'scope_sha256': task23.launcher.SCOPE_SHA, 'sources_csv_sha256': task23.launcher.SOURCES_SHA,
              'outputs_observed': False, 'cases': {}}
    coordinator = {'readers': [{**record, 'reader_id': reader['reader_id']}
                               for record, reader in zip(seal['readers'], readers)],
                   'disputes': seal['disputes']['packet'], 'dispute_mappings': {},
                   'consensus': {'a': {'source_id': 'source', 'anchor': anchor,
                                       'source_claims': [{'reader_file': 'r1', 'anchor_index': 0},
                                                         {'reader_file': 'r2', 'anchor_index': 0}]}}}
    resolver = {'disputes_sha256': 'packet', 'decisions': {}}
    with pytest.raises(task23.launcher.prior.ComparisonError, match='use the resolver'):
        task23.reconstruct_reference(seal, readers, coordinator, packet, resolver, {})
