"""Regression tests for deterministic and lossless candidate consolidation."""
import copy
import json
from pathlib import Path
import shutil

import pytest

from src.consolidate_dataset import (
    ALLOCATION, AUDIT, CONFIG, INVENTORY, NAME, ROOT, assemble, build_audit,
    canonical_digest, check_audit, counts, digest, json_bytes, main, materialize,
    parse, read_json, verify_groups,
)
from src.validate_data import validate

EXPECTED_SHA = "6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406"
DATASET = ROOT / "data/prompts" / (NAME + ".jsonl")
MANIFEST = DATASET.with_suffix(".manifest.json")


@pytest.fixture(scope="module")
def assembled():
    return assemble()


@pytest.fixture
def input_copy(tmp_path):
    inventory = read_json(ROOT / INVENTORY)
    files = [INVENTORY, CONFIG, ALLOCATION]
    for part in inventory["components"]:
        files += [part["dataset"], part["intent_source"],
                  str(Path(part["dataset"]).with_suffix(".manifest.json"))]
    for name in files:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    return tmp_path, inventory


def test_lossless_rebuild(assembled):
    raw, manifest, rows = assembled
    assert raw == DATASET.read_bytes() == b"".join(
        (ROOT / part["dataset"]).read_bytes() for part in manifest["components"])
    assert digest(raw) == EXPECTED_SHA == manifest["dataset_sha256"]
    assert json_bytes(manifest) == MANIFEST.read_bytes()
    assert validate(DATASET, full_matrix=True) == (1500, [])
    assert len(rows) == len({r["prompt_id"] for r in rows}) == 1500
    assert {r["intent_id"] for r in rows} == {f"INT{i:03d}" for i in range(6, 156)}
    assert manifest["status"] == "candidate_unfrozen"
    assert manifest["final_quality_audit_complete"] is False
    assert manifest["independent_human_review_count"] == 0
    assert manifest["independent_human_verification"] is False
    assert manifest["schema_versions"] == [2]
    assert len(manifest["components"]) == 8


def test_distributions(assembled):
    _, manifest, rows = assembled
    expected = {
        "task": {"chat": 200, "factual": 200, "summarize": 200, "translate": 200,
                 "reasoning": 200, "math": 250, "coding": 250},
        "language": {"en": 150, "te": 450, "ta": 450, "hi": 450},
        "form": {"english": 150, "native": 450, "romanized": 450, "codemixed": 450},
        "difficulty": {"easy": 510, "medium": 530, "hard": 460},
        "split": {"train": 840, "val": 180, "test": 480},
        "reference_type": {"none": 200, "translation": 200, "exact": 270, "short_answer": 830},
        "provenance": {"machine": 1500},
        "review_status": {"unreviewed": 1500},
    }
    assert counts(rows) == expected
    for field, value in expected.items():
        assert manifest[field + "_counts"] == value
    for name, key in (("task_by_split_counts", "split"), ("task_by_difficulty_counts", "difficulty")):
        for task, values in manifest[name].items():
            for category, count in values.items():
                assert count == sum(r["task"] == task and r[key] == category for r in rows)
            assert sum(values.values()) == expected["task"][task]


def test_rebuild_cli_and_read_only_check(tmp_path):
    assert main(["--output-dir", str(tmp_path), "--check"]) == 1
    assert list(tmp_path.iterdir()) == []
    assert main(["--output-dir", str(tmp_path)]) == 0
    output = tmp_path / DATASET.name
    manifest = tmp_path / MANIFEST.name
    assert output.read_bytes() == DATASET.read_bytes()
    assert manifest.read_bytes() == MANIFEST.read_bytes()
    stamps = [p.stat().st_mtime_ns for p in (output, manifest)]
    assert main(["--output-dir", str(tmp_path)]) == 0
    assert main(["--output-dir", str(tmp_path), "--check"]) == 0
    assert stamps == [p.stat().st_mtime_ns for p in (output, manifest)]


@pytest.mark.parametrize("kind", ["missing", "dataset", "manifest", "intent_source",
                                  "allocation", "config", "repeated_component"])
def test_input_integrity(input_copy, kind):
    root, inventory = input_copy
    first = inventory["components"][0]
    if kind == "missing":
        (root / first["dataset"]).unlink()
        with pytest.raises(FileNotFoundError):
            assemble(root)
        return
    if kind == "dataset":
        path = root / first["dataset"]
        path.write_bytes(path.read_bytes() + b"\n")
    elif kind == "repeated_component":
        inventory["components"][1] = first
        (root / INVENTORY).write_bytes(json_bytes(inventory))
    else:
        path = root / {"manifest": str(Path(first["dataset"]).with_suffix(".manifest.json")),
                       "intent_source": first["intent_source"], "allocation": ALLOCATION,
                       "config": CONFIG}[kind]
        path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch|Repeated component"):
        assemble(root)


def test_json_hash_ignores_windows_formatting(input_copy):
    root, inventory = input_copy
    path = root / inventory["components"][0]["intent_source"]
    value = read_json(path)
    pin = canonical_digest(value)
    path.write_bytes(json.dumps(value, ensure_ascii=False, indent=4, sort_keys=True)
                     .replace("\n", "\r\n").encode("utf-8"))
    assert canonical_digest(read_json(path)) == pin
    assert assemble(root)[0] == DATASET.read_bytes()


@pytest.mark.parametrize("kind,match", [
    ("duplicate", "Duplicate prompt ID"), ("missing_intent", "Missing or unexpected intent"),
    ("missing_variant", "variant matrix"), ("split", "allocation split mismatch"),
    ("task", "allocation task mismatch"), ("difficulty", "inconsistent difficulty"),
    ("provenance", "inconsistent provenance"), ("source", "incorrect English source link"),
    ("reference_type", "inconsistent reference_type"),
    ("math_reference", "conflicting references"), ("coding_reference", "conflicting references"),
    ("translation_reference", "conflicting references"),
    ("translation_payload", "conflicting translation source_text"),
])
def test_group_conflicts(assembled, kind, match):
    rows = copy.deepcopy(assembled[2])
    allocation = {r["intent_id"]: r for r in read_json(ROOT / ALLOCATION)}
    if kind == "duplicate":
        rows.append(rows[0])
    elif kind == "missing_intent":
        rows = [r for r in rows if r["intent_id"] != rows[0]["intent_id"]]
    elif kind == "missing_variant":
        rows.pop()
    elif kind in ("math_reference", "coding_reference", "translation_reference", "translation_payload"):
        task = "translate" if kind.startswith("translation") else kind.split("_")[0]
        row = next(r for r in rows if r["task"] == task)
        row["source_text" if kind == "translation_payload" else "reference"] = "changed"
    elif kind == "source":
        rows[1]["source_prompt_id"] = "INT155_en_english"
    else:
        field = kind
        choices = {"split": ("train", "test"), "task": ("chat", "math"),
                   "difficulty": ("easy", "hard"), "provenance": ("machine", "human"),
                   "reference_type": ("none", "exact")}
        rows[0][field] = next(v for v in choices[field] if v != rows[0][field])
    with pytest.raises(ValueError, match=match):
        verify_groups(rows, allocation)


def test_output_conflict_never_overwrites(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    b.write_bytes(b"old")
    with pytest.raises(ValueError, match="Existing output differs"):
        materialize({a: b"new", b: b"new"})
    assert not a.exists() and b.read_bytes() == b"old"


def test_duplicate_json_keys_rejected():
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        parse('{"split":"train","split":"test"}')


def test_versioned_audit(assembled):
    _, manifest, rows = assembled
    report = build_audit(rows, manifest)
    assert report == read_json(ROOT / AUDIT)
    check_audit(report)
    assert report["cross_split_pairs"] == 640800
    translation = report["translation_content_audit"]
    assert (translation["translation_intent_count"], translation["payload_count"],
            translation["cross_split_pairs"]) == (20, 40, 432)
    report["finding_counts"]["near_duplicates"] = 1
    with pytest.raises(ValueError, match="leakage findings"):
        check_audit(report)
