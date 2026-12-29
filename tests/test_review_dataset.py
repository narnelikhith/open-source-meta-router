"""Regression gates for private, source-bound review workflows."""

import csv
import json
from pathlib import Path

import pytest

from src.review_dataset import (
    CRITERIA, export_review_sheet, import_annotations_from_csv,
    generate_coverage_report, load_dataset,
)


@pytest.fixture
def dataset(tmp_path):
    path = tmp_path / "candidate.jsonl"
    rows = [
        dict(prompt_id="INT001_en_english", intent_id="INT001", language="en", form="english",
             task="chat", difficulty="easy", text="Say hello.\n\nBe brief.", reference=None,
             schema_version=2, source_prompt_id=None),
        dict(prompt_id="INT001_te_native", intent_id="INT001", language="te", form="native",
             task="chat", difficulty="easy", text="నమస్కారం చెప్పండి.\n\nక్లుప్తంగా.", reference=None,
             schema_version=2, source_prompt_id="INT001_en_english"),
        dict(prompt_id="INT002_en_english", intent_id="INT002", language="en", form="english",
             task="factual", difficulty="medium", text="What is 2+2?", reference="4",
             schema_version=2, source_prompt_id=None),
        dict(prompt_id="INT002_hi_native", intent_id="INT002", language="hi", form="native",
             task="factual", difficulty="medium", text="2+2 कितना है?", reference="4",
             schema_version=2, source_prompt_id="INT002_en_english"),
    ]
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path


def read_sheet(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_sheet(path, rows, *, bom=False):
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def accept(row):
    row.update({k: "pass" for k in CRITERIA})
    if row["language"] == "en":
        row["semantic_equivalence"] = "not_applicable"
    if not row["reference"]:
        row["reference_correctness"] = "not_applicable"
    row["overall_assessment"] = "accept"
    return row


@pytest.fixture
def sheet(dataset, tmp_path):
    path = tmp_path / "sheet.csv"
    export_review_sheet(dataset, path)
    return path


def import_batch(sheet, output, reviewer="REV_001", review_type="human", **kwargs):
    return import_annotations_from_csv(sheet, reviewer, review_type, output, **kwargs)


def dump_annotations(path, annotations):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(a.model_dump_json() + "\n" for a in annotations), encoding="utf-8")


def report(dataset, tmp_path, directory):
    return generate_coverage_report(dataset, directory, tmp_path / "coverage.json", replace=True)


def test_filtered_export_retains_control(dataset, tmp_path):
    path = tmp_path / "te.csv"
    meta = export_review_sheet(dataset, path, "te")
    rows = read_sheet(path)
    assert len(rows) == meta["total_prompts"] == 1
    assert rows[0]["english_control"].replace("\r\n", "\n") == "Say hello.\n\nBe brief."
    assert meta["metadata_version"] == 2
    assert len(meta["row_scope_sha256"]) == 64


@pytest.mark.parametrize("language", ["en", "te", "hi", "ta"])
def test_v3_real_filtered_export(language, tmp_path):
    dataset = Path(__file__).resolve().parents[1] / "data/prompts/multilingual_expanded_v3_candidate.jsonl"
    path = tmp_path / "sheet.csv"
    meta = export_review_sheet(dataset, path, language)
    rows = read_sheet(path)
    assert meta["total_prompts"] == (60 if language == "en" else 180)
    assert all(r["language"] == language for r in rows)
    assert all(bool(r["english_control"]) == (language != "en") for r in rows)
    assert meta["dataset_fingerprint"] == "e501b658637b5b1011e8438346796de3ecad3c39d72b0e7e6cc4262bea2370eb"


@pytest.mark.parametrize("language", ["xx", "ta"])
def test_empty_or_invalid_filter(dataset, tmp_path, language):
    with pytest.raises(ValueError, match="filter"):
        export_review_sheet(dataset, tmp_path / "sheet.csv", language)


def test_export_no_overwrite(dataset, sheet):
    before = sheet.read_bytes()
    with pytest.raises(FileExistsError):
        export_review_sheet(dataset, sheet)
    assert before == sheet.read_bytes()


def test_bom_crlf_subset_and_binding(dataset, sheet, tmp_path):
    rows = read_sheet(sheet)
    write_sheet(sheet, [accept(rows[1])], bom=True)
    batch = import_batch(sheet, tmp_path / "result.jsonl")
    assert len(batch.annotations) == 1
    assert batch.annotations[0].source_row_fingerprint
    assert batch.annotations[0].english_control_id == "INT001_en_english"


@pytest.mark.parametrize("field", [
    "intent_id", "language", "form", "task", "difficulty", "english_control",
    "prompt_text", "reference",
])
def test_tampered_immutable_cell_rejected(sheet, tmp_path, field):
    rows = read_sheet(sheet)
    rows[-1][field] += " changed"
    write_sheet(sheet, [accept(rows[-1])])
    out = tmp_path / "result.jsonl"
    with pytest.raises(ValueError, match=f"Immutable {field} mismatch"):
        import_batch(sheet, out)
    assert not out.exists()


def test_scope_excludes_other_languages(dataset, tmp_path):
    filtered = tmp_path / "filtered.csv"
    full = tmp_path / "full.csv"
    export_review_sheet(dataset, filtered, "te")
    export_review_sheet(dataset, full)
    write_sheet(filtered, [accept(read_sheet(full)[0])])
    with pytest.raises(ValueError, match="out-of-scope"):
        import_batch(filtered, tmp_path / "result.jsonl")


def test_duplicate_prompt_and_unknown_prompt(sheet, tmp_path):
    row = accept(read_sheet(sheet)[0])
    write_sheet(sheet, [row, row])
    with pytest.raises(ValueError, match="Duplicate prompt_id"):
        import_batch(sheet, tmp_path / "result.jsonl")
    row["prompt_id"] = "unknown"
    write_sheet(sheet, [row])
    with pytest.raises(ValueError, match="Unknown"):
        import_batch(sheet, tmp_path / "result.jsonl")


def test_csv_shape_and_header(sheet, tmp_path):
    out = tmp_path / "result.jsonl"
    original = sheet.read_text(encoding="utf-8")
    sheet.write_text(original.replace('"notes"', '"issues"', 1), encoding="utf-8")
    with pytest.raises(ValueError, match="CSV columns"):
        import_batch(sheet, out)
    sheet.write_text(original + '"extra"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed CSV row"):
        import_batch(sheet, out)


def test_metadata_version_hash_and_scope(dataset, sheet, tmp_path):
    meta_path = sheet.with_suffix(".metadata.json")
    meta = json.loads(meta_path.read_text())
    out = tmp_path / "result.jsonl"
    meta_path.write_text(json.dumps({**meta, "row_scope_sha256": "0" * 64}))
    with pytest.raises(ValueError, match="row scope"):
        import_batch(sheet, out)
    meta_path.write_text(json.dumps(meta))
    dataset.write_bytes(dataset.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="fingerprint"):
        import_batch(sheet, out)


def test_moved_dataset_override(dataset, sheet, tmp_path):
    rows = read_sheet(sheet)
    write_sheet(sheet, [accept(rows[0])])
    moved = tmp_path / "moved" / dataset.name
    moved.parent.mkdir()
    dataset.rename(moved)
    assert len(import_batch(sheet, tmp_path / "result.jsonl", dataset_path=moved).annotations) == 1


@pytest.mark.parametrize("updates, message", [
    ({"grammar_quality": ""}, "requires pass or fail"),
    ({"grammar_quality": "fail"}, "accept requires"),
    ({"script_correctness": "not_applicable"}, "is applicable"),
    ({"semantic_equivalence": "pass"}, "must be not_applicable"),
    ({"suggested_text_correction": "new"}, "no corrections"),
    ({"overall_assessment": "accept_with_corrections"}, "changed value"),
    ({"overall_assessment": "reject"}, "failed criterion"),
    ({"overall_assessment": "", "notes": "review"}, "Missing overall"),
    ({"grammar_quality": "invalid"}, "grammar_quality"),
])
def test_incoherent_decisions(sheet, tmp_path, updates, message):
    row = accept(read_sheet(sheet)[0])
    row.update(updates)
    write_sheet(sheet, [row])
    with pytest.raises(ValueError, match=message):
        import_batch(sheet, tmp_path / "result.jsonl")


def test_correction_and_uncertain_are_supported(sheet, tmp_path):
    rows = read_sheet(sheet)
    accept(rows[0]).update(overall_assessment="accept_with_corrections", grammar_quality="fail",
                           suggested_text_correction="Say hello briefly.", issues="wording")
    rows[1].update(overall_assessment="uncertain", notes="Need another speaker")
    write_sheet(sheet, rows)
    batch = import_batch(sheet, tmp_path / "result.jsonl")
    assert [a.overall_assessment for a in batch.annotations] == ["accept_with_corrections", "uncertain"]


def test_blank_sheet_and_partial_failure_do_not_write(sheet, tmp_path):
    out = tmp_path / "result.jsonl"
    with pytest.raises(ValueError, match="No completed"):
        import_batch(sheet, out)
    rows = read_sheet(sheet)
    accept(rows[0])
    accept(rows[1])["prompt_text"] += " correction in wrong column"
    write_sheet(sheet, rows)
    out.write_text("existing batch")
    with pytest.raises(ValueError, match="Immutable"):
        import_batch(sheet, out, replace=True)
    assert out.read_text() == "existing batch"


def test_import_no_clobber_and_alias(sheet, tmp_path):
    rows = read_sheet(sheet)
    write_sheet(sheet, [accept(rows[0])])
    with pytest.raises(ValueError, match="must not overwrite"):
        import_batch(sheet, sheet, replace=True)
    out = tmp_path / "result.jsonl"
    import_batch(sheet, out)
    before = out.read_bytes()
    with pytest.raises(FileExistsError):
        import_batch(sheet, out)
    assert before == out.read_bytes()
    import_batch(sheet, out, replace=True)


def test_legacy_metadata_and_coverage(dataset, sheet, tmp_path):
    meta_path = sheet.with_suffix(".metadata.json")
    meta = json.loads(meta_path.read_text())
    del meta["metadata_version"]
    del meta["row_scope_sha256"]
    meta_path.write_text(json.dumps(meta))
    write_sheet(sheet, [accept(read_sheet(sheet)[0])])
    batch = import_batch(sheet, tmp_path / "annotations" / "a.jsonl")
    ann = batch.annotations[0].model_copy(update={"source_row_fingerprint": None})
    dump_annotations(tmp_path / "annotations" / "a.jsonl", [ann])
    result = report(dataset, tmp_path, tmp_path / "annotations")
    assert result["coverage"] == 0.25
    assert result["legacy_unbound_annotations"] == 1
    assert result["row_verified_coverage"]["coverage"] == 0


def test_latest_dedup_stale_and_reviewer_types(dataset, sheet, tmp_path):
    rows = read_sheet(sheet)
    write_sheet(sheet, [accept(rows[0]), accept(rows[1])])
    directory = tmp_path / "annotations"
    batch = import_batch(sheet, directory / "a.jsonl", review_type="ai_assisted")
    a, b = batch.annotations
    new = a.model_copy(update={"annotation_id": "latest", "timestamp": "2099-01-01T00:00:00+00:00",
                               "overall_assessment": "uncertain"})
    stale = b.model_copy(update={"annotation_id": "stale", "dataset_fingerprint": "0" * 64})
    human = b.model_copy(update={"annotation_id": "human", "reviewer_id": "REV_002", "review_type": "human"})
    dump_annotations(directory / "b.jsonl", [a, new, stale, human])
    result = report(dataset, tmp_path, directory)
    assert result["total_annotations"] == 5
    assert result["duplicate_annotations"] == result["superseded_annotations"] == result["stale_annotations"] == 1
    assert result["effective_annotations"] == 3
    assert result["unique_reviewed_prompts"] == 1
    assert result["row_verified_review_type_coverage"]["human"]["prompts"] == 1
    assert result["human_labeled_row_verified_unanimously_accepted_prompts"] == 1
    assert result["criterion_coverage"]["semantic_equivalence"]["applicable_prompts"] == 2
    assert result["language_coverage"]["en"]["coverage"] == 0


def test_contested_and_incomplete_legacy(dataset, sheet, tmp_path):
    write_sheet(sheet, [accept(r) for r in read_sheet(sheet)[:2]])
    directory = tmp_path / "annotations"
    a, b = import_batch(sheet, directory / "a.jsonl").annotations
    rejected = a.model_copy(update={"annotation_id": "dissent", "reviewer_id": "REV_002",
                                   "overall_assessment": "reject", "grammar_quality": "fail", "notes": "Bad wording"})
    incomplete = b.model_copy(update={"annotation_id": "incomplete", "grammar_quality": "not_reviewed",
                                      "source_row_fingerprint": None, "timestamp": "2099-01-01T00:00:00Z"})
    dump_annotations(directory / "b.jsonl", [rejected, incomplete])
    result = report(dataset, tmp_path, directory)
    assert result["contested_prompts"] == 1
    assert result["incomplete_decisive_annotations"] == 1
    assert result["unique_reviewed_prompts"] == 1
    assert result["unanimously_accepted_prompts"] == 0


@pytest.mark.parametrize("updates, message", [
    ({"intent_id": "wrong"}, "identity mismatch"),
    ({"source_row_fingerprint": "0" * 64}, "row fingerprint mismatch"),
    ({"review_type": "ai_assisted"}, "mixed review types"),
    ({"notes": "edited duplicate"}, "Conflicting annotation ID"),
    ({"annotation_id": "other"}, "Conflicting latest decisions"),
])
def test_coverage_rejects_conflicting_provenance(dataset, sheet, tmp_path, updates, message):
    write_sheet(sheet, [accept(read_sheet(sheet)[0])])
    directory = tmp_path / "annotations"
    ann = import_batch(sheet, directory / "a.jsonl").annotations[0]
    dump_annotations(directory / "b.jsonl", [ann.model_copy(update=updates)])
    with pytest.raises(ValueError, match=message):
        report(dataset, tmp_path, directory)


def test_invalid_dataset_identity(dataset):
    lines = dataset.read_text(encoding="utf-8").splitlines()
    dataset.write_text("\n".join(lines + [lines[0]]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate dataset"):
        load_dataset(dataset)
    row = json.loads(lines[1])
    row["source_prompt_id"] = "INT002_en_english"
    lines[1] = json.dumps(row)
    dataset.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="English control"):
        load_dataset(dataset)
