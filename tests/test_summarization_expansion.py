"""Verify original summarization candidates, reference form and parent integrity."""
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
INTENTS = ROOT / "data/intents"
BATCH = PROMPTS / "summarization_expansion_candidate.jsonl"
BASES = [PROMPTS / "multilingual_expanded_v5_candidate.jsonl",
         PROMPTS / "chat_expansion_candidate.jsonl",
         PROMPTS / "factual_expansion_candidate.jsonl"]
SOURCES = ["all_intents_v5_candidate.json", "expansion_chat.json",
           "expansion_factual.json", "expansion_summarization.json"]
BASE_HASHES = [
    "ea9a8160c3948656a25c3ae2bb42359faadf4fbb2af183ab02ba04fe4a89737e",
    "f6cc623dac747d3f1ad00e185d69902c71a37a2a22590c5cb1fa6754d2234b0f",
    "a1bded815f6aff46d98d383503de927732b0e184ae34e3fbdf73c89314b0d23c",
]
LENGTHS = {"easy": 1, "medium": 2, "hard": 3}
NUMERIC_FACTS = {"INT092": ["3"], "INT099": ["4"], "INT100": ["30"]}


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


def batch_rows():
    return generate(load(INTENTS / SOURCES[-1]))


def parts(row):
    instruction, sep, passage = row["text"].partition(": ")
    assert sep and instruction.strip() and passage.strip(), row["prompt_id"]
    return instruction, passage


def sentence_count(text):
    # The authored passages/references avoid abbreviations and decimal numbers.
    # Count explicit sentence-final periods/dandas, not semicolon clauses.
    return len(re.findall(r"[.।!?](?=\s|$)", text.strip()))


def test_summarization_intents_match_briefs():
    intents = load(INTENTS / SOURCES[-1])
    briefs = [row for row in load(INTENTS / "expansion_briefs.json")
              if row["task"] == "summarize"]
    assert len(intents) == len(briefs) == 12
    assert [r["intent_id"] for r in intents] == [f"INT{i:03d}" for i in range(90, 102)]
    fields = ("intent_id", "task", "difficulty")
    assert [{k: r[k] for k in fields} for r in intents] == [
        {k: r[k] for k in fields} for r in briefs
    ]


def test_summarization_batch_rebuild_and_manifest(tmp_path):
    rows = batch_rows()
    rebuilt = tmp_path / "summary.jsonl"
    assert write_validated_dataset(rows, rebuilt) == 120
    assert rebuilt.read_bytes() == BATCH.read_bytes()
    assert validate(BATCH, full_matrix=True) == (120, [])
    assert Counter(r["intent_id"] for r in rows) == {f"INT{i:03d}": 10 for i in range(90, 102)}
    manifest = load(BATCH.with_suffix(".manifest.json"))
    assert manifest["dataset_file"] == BATCH.name
    assert manifest["dataset_sha256"] == digest(BATCH)
    assert manifest["intent_count"] == 12 and manifest["prompt_count"] == 120
    assert manifest["target_intents"] == 150 and manifest["target_prompts"] == 1500
    for field, expected in (
        ("language", {"en": 12, "te": 36, "ta": 36, "hi": 36}),
        ("form", {"english": 12, "native": 36, "romanized": 36, "codemixed": 36}),
        ("task", {"summarize": 120}),
        ("split", {"train": 60, "val": 10, "test": 50}),
        ("provenance", {"machine": 120}),
        ("review_status", {"unreviewed": 120}),
    ):
        assert Counter(r[field] for r in rows) == expected
        assert manifest[f"{field}_counts"] == expected
    assert Counter(r["difficulty"] for r in rows) == {"easy": 40, "medium": 40, "hard": 40}


def test_reference_sentence_counts_and_compression():
    counts = Counter()
    for row in batch_rows():
        expected = LENGTHS[row["difficulty"]]
        instruction, passage = parts(row)
        ref = row["reference"]
        assert re.findall(r"\d+", instruction) == [str(expected)]
        assert row["reference_type"] == "short_answer"
        assert ref and ref.strip() == ref and ref[-1] in ".।!?"
        assert sentence_count(ref) == expected, row["prompt_id"]
        assert sentence_count(passage) > expected, row["prompt_id"]
        assert len(ref) < len(passage), row["prompt_id"]
        counts[expected] += 1
    assert counts == {1: 40, 2: 40, 3: 40}


def test_numeric_facts_and_three_part_passage_retained():
    # All authored numeric facts use Arabic digits, separate from the instruction.
    # This detects lost/changed literal constraints; it cannot prove entailment.
    for row in batch_rows():
        _, passage = parts(row)
        expected = NUMERIC_FACTS.get(row["intent_id"], [])
        assert re.findall(r"\d+", passage) == expected, row["prompt_id"]
        assert re.findall(r"\d+", row["reference"]) == expected, row["prompt_id"]
        if row["intent_id"] == "INT098":
            assert len(passage.split("\n\n")) == 3
            assert all(p.strip() for p in passage.split("\n\n"))


def test_summarization_combined_dataset_and_audit(tmp_path):
    assert [digest(p) for p in BASES] == BASE_HASHES
    rows = generate([row for source in SOURCES for row in load(INTENTS / source)])
    combined = tmp_path / "combined.jsonl"
    assert write_validated_dataset(rows, combined) == 960
    components = BASES + [BATCH]
    assert combined.read_bytes() == b"".join(p.read_bytes() for p in components)
    assert validate(combined, full_matrix=True) == (960, [])
    assert Counter(r["split"] for r in rows) == {"train": 600, "val": 120, "test": 240}
    assert Counter(r["task"] for r in rows)["summarize"] == 200
    assert len({r["prompt_id"] for r in rows}) == 960
    report = audit_records(rows)
    report.update(dataset_file="V5 + chat + factual + summarization (concatenation)",
                  dataset_sha256=digest(combined),
                  component_sha256={p.name: digest(p) for p in components})
    assert report == load(ROOT / "data/reviews/summarization_expansion_audit.json")
    assert report["cross_split_pairs"] == 244800
    assert all(v == 0 for v in report["finding_counts"].values())
