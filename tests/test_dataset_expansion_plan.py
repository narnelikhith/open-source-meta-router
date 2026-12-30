"""Check the full allocation before authoring its multilingual prompts."""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path

from src.expand_dataset import expand_intents, validate_allocation, write_validated_dataset

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/prompts/intent_allocation.json"
FULL = ROOT / "data/prompts/intent_allocation_full.json"
BRIEFS = ROOT / "data/intents/expansion_briefs.json"
CONFIG = ROOT / "configs/dataset_expansion_full.json"
V5_INTENTS = ROOT / "data/intents/all_intents_v5_candidate.json"
V5_DATASET = ROOT / "data/prompts/multilingual_expanded_v5_candidate.jsonl"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_full_allocation_preserves_existing_assignments_and_quotas():
    base, full, config = load(BASE), load(FULL), load(CONFIG)
    validated = validate_allocation(full, config)
    assert len(base) == 60
    assert full[:60] == base
    assert set(validated) == {f"INT{i:03d}" for i in range(6, 156)}
    assert config["target_prompts"] == 1500
    assert config["variants_per_intent"] == 10
    assert Counter(r["split"] for r in full[60:]) == {"train": 42, "val": 9, "test": 39}
    assert Counter(r["split"] for r in full) == {"train": 84, "val": 18, "test": 48}
    assert Counter(r["task"] for r in full) == {
        "chat": 20, "factual": 20, "summarize": 20, "translate": 20,
        "reasoning": 20, "math": 25, "coding": 25,
    }


def test_briefs_cover_every_new_intent_with_balanced_tasks_and_difficulty():
    allocation = {r["intent_id"]: r for r in load(FULL)[60:]}
    briefs = load(BRIEFS)
    assert len(briefs) == 90
    assert set(allocation) == {r["intent_id"] for r in briefs}
    assert len({r["topic"].casefold().strip() for r in briefs}) == 90
    for row in briefs:
        assert row["task"] == allocation[row["intent_id"]]["task"]
        assert row["brief"].strip()
        assert row["difficulty"] in {"easy", "medium", "hard"}
    for task in load(CONFIG)["task_intents"]:
        count = 5 if task in {"math", "coding"} else 4
        assert Counter(r["difficulty"] for r in briefs if r["task"] == task) == {
            "easy": count, "medium": count, "hard": count}
        for split in ("train", "test"):
            assert {r["difficulty"] for r in briefs if r["task"] == task
                    and allocation[r["intent_id"]]["split"] == split} == {
                "easy", "medium", "hard"}
    directions = [(r["source_language"], r["target_language"])
                  for r in briefs if r["task"] == "translate"]
    assert len(directions) == 12
    assert set(directions) == set(permutations(["en", "te", "ta", "hi"], 2))


def test_full_plan_can_rebuild_existing_candidate_without_changes(tmp_path):
    # Existing intent groups remain a valid incomplete subset. The plan does
    # not imply that the additional 900 prompt records have been written.
    records = expand_intents(load(V5_INTENTS), load(FULL), config=load(CONFIG),
                             require_complete=False)
    out = tmp_path / "existing_subset.jsonl"
    assert write_validated_dataset(records, out) == 600
    assert out.read_bytes() == V5_DATASET.read_bytes()
