
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.validate_data import PromptRecord


PILOT = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "prompts"
    / "pilot.jsonl"
)

CANONICAL_SHA256 = (
    "d8577045ef97f5bbfbc00fba6f6432d41"
    "cb3a5acfeb67ab50f8d3e8015e05548"
)


def sample_new_record():
    row = json.loads(
        PILOT.read_text(encoding="utf-8").splitlines()[0]
    )

    row.update(
        intent_id="INT006",
        prompt_id="INT006_en_english",
        language="en",
        form="english",
        task="chat",
        difficulty="easy",
        text="How are you?",
        reference=None,
        reference_type="none",
        source_prompt_id=None,
        provenance="machine",
        review_status="unreviewed",
        split="train",
    )

    return row


def test_pilot_canonical_hash():
    content = PILOT.read_bytes().replace(b"\r\n", b"\n")

    actual = hashlib.sha256(content).hexdigest()

    assert actual == CANONICAL_SHA256


def test_legacy_pilot_records_remain_valid():
    for line in PILOT.read_text(
        encoding="utf-8"
    ).splitlines():
        PromptRecord(**json.loads(line))


def test_new_record_requires_schema_version():
    row = sample_new_record()

    with pytest.raises(
        ValidationError,
        match="schema_version",
    ):
        PromptRecord(**row)


def test_version_two_record_is_accepted():
    row = sample_new_record()
    row["schema_version"] = 2

    record = PromptRecord(**row)

    assert record.schema_version == 2

@pytest.mark.parametrize(
    "version",
    [1, 0, -1, 3, 999, "2", 2.0, True, False, None],
)
def test_new_record_rejects_invalid_schema_version(version):
    row = sample_new_record()
    row["schema_version"] = version

    with pytest.raises(
        ValidationError,
        match="schema_version",
    ):
        PromptRecord(**row)


def test_new_record_cannot_use_legacy_version():
    row = sample_new_record()
    row["schema_version"] = 1

    with pytest.raises(
        ValidationError,
        match="schema_version",
    ):
        PromptRecord(**row)


def test_unknown_fields_still_rejected():
    row = sample_new_record()
    row["schema_version"] = 2
    row["unexpected_field"] = "invalid"

    with pytest.raises(
        ValidationError,
        match="unexpected_field",
    ):
        PromptRecord(**row)


def test_pilot_record_cannot_use_unsupported_version():
    row = json.loads(
        PILOT.read_text(encoding="utf-8").splitlines()[0]
    )

    row["schema_version"] = 999

    with pytest.raises(
        ValidationError,
        match="schema_version",
    ):
        PromptRecord(**row)

def sample_translation_record():
    row = sample_new_record()

    instruction = "Translate the following into Hindi:"
    source_text = "Knowledge is power."

    row.update(
        schema_version=2,
        task="translate",
        instruction=instruction,
        source_text=source_text,
        source_language="en",
        target_language="hi",
        text=instruction + "\n\n" + source_text,
        reference="ज्ञान ही शक्ति है।",
        reference_type="translation",
    )

    return row


def test_structured_translation_is_accepted():
    row = sample_translation_record()

    record = PromptRecord(**row)

    assert record.source_language == "en"
    assert record.target_language == "hi"
    assert record.source_text == "Knowledge is power."


@pytest.mark.parametrize(
    "field",
    [
        "instruction",
        "source_text",
        "source_language",
        "target_language",
    ],
)
def test_translation_requires_metadata(field):
    row = sample_translation_record()
    del row[field]

    with pytest.raises(ValidationError, match=field):
        PromptRecord(**row)


@pytest.mark.parametrize(
    "field",
    ["instruction", "source_text"],
)
def test_translation_rejects_blank_metadata(field):
    row = sample_translation_record()
    row[field] = "   "

    with pytest.raises(ValidationError, match=field):
        PromptRecord(**row)


@pytest.mark.parametrize(
    "field",
    ["source_language", "target_language"],
)
def test_translation_rejects_unsupported_language(field):
    row = sample_translation_record()
    row[field] = "invalid"

    with pytest.raises(ValidationError, match=field):
        PromptRecord(**row)


def test_translation_rejects_inconsistent_text():
    row = sample_translation_record()
    row["text"] = "An unrelated prompt."

    with pytest.raises(ValidationError, match="text"):
        PromptRecord(**row)


def test_translation_requires_translation_reference():
    row = sample_translation_record()
    row["reference_type"] = "short_answer"

    with pytest.raises(
        ValidationError,
        match="reference_type",
    ):
        PromptRecord(**row)


def test_nontranslation_rejects_translation_metadata():
    row = sample_translation_record()
    row["task"] = "chat"
    row["reference"] = None
    row["reference_type"] = "none"

    with pytest.raises(ValidationError):
        PromptRecord(**row)


def test_native_instruction_allows_english_source():
    row = sample_translation_record()

    instruction = "దీనిని హిందీలోకి అనువదించండి:"
    source_text = (
        "Education helps people develop knowledge "
        "and improve their understanding of the world."
    )

    row.update(
        prompt_id="INT006_te_native",
        language="te",
        form="native",
        source_prompt_id="INT006_en_english",
        instruction=instruction,
        source_text=source_text,
        text=instruction + "\n\n" + source_text,
        reference=(
            "शिक्षा लोगों को ज्ञान विकसित करने और "
            "दुनिया के बारे में अपनी समझ सुधारने "
            "में मदद करती है।"
        ),
    )

    record = PromptRecord(**row)

    assert record.form == "native"
    assert record.source_language == "en"

def sample_translation_pair():
    english = sample_translation_record()

    telugu = english.copy()
    instruction = "దీనిని హిందీలోకి అనువదించండి:"

    telugu.update(
        prompt_id="INT006_te_native",
        language="te",
        form="native",
        source_prompt_id="INT006_en_english",
        instruction=instruction,
        text=instruction + "\n\n" + english["source_text"],
    )

    return [english, telugu]


def write_translation_pair(tmp_path, rows):
    path = tmp_path / "translation_pair.jsonl"

    content = "\n".join(
        json.dumps(row, ensure_ascii=False)
        for row in rows
    )

    path.write_text(
        content + "\n",
        encoding="utf-8",
    )

    return path


def test_consistent_translation_variants(tmp_path):
    from src.validate_data import validate

    rows = sample_translation_pair()
    path = write_translation_pair(tmp_path, rows)

    count, errors = validate(path)

    assert count == 2
    assert errors == []


@pytest.mark.parametrize(
    "field,new_value",
    [
        ("source_text", "Education is important."),
        ("source_language", "ta"),
        ("target_language", "te"),
        ("reference", "शिक्षा महत्वपूर्ण है।"),
    ],
)
def test_translation_variant_consistency(
    tmp_path,
    field,
    new_value,
):
    from src.validate_data import validate

    rows = sample_translation_pair()
    rows[1][field] = new_value

    rows[1]["text"] = (
        rows[1]["instruction"]
        + "\n\n"
        + rows[1]["source_text"]
    )

    path = write_translation_pair(tmp_path, rows)

    count, errors = validate(path)

    assert count == 2
    assert errors

    assert any(
        field in str(error)
        and "INT006" in str(error)
        for error in errors
    )



def test_modified_legacy_record_rejected():
    row = json.loads(
        PILOT.read_text(encoding="utf-8").splitlines()[0]
    )

    row["text"] = "This is a modified legacy prompt."

    with pytest.raises(ValidationError, match="legacy"):
        PromptRecord(**row)


def test_new_record_cannot_use_legacy_id():
    row = sample_new_record()
    row["intent_id"] = "INT001"
    row["prompt_id"] = "INT001_en_english"

    with pytest.raises(ValidationError, match="legacy"):
        PromptRecord(**row)


def test_legacy_record_with_added_metadata_rejected():
    row = json.loads(
        PILOT.read_text(encoding="utf-8").splitlines()[0]
    )

    row["instruction"] = None

    with pytest.raises(ValidationError, match="legacy"):
        PromptRecord(**row)



@pytest.mark.parametrize("number", range(1, 6))
def test_v2_cannot_reuse_reserved_pilot_intent(number):
    row = sample_new_record()
    iid = f"INT{number:03d}"

    row.update(
        schema_version=2,
        intent_id=iid,
        prompt_id=f"{iid}_en_english",
    )

    with pytest.raises(ValidationError, match="reserved"):
        PromptRecord(**row)
