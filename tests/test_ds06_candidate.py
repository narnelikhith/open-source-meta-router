"""Regression checks for the versioned DS06 linguistic correction candidate."""
import csv
import hashlib
import json
from pathlib import Path

import pytest

from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import validate


ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "data/prompts/multilingual_expanded_v2_candidate.jsonl"
V3 = ROOT / "data/prompts/multilingual_expanded_v3_candidate.jsonl"
SOURCE = ROOT / "data/intents/all_intents_v3_candidate.json"
CONFIG = ROOT / "configs/dataset_expansion_v3_candidate.json"
ALLOCATION = ROOT / "data/prompts/intent_allocation.json"
CORRECTIONS = ROOT / "data/reviews/ds06_v3_corrections.csv"
AUDIT = ROOT / "data/reviews/ds06_v3_candidate_audit.json"
V2_SHA = "229b2a32f60f06174b4a85c73ced382967b8828cf645497d14cb440980ec59e2"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_rows(path):
    return {
        row["prompt_id"]: row
        for line in path.read_text(encoding="utf-8").splitlines()
        if (row := json.loads(line))
    }


def dataset_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_candidate_preserves_ids_splits_provenance_and_logged_edits():
    assert dataset_hash(V2) == V2_SHA
    before, after = load_rows(V2), load_rows(V3)
    assert before.keys() == after.keys()
    assert len(after) == 600
    with CORRECTIONS.open(encoding="utf-8", newline=None) as stream:
        correction_rows = list(csv.DictReader(stream))
    corrections = {row["prompt_id"]: row for row in correction_rows}
    assert len(corrections) == len(correction_rows) == 68
    assert sum(before[pid] != after[pid] for pid in after) == 68
    assert sum(before[pid]["text"] != after[pid]["text"] for pid in after) == 56
    assert sum(before[pid]["reference"] != after[pid]["reference"] for pid in after) == 22
    for pid, record in after.items():
        original = before[pid]
        assert {k: v for k, v in original.items() if k not in ("text", "reference")} == {
            k: v for k, v in record.items() if k not in ("text", "reference")
        }
        assert record["provenance"] == "machine"
        assert record["review_status"] == "unreviewed"
        if pid in corrections:
            change = corrections[pid]
            assert original != record
            assert change["original_text"] == original["text"]
            assert change["corrected_text"] == record["text"]
            assert change["original_reference"] == (original["reference"] or "")
            assert change["corrected_reference"] == (record["reference"] or "")
            assert change["source_dataset_sha256"] == V2_SHA
            assert change["review_type"] == "ai_assisted"
            assert change["decision"] == "applied_to_candidate_pending_independent_validation"
        else:
            assert original == record


def test_candidate_rebuild_is_byte_identical(tmp_path):
    records = expand_intents(
        load_json(SOURCE), load_json(ALLOCATION), config=load_json(CONFIG),
        require_complete=True,
    )
    output = tmp_path / "rebuilt.jsonl"
    assert write_validated_dataset(records, output) == 600
    assert output.read_bytes() == V3.read_bytes()


def test_candidate_manifest_and_audit_are_bound_to_dataset():
    count, errors = validate(V3, full_matrix=True)
    assert count == 600
    assert not errors
    manifest = load_json(V3.with_suffix(".manifest.json"))
    audit = load_json(AUDIT)
    assert manifest["dataset_file"] == audit["dataset_file"] == V3.name
    assert manifest["dataset_sha256"] == audit["dataset_sha256"] == dataset_hash(V3)
    assert manifest["intent_count"] == audit["intent_count"] == 60
    assert manifest["split_counts"] == {"train": 420, "val": 90, "test": 90}
    assert audit["cross_split_pairs"] == 83700
    assert all(n == 0 for n in audit["finding_counts"].values())


def test_boolean_literals_and_merge_convention_across_all_forms():
    rows = load_rows(V3)
    for intent in ("INT056", "INT060", "INT063"):
        variants = [r for r in rows.values() if r["intent_id"] == intent]
        assert len(variants) == 10
        for row in variants:
            assert "True" in row["text"] and "False" in row["text"]
    merge_variants = [r for r in rows.values() if r["intent_id"] == "INT064"]
    assert len(merge_variants) == 10
    assert all("1" in r["text"] for r in merge_variants)
    assert len({r["reference"] for r in merge_variants}) == 1


@pytest.mark.parametrize(
    "intent,function,cases",
    [
        ("INT056", "is_even", [((-2,), True), ((3,), False), ((0,), True)]),
        ("INT057", "reverse_string", [(("a1 !",), "! 1a"), (("",), "")]),
        ("INT058", "find_max", [(([-8, -2, -7],), -2), (([5],), 5)]),
        ("INT059", "binary_search", [(([-2, 4, 9], 4), 1), (([-2, 4, 9], 8), -1), (([], 0), -1)]),
        ("INT060", "is_prime", [((-3,), False), ((0,), False), ((1,), False), ((2,), True), ((49,), False), ((97,), True)]),
        ("INT061", "char_frequency", [(("Aa A",), {"A": 2, "a": 1, " ": 1}), (("",), {})]),
        ("INT062", "remove_duplicates", [(([3, 1, 3, 2, 1],), [3, 1, 2]), (([],), [])]),
        ("INT063", "is_balanced", [(("([]{})",), True), (("([)]",), False), (("",), True), (("]",), False)]),
        ("INT064", "merge_intervals", [(([[3, 4], [1, 2]],), [[1, 2], [3, 4]]), (([[1, 2], [2, 5]],), [[1, 5]]), (([],), [])]),
        ("INT065", "longest_unique_substring", [(("abba",), 2), (("abcabcbb",), 3), (("",), 0), (("aaaa",), 1)]),
    ],
)
def test_existing_coding_references(intent, function, cases):
    # These are the repository's own reference fixtures, not arbitrary model output.
    record = load_rows(V3)[f"{intent}_en_english"]
    namespace = {}
    exec(compile(record["reference"], f"{intent}_reference", "exec"), namespace)
    for args, expected in cases:
        result = namespace[function](*args)
        assert type(result) is type(expected)
        assert result == expected
