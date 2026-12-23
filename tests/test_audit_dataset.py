
import json
from pathlib import Path

import pytest

from src.audit_dataset import audit_records


def record(
    number,
    text,
    split="train",
    language="en",
    form="english",
    intent_id=None,
):
    iid = intent_id or f"INT{number:03d}"

    return {
        "intent_id": iid,
        "prompt_id": f"{iid}_{language}_{form}",
        "text": text,
        "language": language,
        "form": form,
        "split": split,
    }


def test_exact_duplicate():
    rows = [
        record(901, "What is AI?"),
        record(902, "What is AI?", "test"),
    ]

    report = audit_records(rows)

    assert report["finding_counts"]["exact_duplicates"] == 1


@pytest.mark.parametrize(
    "first,second",
    [
        ("Hello", "hello"),
        ("Hello", "  Hello  "),
        ("Café", "Cafe\u0301"),
        ("Hello", "Hel\u200blo"),
        ("Hello", "Hel\ufefflo"),
        ("Hello", "Hel\u2060lo"),
    ],
)
def test_normalized_duplicate(first, second):
    rows = [
        record(901, first),
        record(902, second, "test"),
    ]

    report = audit_records(rows)

    assert report["finding_counts"]["normalized_duplicates"] == 1
    assert report["finding_counts"]["exact_duplicates"] == 0


def test_near_duplicate():
    rows = [
        record(
            901,
            "Explain the advantages of machine learning.",
        ),
        record(
            902,
            "Explain the advantage of machine learning.",
            "test",
        ),
    ]

    report = audit_records(rows)

    assert report["finding_counts"]["near_duplicates"] == 1
    assert report["near_duplicates"][0]["similarity"] >= 0.90


def test_unrelated_prompts():
    rows = [
        record(901, "Explain photosynthesis in plants."),
        record(902, "Calculate the area of a triangle.", "test"),
    ]

    report = audit_records(rows)

    assert sum(report["finding_counts"].values()) == 0


def test_same_split_excluded():
    rows = [
        record(901, "What is AI?"),
        record(902, "What is AI?"),
    ]

    report = audit_records(rows)

    assert report["cross_split_pairs"] == 0
    assert report["finding_counts"]["exact_duplicates"] == 0


def test_intent_overlap():
    rows = [
        record(901, "What is AI?"),
        record(
            901,
            "AI ante enti?",
            "test",
            language="te",
            form="romanized",
        ),
    ]

    report = audit_records(rows)

    assert report["finding_counts"]["intent_overlap"] == 1
    assert report["intent_overlap"][0]["intent_id"] == "INT901"
    assert report["intent_overlap"][0]["splits"] == [
        "test", "train"
    ]


def test_cross_form_exact_duplicate():
    rows = [
        record(
            901,
            "AI ante enti?",
            language="te",
            form="romanized",
        ),
        record(
            902,
            "AI ante enti?",
            "test",
            language="te",
            form="codemixed",
        ),
    ]

    report = audit_records(rows)

    assert report["finding_counts"]["exact_duplicates"] == 1


def test_cross_language_exact_duplicate():
    rows = [
        record(901, "Explain AI"),
        record(
            902,
            "Explain AI",
            "test",
            language="hi",
            form="codemixed",
        ),
    ]

    report = audit_records(rows)

    assert report["finding_counts"]["exact_duplicates"] == 1


def test_short_near_duplicates_excluded():
    rows = [
        record(901, "Hello world"),
        record(902, "Hello worlds", "test"),
    ]

    report = audit_records(rows)

    assert report["finding_counts"]["near_duplicates"] == 0


@pytest.mark.parametrize(
    "threshold",
    [0, -0.1, 1.1, float("nan")],
)
def test_invalid_threshold(threshold):
    with pytest.raises(ValueError):
        audit_records([], threshold)


def test_pilot_audit():
    path = (
        Path(__file__).resolve().parents[1]
        / "data" / "prompts" / "pilot.jsonl"
    )

    before = path.read_bytes()

    rows = [
        json.loads(line)
        for line in before.decode("utf-8").splitlines()
    ]

    report = audit_records(rows)

    assert report["prompt_count"] == 50
    assert report["intent_count"] == 5
    assert report["cross_split_pairs"] == 800
    assert sum(report["finding_counts"].values()) == 0
    assert path.read_bytes() == before



def test_empty_dataset_rejected():
    with pytest.raises(ValueError, match="empty dataset"):
        audit_records([])


def test_symmetric_similarity():
    rows = [
        record(
            901,
            "Explain the advantages of machine learning.",
        ),
        record(
            902,
            "Explain the advantage of machine learning.",
            "test",
        ),
    ]

    forward = audit_records(rows)
    backward = audit_records(list(reversed(rows)))

    assert len(forward["near_duplicates"]) == 1
    assert len(backward["near_duplicates"]) == 1

    assert (
        forward["near_duplicates"][0]["similarity"]
        == backward["near_duplicates"][0]["similarity"]
    )


def test_cli_audit_fingerprint():
    import hashlib
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    path = root / "data" / "prompts" / "pilot.jsonl"

    result = subprocess.run(
        [
            sys.executable,
            "-m", "src.audit_dataset",
            "--dataset", str(path),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )

    assert result.returncode == 0, result.stderr

    report = json.loads(result.stdout)

    assert report["dataset_file"] == "pilot.jsonl"
    assert report["dataset_sha256"] == (
        hashlib.sha256(path.read_bytes()).hexdigest()
    )


def test_cli_rejects_invalid_json(tmp_path):
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]

    path = tmp_path / "invalid.jsonl"
    path.write_text("invalid json\n", encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            "-m", "src.audit_dataset",
            "--dataset", str(path),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0
    assert not result.stdout.strip()



@pytest.mark.parametrize(
    "field",
    [
        "intent_id",
        "prompt_id",
        "text",
        "language",
        "form",
        "split",
    ],
)
def test_missing_required_field(field):
    row = record(901, "What is AI?")
    del row[field]

    with pytest.raises(ValueError, match=field):
        audit_records([row])


@pytest.mark.parametrize(
    "value",
    [None, 123, "", "   ", [], {}],
)
def test_invalid_text(value):
    row = record(901, "What is AI?")
    row["text"] = value

    with pytest.raises(ValueError, match="text"):
        audit_records([row])


def test_invalid_split():
    row = record(901, "What is AI?", "unknown")

    with pytest.raises(ValueError, match="split"):
        audit_records([row])


def test_non_object_record():
    with pytest.raises(ValueError, match="expected an object"):
        audit_records(["invalid record"])
