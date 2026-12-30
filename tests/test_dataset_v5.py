"""Verify the V5 candidate without treating AI annotations as human review."""
import hashlib
import json
from collections import Counter
from pathlib import Path

from src.audit_dataset import audit_records
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import validate

ROOT = Path(__file__).resolve().parents[1]
V4 = ROOT / 'data/prompts/multilingual_expanded_v4_candidate.jsonl'
V5 = ROOT / 'data/prompts/multilingual_expanded_v5_candidate.jsonl'
INTENTS = ROOT / 'data/intents/all_intents_v5_candidate.json'
CONFIG = ROOT / 'configs/dataset_expansion_v5_candidate.json'
LEDGER = ROOT / 'data/reviews/dataset_v5_decisions.json'
AUDIT = ROOT / 'data/reviews/dataset_v5_audit.json'
V4_SHA = '0f4ac57fb8607f46fe6f0924c6122d3a65b722b832d97b63259d067fba15dbfb'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def rows(path):
    return {r['prompt_id']: r for r in (json.loads(line) for line in path.read_text(encoding='utf-8').splitlines())}


def test_only_two_bound_and_logged_text_edits():
    before, after = rows(V4), rows(V5)
    ledger = read(LEDGER)
    assert digest(V4) == ledger['source_dataset_sha256'] == V4_SHA
    assert ledger['candidate_dataset_sha256'] == digest(V5)
    assert list(before) == list(after) and len(after) == 600
    decisions = {d['prompt_id']: d for d in ledger['decisions']}
    assert set(decisions) == {'INT022_te_romanized', 'INT024_te_romanized',
                              'INT025_te_native', 'INT025_te_romanized'}
    assert {k for k in before if before[k] != after[k]} == {
        'INT022_te_romanized', 'INT024_te_romanized'}
    for pid, original in before.items():
        candidate = after[pid]
        changes = {k for k in original if original[k] != candidate[k]}
        assert changes == ({'text'} if decisions.get(pid, {}).get('decision') == 'apply' else set())
        if changes:
            assert decisions[pid]['before'] == original['text']
            assert decisions[pid]['after'] == candidate['text']
            assert original['text'].replace('pempodisth', 'pempondisth') == candidate['text']
    assert all(after[pid]['reference'] == before[pid]['reference'] for pid in after)
    assert {d['decision'] for d in decisions.values()} == {'apply', 'defer'}
    assert all(decisions[pid]['decision'] == 'defer' for pid in ('INT025_te_native', 'INT025_te_romanized'))
    assert ledger['source_review_type'] == 'ai_assisted'
    assert ledger['independent_human_verification'] is False


def test_rebuild_and_manifest(tmp_path):
    regenerated = expand_intents(read(INTENTS), read(ROOT / 'data/prompts/intent_allocation.json'),
                                  config=read(CONFIG), require_complete=True)
    path = tmp_path / 'rebuilt.jsonl'
    assert write_validated_dataset(regenerated, path) == 600
    assert path.read_bytes() == V5.read_bytes()
    assert validate(V5, full_matrix=True) == (600, [])
    manifest = read(V5.with_suffix('.manifest.json'))
    assert manifest['dataset_sha256'] == digest(V5)
    assert manifest['parent_dataset_sha256'] == V4_SHA
    assert manifest['correction_manifest_sha256'] == digest(LEDGER)
    assert manifest['review_annotations_for_candidate'] == 0
    assert manifest['independent_human_review_count'] == 0
    assert manifest['provenance_counts'] == {'machine': 600}
    assert manifest['review_status_counts'] == {'unreviewed': 600}
    assert manifest['split_counts'] == {'train': 420, 'val': 90, 'test': 90}
    groups = Counter(r['intent_id'] for r in regenerated)
    assert len(groups) == 60 and set(groups.values()) == {10}


def test_lexical_leakage_audit_matches_candidate():
    audit = audit_records(list(rows(V5).values()))
    audit.update(dataset_file=V5.name, dataset_sha256=digest(V5))
    assert audit == read(AUDIT)
    assert audit['cross_split_pairs'] == 83700
    assert all(v == 0 for v in audit['finding_counts'].values())
