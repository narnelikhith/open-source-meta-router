"""Verify the first full-expansion batch without claiming linguistic certification."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from src.audit_dataset import audit_records
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import validate

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data/prompts"
PARENT = PROMPTS / "multilingual_expanded_v5_candidate.jsonl"
BATCH = PROMPTS / "chat_expansion_candidate.jsonl"
INTENTS = ROOT / "data/intents"
ALLOCATION = PROMPTS / "intent_allocation_full.json"
CONFIG = ROOT / "configs/dataset_expansion_full.json"
AUDIT = ROOT / "data/reviews/chat_expansion_audit.json"
PARENT_SHA = "ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def generate(intents):
    return expand_intents(intents, read_json(ALLOCATION), config=read_json(CONFIG),
                          require_complete=False)


def test_chat_source_matches_allocated_briefs():
    intents = read_json(INTENTS / "expansion_chat.json")
    briefs = [row for row in read_json(INTENTS / "expansion_briefs.json")
              if row["task"] == "chat"]
    assert len(intents) == len(briefs) == 12
    assert [r["intent_id"] for r in intents] == [f"INT{i:03d}" for i in range(66, 78)]
    assert [{k: r[k] for k in ("intent_id", "task", "difficulty")} for r in intents] == [
        {k: r[k] for k in ("intent_id", "task", "difficulty")} for r in briefs
    ]


def test_chat_generation_reproducible_and_manifest_bound(tmp_path):
    records = generate(read_json(INTENTS / "expansion_chat.json"))
    out = tmp_path / "chat.jsonl"
    assert write_validated_dataset(records, out) == 120
    assert out.read_bytes() == BATCH.read_bytes()
    assert validate(BATCH, full_matrix=True) == (120, [])
    assert Counter(r["intent_id"] for r in records) == {
        f"INT{i:03d}": 10 for i in range(66, 78)}
    expected_counts = {
        "language_counts": {"en": 12, "te": 36, "ta": 36, "hi": 36},
        "form_counts": {"english": 12, "native": 36, "romanized": 36, "codemixed": 36},
        "task_counts": {"chat": 120},
        "split_counts": {"train": 60, "val": 10, "test": 50},
        "provenance_counts": {"machine": 120},
        "review_status_counts": {"unreviewed": 120},
    }
    manifest = read_json(BATCH.with_suffix(".manifest.json"))
    assert manifest["dataset_file"] == BATCH.name
    assert manifest["dataset_sha256"] == sha(BATCH.read_bytes())
    assert manifest["prompt_count"] == 120 and manifest["intent_count"] == 12
    assert manifest["target_prompts"] == 1500 and manifest["target_intents"] == 150
    for key, expected in expected_counts.items():
        assert manifest[key] == expected
    for field, expected in (
        ("language", expected_counts["language_counts"]),
        ("form", expected_counts["form_counts"]),
        ("task", expected_counts["task_counts"]),
        ("split", expected_counts["split_counts"]),
        ("provenance", expected_counts["provenance_counts"]),
        ("review_status", expected_counts["review_status_counts"]),
        ("difficulty", {"easy": 40, "medium": 40, "hard": 40}),
    ):
        assert Counter(r[field] for r in records) == expected
    assert all(r["reference"] is None and r["reference_type"] == "none" for r in records)


def test_chat_batch_preserves_parent_and_combines_cleanly(tmp_path):
    assert sha(PARENT.read_bytes()) == PARENT_SHA
    records = generate(read_json(INTENTS / "all_intents_v5_candidate.json")
                       + read_json(INTENTS / "expansion_chat.json"))
    out = tmp_path / "combined.jsonl"
    assert write_validated_dataset(records, out) == 720
    assert out.read_bytes() == PARENT.read_bytes() + BATCH.read_bytes()
    assert validate(out, full_matrix=True) == (720, [])
    assert Counter(r["split"] for r in records) == {"train": 480, "val": 100, "test": 140}
    assert len({r["prompt_id"] for r in records}) == 720
    report = audit_records(records)
    report.update(
        dataset_file="V5 + chat_expansion_candidate.jsonl (concatenation)",
        dataset_sha256=sha(out.read_bytes()),
        parent_dataset_sha256=PARENT_SHA,
        batch_dataset_sha256=sha(BATCH.read_bytes()),
    )
    assert report == read_json(AUDIT)
    assert report["cross_split_pairs"] == 129200
    assert all(value == 0 for value in report["finding_counts"].values())


def test_numeric_constraints_retained_in_selected_chat_prompts():
    # These three prompts deliberately retain Arabic digits in all forms.
    # A lexical assertion cannot establish the meaning of a translated constraint.
    expected = {
        "INT073": {"45"},
        "INT075": {"30"},
        "INT076": {"3", "5", "45", "10"},
    }
    for row in read_rows(BATCH):
        if row["intent_id"] in expected:
            assert set(re.findall(r"\d+", row["text"])) == expected[row["intent_id"]]
