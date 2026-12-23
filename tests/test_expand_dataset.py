import json
from copy import deepcopy

import pytest

from src.expand_dataset import (
    EXPECTED_VARIANTS,
    normalize_text,
    validate_allocation,
    expand_intents,
    dataset_statistics,
    write_validated_dataset,
    publish_file,
)


@pytest.fixture
def allocation():
    return [
        {
            "intent_id": "INT006",
            "task": "chat",
            "split": "train",
        },
        {
            "intent_id": "INT007",
            "task": "chat",
            "split": "val",
        },
    ]


@pytest.fixture
def intent():
    texts = {
        "en_english": "How are you?",
        "te_native": "మీరు ఎలా ఉన్నారు?",
        "te_romanized": "Meeru ela unnaru?",
        "te_codemixed": "Meeru okay na?",
        "ta_native": "நீங்கள் எப்படி இருக்கிறீர்கள்?",
        "ta_romanized": "Neengal eppadi irukkireergal?",
        "ta_codemixed": "Neenga okay ah?",
        "hi_native": "आप कैसे हैं?",
        "hi_romanized": "Aap kaise hain?",
        "hi_codemixed": "Aap okay hain?",
    }

    return {
        "intent_id": "INT006",
        "task": "chat",
        "difficulty": "easy",
        "variants": {
            key: {
                "text": text,
                "reference": None,
                "reference_type": "none",
            }
            for key, text in texts.items()
        },
    }


def test_expected_variant_matrix(intent):
    assert len(EXPECTED_VARIANTS) == 10
    assert set(intent["variants"]) == EXPECTED_VARIANTS
    assert "en_english" in EXPECTED_VARIANTS


def test_valid_intent(intent, allocation):
    records = expand_intents([intent], allocation)

    assert len(records) == 10
    assert len({r["prompt_id"] for r in records}) == 10


def test_incomplete_variant_matrix(intent, allocation):
    del intent["variants"]["te_native"]

    with pytest.raises(ValueError, match="variant matrix"):
        expand_intents([intent], allocation)


def test_unexpected_variant(intent, allocation):
    intent["variants"]["fr_native"] = {
        "text": "Bonjour",
        "reference": None,
        "reference_type": "none",
    }

    with pytest.raises(ValueError, match="variant matrix"):
        expand_intents([intent], allocation)


def test_duplicate_intent(intent, allocation):
    with pytest.raises(ValueError, match="Duplicate intent"):
        expand_intents([intent, deepcopy(intent)], allocation)


def test_duplicate_allocation(allocation):
    allocation.append(deepcopy(allocation[0]))

    with pytest.raises(ValueError, match="Duplicate allocation"):
        validate_allocation(allocation)


def test_unallocated_intent(intent, allocation):
    intent["intent_id"] = "INT999"

    with pytest.raises(ValueError, match="Unallocated intent"):
        expand_intents([intent], allocation)


def test_task_mismatch(intent, allocation):
    intent["task"] = "math"

    with pytest.raises(ValueError, match="Task mismatch"):
        expand_intents([intent], allocation)


def test_missing_variant_field(intent, allocation):
    del intent["variants"]["en_english"]["text"]

    with pytest.raises(ValueError, match="Missing fields"):
        expand_intents([intent], allocation)


def test_missing_intent_field(intent, allocation):
    del intent["difficulty"]

    with pytest.raises(ValueError, match="Missing fields"):
        expand_intents([intent], allocation)


def test_pilot_intent_collision(intent, allocation):
    intent["intent_id"] = "INT001"

    with pytest.raises(ValueError, match="Pilot intent collision"):
        expand_intents([intent], allocation)


def test_pilot_allocation_collision(allocation):
    allocation[0]["intent_id"] = "INT001"

    with pytest.raises(ValueError, match="Pilot intent collision"):
        validate_allocation(allocation)


def test_invalid_split(allocation):
    allocation[0]["split"] = "validation"

    with pytest.raises(ValueError, match="Invalid split"):
        validate_allocation(allocation)


def test_unicode_normalization():
    assert normalize_text("e\u0301") == normalize_text("\u00e9")


def test_zero_width_normalization():
    assert normalize_text("hel\u200blo") == "hello"
    assert normalize_text("\ufeffhello") == "hello"
    assert normalize_text("hel\u2060lo") == "hello"


def test_case_normalization():
    assert normalize_text("  HELLO  ") == "hello"


def test_joiners_preserved():
    assert "\u200d" in normalize_text("a\u200db")
    assert "\u200c" in normalize_text("a\u200cb")


def test_duplicate_prompt_text(intent, allocation):
    second = deepcopy(intent)
    second["intent_id"] = "INT007"

    with pytest.raises(ValueError, match="Duplicate prompt text"):
        expand_intents([intent, second], allocation)


def test_normalized_duplicate_prompt(intent, allocation):
    second = deepcopy(intent)
    second["intent_id"] = "INT007"

    second["variants"]["en_english"]["text"] = (
        "  HOW ARE YOU?\u200b  "
    )

    with pytest.raises(ValueError, match="Duplicate prompt text"):
        expand_intents([intent, second], allocation)


def test_split_consistency(intent, allocation):
    records = expand_intents([intent], allocation)

    assert {r["split"] for r in records} == {"train"}


def test_source_prompt_linkage(intent, allocation):
    records = expand_intents([intent], allocation)

    for record in records:
        if record["language"] == "en":
            assert record["source_prompt_id"] is None
        else:
            assert (
                record["source_prompt_id"]
                == "INT006_en_english"
            )


def test_machine_provenance(intent, allocation):
    records = expand_intents([intent], allocation)

    assert all(
        r["provenance"] == "machine"
        for r in records
    )

    assert all(
        r["review_status"] == "unreviewed"
        for r in records
    )


def test_partial_dataset_allowed(intent, allocation):
    records = expand_intents(
        [intent],
        allocation,
        require_complete=False,
    )

    assert len(records) == 10


def test_incomplete_required_dataset(intent, allocation):
    with pytest.raises(ValueError, match="Incomplete intent"):
        expand_intents(
            [intent],
            allocation,
            require_complete=True,
        )


def test_complete_dataset(intent, allocation):
    second = deepcopy(intent)
    second["intent_id"] = "INT007"

    for variant in second["variants"].values():
        variant["text"] += "?"

    records = expand_intents(
        [intent, second],
        allocation,
        require_complete=True,
    )

    assert len(records) == 20

    assert {r["split"] for r in records} == {
        "train",
        "val",
    }


def test_empty_intents(allocation):
    with pytest.raises(ValueError, match="No prompt records"):
        expand_intents([], allocation)


def test_empty_allocation():
    with pytest.raises(ValueError, match="Allocation is empty"):
        validate_allocation([])


def test_missing_translation_target(intent, allocation):
    intent["task"] = "translate"
    allocation[0]["task"] = "translate"

    with pytest.raises(ValueError, match="Invalid translation target"):
        expand_intents([intent], allocation)


def test_invalid_translation_target(intent, allocation):
    intent["task"] = "translate"
    allocation[0]["task"] = "translate"

    intent["target_language"] = "invalid"

    with pytest.raises(ValueError, match="Invalid translation target"):
        expand_intents([intent], allocation)


def test_translation_target_mismatch(intent, allocation):
    intent["task"] = "translate"
    allocation[0]["task"] = "translate"

    intent["target_language"] = "hi"

    for variant in intent["variants"].values():
        variant["target_language"] = "hi"

    intent["variants"]["te_native"]["target_language"] = "ta"

    with pytest.raises(ValueError, match="Translation target mismatch"):
        expand_intents([intent], allocation)


def test_missing_variant_translation_target(intent, allocation):
    intent["task"] = "translate"
    allocation[0]["task"] = "translate"

    intent["target_language"] = "hi"

    with pytest.raises(ValueError, match="Translation target mismatch"):
        expand_intents([intent], allocation)


def test_dataset_statistics(intent, allocation):
    records = expand_intents([intent], allocation)
    stats = dataset_statistics(records)

    assert stats["prompts"] == 10
    assert stats["intents"] == 1

    assert stats["languages"] == {
        "en": 1,
        "te": 3,
        "ta": 3,
        "hi": 3,
    }

    assert stats["tasks"] == {"chat": 10}
    assert stats["splits"] == {"train": 10}
    assert stats["difficulties"] == {"easy": 10}

    assert stats["forms"] == {
        "english": 1,
        "native": 3,
        "romanized": 3,
        "codemixed": 3,
    }


def test_validated_dataset_write(intent, allocation, tmp_path):
    records = expand_intents([intent], allocation)

    output = tmp_path / "dataset.jsonl"

    count = write_validated_dataset(records, output)

    assert count == 10
    assert output.exists()

    saved = [
        json.loads(line)
        for line in output.read_text(
            encoding="utf-8"
        ).splitlines()
    ]

    assert saved == records
    assert not list(tmp_path.glob("*.tmp.jsonl"))


def test_existing_output_preserved(intent, allocation, tmp_path):
    records = expand_intents([intent], allocation)

    output = tmp_path / "dataset.jsonl"
    output.write_text("original content", encoding="utf-8")

    with pytest.raises(FileExistsError):
        write_validated_dataset(records, output)

    assert output.read_text(
        encoding="utf-8"
    ) == "original content"


def test_invalid_output_extension(intent, allocation, tmp_path):
    records = expand_intents([intent], allocation)

    output = tmp_path / "dataset.txt"

    with pytest.raises(ValueError, match="JSONL"):
        write_validated_dataset(records, output)

    assert not output.exists()


def test_invalid_dataset_not_published(
    intent,
    allocation,
    tmp_path,
):
    records = expand_intents([intent], allocation)

    records[0]["text"] = ""

    output = tmp_path / "invalid.jsonl"

    with pytest.raises(ValueError):
        write_validated_dataset(records, output)

    assert not output.exists()
    assert not list(tmp_path.glob("*.tmp.jsonl"))


def test_incomplete_matrix_not_published(
    intent,
    allocation,
    tmp_path,
):
    records = expand_intents([intent], allocation)

    records.pop()

    output = tmp_path / "incomplete.jsonl"

    with pytest.raises(ValueError):
        write_validated_dataset(records, output)

    assert not output.exists()
    assert not list(tmp_path.glob("*.tmp.jsonl"))


def test_safe_publish_no_overwrite(tmp_path):
    temporary = tmp_path / "temporary.jsonl"
    output = tmp_path / "output.jsonl"

    temporary.write_text("new content", encoding="utf-8")
    output.write_text("old content", encoding="utf-8")

    with pytest.raises(FileExistsError):
        publish_file(temporary, output)

    assert output.read_text(
        encoding="utf-8"
    ) == "old content"


def test_publish_failure_cleanup(
    intent,
    allocation,
    tmp_path,
    monkeypatch,
):
    records = expand_intents([intent], allocation)

    output = tmp_path / "dataset.jsonl"

    def fail_link(*args, **kwargs):
        raise OSError("Hard links unavailable")

    monkeypatch.setattr(
        "src.expand_dataset.os.link",
        fail_link,
    )

    with pytest.raises(OSError, match="safely publish"):
        write_validated_dataset(records, output)

    assert not output.exists()
    assert not list(tmp_path.glob("*.tmp.jsonl"))


def test_real_allocation_configuration():
    from pathlib import Path

    config = json.loads(
        Path("configs/dataset_expansion.json").read_text(
            encoding="utf-8"
        )
    )

    allocation = json.loads(
        Path("data/prompts/intent_allocation.json").read_text(
            encoding="utf-8"
        )
    )

    result = validate_allocation(allocation, config)

    assert len(result) == 60


def test_incorrect_allocation_size(allocation):
    config = {"target_intents": 60}

    with pytest.raises(ValueError, match="Incorrect allocation size"):
        validate_allocation(allocation, config)



@pytest.fixture
def translation_intent(intent, allocation):
    intent["task"] = "translate"
    allocation[0]["task"] = "translate"
    intent["target_language"] = "hi"

    instructions = {
        "en_english": "Translate into Hindi:",
        "te_native": "హిందీలోకి అనువదించండి:",
        "te_romanized": "Hindiloki anuvadinchandi:",
        "te_codemixed": "Hindi loki translate cheyandi:",
        "ta_native": "இந்தியில் மொழிபெயர்க்கவும்:",
        "ta_romanized": "Hindiyil mozhypeyarkkavum:",
        "ta_codemixed": "Hindi la translate pannunga:",
        "hi_native": "हिंदी में अनुवाद करें:",
        "hi_romanized": "Hindi mein anuvaad karein:",
        "hi_codemixed": "Hindi mein translate karein:",
    }

    for key, variant in intent["variants"].items():
        instruction = instructions[key]
        source = "Knowledge is power."

        variant.update({
            "instruction": instruction,
            "source_text": source,
            "source_language": "en",
            "target_language": "hi",
            "text": instruction + "\n\n" + source,
            "reference": "ज्ञान ही शक्ति है।",
            "reference_type": "translation",
        })

    return intent


def test_valid_translation_expansion(
    translation_intent, allocation
):
    records = expand_intents(
        [translation_intent], allocation
    )

    assert len(records) == 10

    for row in records:
        assert row["schema_version"] == 2
        assert row["task"] == "translate"
        assert row["source_text"] == "Knowledge is power."
        assert row["source_language"] == "en"
        assert row["target_language"] == "hi"
        assert row["reference"] == "ज्ञान ही शक्ति है।"
        assert row["reference_type"] == "translation"
        assert row["text"] == (
            row["instruction"] + "\n\n" + row["source_text"]
        )


@pytest.mark.parametrize(
    "field",
    [
        "instruction",
        "source_text",
        "source_language",
        "target_language",
    ],
)
def test_translation_missing_metadata(
    translation_intent, allocation, field
):
    del translation_intent["variants"]["te_native"][field]

    with pytest.raises(ValueError):
        expand_intents([translation_intent], allocation)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_text", "Education is important."),
        ("source_language", "ta"),
        ("reference", "शिक्षा महत्वपूर्ण है।"),
    ],
)
def test_expansion_translation_consistency(
    translation_intent, allocation, field, value
):
    variant = translation_intent["variants"]["te_native"]
    variant[field] = value

    variant["text"] = (
        variant["instruction"] + "\n\n" + variant["source_text"]
    )

    with pytest.raises(ValueError, match=field):
        expand_intents([translation_intent], allocation)


def test_translation_dataset_publication(
    translation_intent, allocation, tmp_path
):
    records = expand_intents(
        [translation_intent], allocation
    )

    output = tmp_path / "translation.jsonl"

    assert write_validated_dataset(records, output) == 10
    assert output.exists()

    saved = [
        json.loads(line)
        for line in output.read_text(
            encoding="utf-8"
        ).splitlines()
    ]

    assert saved == records



def test_dataset_manifest_integration(
    intent, allocation, tmp_path
):
    import hashlib
    from src.expand_dataset import write_dataset_with_manifest

    records = expand_intents([intent], allocation)

    config = {
        "dataset_name": "synthetic_test_v2",
        "seed": 42,
        "target_intents": 60,
        "target_prompts": 600,
    }

    output = tmp_path / "dataset.jsonl"

    count, manifest_path = write_dataset_with_manifest(
        records, output, config
    )

    assert count == 10
    assert output.exists()
    assert manifest_path.exists()

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    assert manifest["schema_versions"] == [2]
    assert manifest["intent_count"] == 1
    assert manifest["prompt_count"] == 10
    assert manifest["split_seed"] == 42

    assert manifest["dataset_sha256"] == (
        hashlib.sha256(output.read_bytes()).hexdigest()
    )


def test_dataset_manifest_existing_file_protected(
    intent, allocation, tmp_path
):
    from src.expand_dataset import write_dataset_with_manifest

    records = expand_intents([intent], allocation)
    output = tmp_path / "dataset.jsonl"
    manifest_path = output.with_suffix(".manifest.json")

    manifest_path.write_text(
        "original manifest", encoding="utf-8"
    )

    with pytest.raises(FileExistsError):
        write_dataset_with_manifest(records, output, {})

    assert not output.exists()

    assert manifest_path.read_text(
        encoding="utf-8"
    ) == "original manifest"


def test_dataset_manifest_failure_rolls_back(
    intent, allocation, tmp_path, monkeypatch
):
    import src.expand_dataset as module

    records = expand_intents([intent], allocation)

    config = {
        "dataset_name": "synthetic_test_v2",
        "seed": 42,
        "target_intents": 60,
        "target_prompts": 600,
    }

    def fail_manifest(*args, **kwargs):
        raise OSError("Simulated manifest failure")

    monkeypatch.setattr(
        module, "write_manifest", fail_manifest
    )

    output = tmp_path / "dataset.jsonl"

    with pytest.raises(OSError):
        module.write_dataset_with_manifest(
            records, output, config
        )

    assert not output.exists()
    assert not output.with_suffix(".manifest.json").exists()
    assert list(tmp_path.iterdir()) == []



def test_cli_dataset_manifest_publication(
    intent, tmp_path
):
    import hashlib
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]

    allocation_path = (
        root / "data" / "prompts" / "intent_allocation.json"
    )

    config_path = (
        root / "configs" / "dataset_expansion.json"
    )

    allocation = json.loads(
        allocation_path.read_text(encoding="utf-8")
    )

    assigned = next(
        row for row in allocation
        if row["intent_id"] == intent["intent_id"]
    )

    assert assigned["task"] == intent["task"]

    input_path = tmp_path / "intents.json"

    input_path.write_text(
        json.dumps([intent], ensure_ascii=False),
        encoding="utf-8",
    )

    output = tmp_path / "dataset.jsonl"

    result = subprocess.run(
        [
            sys.executable,
            "-m", "src.expand_dataset",
            "--intents", str(input_path),
            "--allocation", str(allocation_path),
            "--config", str(config_path),
            "--output", str(output),
            "--generator-model", "synthetic-test-model",
            "--generator-version", "test-version",
            "--generation-date", "2026-01-01",
            "--generation-prompt-version", "test-v1",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    assert "Manifest published:" in result.stdout
    assert output.exists()

    manifest_path = output.with_suffix(".manifest.json")

    assert manifest_path.exists()

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    assert manifest["prompt_count"] == 10
    assert manifest["intent_count"] == 1
    assert manifest["schema_versions"] == [2]
    assert manifest["target_prompts"] == 600
    assert manifest["generator_model"] == "synthetic-test-model"
    assert manifest["generator_version"] == "test-version"
    assert manifest["generation_date"] == "2026-01-01"
    assert manifest["generation_prompt_version"] == "test-v1"

    assert manifest["dataset_sha256"] == (
        hashlib.sha256(output.read_bytes()).hexdigest()
    )
