"""Verify the second expansion batch and its immutable parents."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from src.audit_dataset import audit_records
from src.expand_dataset import expand_intents, write_validated_dataset
from src.validate_data import validate

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data/prompts"
INTENTS = ROOT / "data/intents"
BATCH = PROMPTS / "factual_expansion_candidate.jsonl"
BASES = [PROMPTS / "multilingual_expanded_v5_candidate.jsonl",
         PROMPTS / "chat_expansion_candidate.jsonl"]
BASE_HASHES = [
    "ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e",
    "f6cc623dac747d3f1ad00e185d69902c71a37a2a22590c5cb1fa6754d2234b0f",
]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate(intents):
    return expand_intents(
        intents, load(PROMPTS / "intent_allocation_full.json"),
        config=load(ROOT / "configs/dataset_expansion_full.json"),
        require_complete=False,
    )


def test_factual_intents_match_briefs():
    intents = load(INTENTS / "expansion_factual.json")
    briefs = [r for r in load(INTENTS / "expansion_briefs.json") if r["task"] == "factual"]
    assert len(intents) == len(briefs) == 12
    assert [r["intent_id"] for r in intents] == [f"INT{i:03d}" for i in range(78, 90)]
    assert [{k: r[k] for k in ("intent_id", "task", "difficulty")} for r in intents] == [
        {k: r[k] for k in ("intent_id", "task", "difficulty")} for r in briefs
    ]


def test_factual_batch_rebuild_and_manifest(tmp_path):
    rows = generate(load(INTENTS / "expansion_factual.json"))
    rebuilt = tmp_path / "factual.jsonl"
    assert write_validated_dataset(rows, rebuilt) == 120
    assert rebuilt.read_bytes() == BATCH.read_bytes()
    assert validate(BATCH, full_matrix=True) == (120, [])
    assert Counter(r["intent_id"] for r in rows) == {f"INT{i:03d}": 10 for i in range(78, 90)}
    manifest = load(BATCH.with_suffix(".manifest.json"))
    assert manifest["dataset_file"] == BATCH.name
    assert manifest["dataset_sha256"] == digest(BATCH)
    assert manifest["intent_count"] == 12 and manifest["prompt_count"] == 120
    assert manifest["target_intents"] == 150 and manifest["target_prompts"] == 1500
    for field, expected in (
        ("language", {"en": 12, "te": 36, "ta": 36, "hi": 36}),
        ("form", {"english": 12, "native": 36, "romanized": 36, "codemixed": 36}),
        ("task", {"factual": 120}),
        ("split", {"train": 60, "val": 10, "test": 50}),
        ("provenance", {"machine": 120}),
        ("review_status", {"unreviewed": 120}),
    ):
        assert Counter(r[field] for r in rows) == expected
        assert manifest[f"{field}_counts"] == expected
    assert Counter(r["difficulty"] for r in rows) == {"easy": 40, "medium": 40, "hard": 40}


def test_factual_references_present_and_literal_answers_preserved():
    rows = generate(load(INTENTS / "expansion_factual.json"))
    assert all(r["reference"] and r["reference"].strip() for r in rows)
    assert Counter(r["reference_type"] for r in rows) == {"short_answer": 110, "exact": 10}
    for row in rows:
        if row["intent_id"] == "INT079":
            assert row["reference"] == "0 °C"
        elif row["intent_id"] == "INT080":
            assert row["reference"] == ".pdf"


def test_factual_combined_dataset_and_audit(tmp_path):
    assert [digest(p) for p in BASES] == BASE_HASHES
    rows = generate(load(INTENTS / "all_intents_v5_candidate.json")
                    + load(INTENTS / "expansion_chat.json")
                    + load(INTENTS / "expansion_factual.json"))
    combined = tmp_path / "combined.jsonl"
    assert write_validated_dataset(rows, combined) == 840
    components = BASES + [BATCH]
    assert combined.read_bytes() == b"".join(p.read_bytes() for p in components)
    assert validate(combined, full_matrix=True) == (840, [])
    assert Counter(r["split"] for r in rows) == {"train": 540, "val": 110, "test": 190}
    assert len({r["prompt_id"] for r in rows}) == 840
    report = audit_records(rows)
    report.update(dataset_file="V5 + chat + factual (concatenation)",
                  dataset_sha256=digest(combined),
                  component_sha256={p.name: digest(p) for p in components})
    assert report == load(ROOT / "data/reviews/factual_expansion_audit.json")
    assert report["cross_split_pairs"] == 182900
    assert all(v == 0 for v in report["finding_counts"].values())
