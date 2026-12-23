
import hashlib
import json
from pathlib import Path

import pytest

from src.dataset_manifest import build_manifest


PILOT = (
    Path(__file__).resolve().parents[1]
    / "data" / "prompts" / "pilot.jsonl"
)

CONFIG = {
    "dataset_name": "pilot_v1",
    "seed": None,
    "target_intents": 5,
    "target_prompts": 50,
}


def test_manifest_record_counts():
    m = build_manifest(PILOT, CONFIG)

    assert m["intent_count"] == 5
    assert m["prompt_count"] == 50
    assert m["schema_versions"] == [1]


def test_manifest_language_counts():
    m = build_manifest(PILOT, CONFIG)

    assert m["language_counts"] == {
        "en": 5,
        "te": 15,
        "ta": 15,
        "hi": 15,
    }


def test_manifest_split_counts():
    m = build_manifest(PILOT, CONFIG)

    assert m["split_counts"] == {
        "train": 20,
        "val": 10,
        "test": 20,
    }


def test_manifest_sha256():
    m = build_manifest(PILOT, CONFIG)

    expected = hashlib.sha256(
        PILOT.read_bytes()
    ).hexdigest()

    assert m["dataset_sha256"] == expected


def test_manifest_unknown_generator_metadata():
    m = build_manifest(PILOT, CONFIG)

    for field in (
        "generator_model",
        "generator_version",
        "generation_date",
        "generation_prompt_version",
    ):
        assert m[field] is None


def test_manifest_explicit_generator_metadata():
    m = build_manifest(
        PILOT,
        CONFIG,
        generator_model="synthetic-test-model",
        generator_version="test-version",
        generation_date="2026-01-01",
        generation_prompt_version="test-v1",
    )

    assert m["generator_model"] == "synthetic-test-model"
    assert m["generator_version"] == "test-version"
    assert m["generation_date"] == "2026-01-01"
    assert m["generation_prompt_version"] == "test-v1"


def test_manifest_review_status():
    m = build_manifest(PILOT, CONFIG)

    assert m["provenance_counts"] == {
        "machine": 50
    }

    assert m["review_status_counts"] == {
        "unreviewed": 50
    }


def test_manifest_rejects_invalid_dataset(tmp_path):
    path = tmp_path / "invalid.jsonl"
    path.write_text("invalid json\n", encoding="utf-8")

    with pytest.raises(ValueError):
        build_manifest(path, CONFIG)


def test_manifest_rejects_empty_dataset(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")

    with pytest.raises(ValueError):
        build_manifest(path, CONFIG)


def test_manifest_does_not_modify_dataset():
    before = PILOT.read_bytes()

    build_manifest(PILOT, CONFIG)

    assert PILOT.read_bytes() == before


def test_manifest_json_serializable():
    m = build_manifest(PILOT, CONFIG)

    assert json.loads(json.dumps(m)) == m


def test_manifest_actual_and_target_counts():
    config = dict(
        CONFIG,
        target_intents=60,
        target_prompts=600,
    )

    m = build_manifest(PILOT, config)

    assert m["intent_count"] == 5
    assert m["prompt_count"] == 50
    assert m["target_intents"] == 60
    assert m["target_prompts"] == 600



from src.dataset_manifest import write_manifest


def test_write_manifest_success(tmp_path):
    manifest = build_manifest(PILOT, CONFIG)
    output = tmp_path / "pilot.manifest.json"

    result = write_manifest(manifest, output)

    assert result == output
    assert output.exists()

    saved = json.loads(
        output.read_text(encoding="utf-8")
    )

    assert saved == manifest


def test_write_manifest_prevents_overwrite(tmp_path):
    output = tmp_path / "pilot.manifest.json"
    output.write_text("original", encoding="utf-8")

    with pytest.raises(FileExistsError):
        write_manifest({"new": True}, output)

    assert output.read_text(
        encoding="utf-8"
    ) == "original"


def test_write_manifest_rejects_invalid_suffix(tmp_path):
    output = tmp_path / "manifest.txt"

    with pytest.raises(ValueError):
        write_manifest({"version": 1}, output)

    assert not output.exists()


def test_write_manifest_serialization_failure(tmp_path):
    output = tmp_path / "manifest.json"

    with pytest.raises(ValueError):
        write_manifest({"invalid": float("nan")}, output)

    assert not output.exists()
    assert list(tmp_path.iterdir()) == []


def test_write_manifest_publication_failure(
    tmp_path, monkeypatch
):
    import os

    def fail_link(*args, **kwargs):
        raise OSError("Simulated publication failure")

    monkeypatch.setattr(os, "link", fail_link)

    output = tmp_path / "manifest.json"

    with pytest.raises(OSError):
        write_manifest({"version": 1}, output)

    assert not output.exists()
    assert list(tmp_path.iterdir()) == []
