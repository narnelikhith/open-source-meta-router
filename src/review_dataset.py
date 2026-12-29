"""Dataset review infrastructure for DS06-A and DS06-B.

Supports human review annotation, CSV import/export for reviewer workflows,
and review coverage reporting with dataset fingerprint binding.
"""

import argparse
import csv
import hashlib
import json
import io
import os
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ReviewAnnotation(BaseModel):
    """Single review annotation for a prompt."""
    model_config = ConfigDict(extra="forbid")

    annotation_id: str
    prompt_id: str
    intent_id: str
    dataset_fingerprint: str = Field(..., description="SHA-256 of source dataset")
    dataset_version: str = Field(..., description="Dataset filename without extension")
    schema_version: int = Field(2, description="Prompt schema version")
    reviewer_id: str = Field(..., pattern=r"^REV_\d{3}$")
    review_type: Literal["human", "ai_assisted", "automated"]
    timestamp: str
    source_row_fingerprint: Optional[str] = Field(None, pattern=r"^[0-9a-f]{64}$")

    grammar_quality: Optional[Literal["pass", "fail", "uncertain", "not_applicable", "not_reviewed"]] = None
    naturalness_quality: Optional[Literal["pass", "fail", "uncertain", "not_applicable", "not_reviewed"]] = None
    script_correctness: Optional[Literal["pass", "fail", "uncertain", "not_applicable", "not_reviewed"]] = None
    semantic_equivalence: Optional[Literal["pass", "fail", "uncertain", "not_applicable", "not_reviewed"]] = None
    english_control_id: Optional[str] = None
    reference_correctness: Optional[Literal["pass", "fail", "uncertain", "not_applicable", "not_reviewed"]] = None
    overall_assessment: Literal["accept", "accept_with_corrections", "reject", "uncertain"]

    issues: list[str] = Field(default_factory=list)
    notes: Optional[str] = None
    suggested_text_correction: Optional[str] = None
    suggested_reference_correction: Optional[str] = None

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, v):
        try:
            parsed = datetime.fromisoformat(v.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError("timestamp must include a timezone")
        except ValueError:
            raise ValueError("timestamp must be ISO 8601 format")
        return v

    @model_validator(mode="after")
    def validate_english_control(self):
        if self.semantic_equivalence not in [None, "not_applicable", "not_reviewed"]:
            if not self.prompt_id.endswith("_en_english") and not self.english_control_id:
                raise ValueError("english_control_id required for non-English semantic equivalence checks")
        return self


class AnnotationBatch(BaseModel):
    """Batch of annotations from a single reviewer."""
    model_config = ConfigDict(extra="forbid")

    batch_version: int = 1
    dataset_fingerprint: str
    dataset_version: str
    reviewer_id: str
    review_type: Literal["human", "ai_assisted", "automated"]
    batch_created_at: str
    annotations: list[ReviewAnnotation]

    @model_validator(mode="after")
    def validate_consistency(self):
        for ann in self.annotations:
            if ann.dataset_fingerprint != self.dataset_fingerprint:
                raise ValueError(f"Annotation {ann.annotation_id} fingerprint mismatch")
            if ann.dataset_version != self.dataset_version:
                raise ValueError(f"Annotation {ann.annotation_id} dataset_version mismatch")
            if ann.reviewer_id != self.reviewer_id:
                raise ValueError(f"Annotation {ann.annotation_id} reviewer_id mismatch")
            if ann.review_type != self.review_type:
                raise ValueError(f"Annotation {ann.annotation_id} review_type mismatch")
        return self


LANGUAGES = ("en", "hi", "ta", "te")
REVIEW_TYPES = ("human", "ai_assisted", "automated")
CRITERIA = (
    "grammar_quality", "naturalness_quality", "script_correctness",
    "semantic_equivalence", "reference_correctness",
)
SOURCE_COLUMNS = (
    "prompt_id", "intent_id", "language", "form", "task", "difficulty",
    "english_control", "prompt_text", "reference",
)
REVIEW_COLUMNS = CRITERIA + (
    "overall_assessment", "issues", "notes",
    "suggested_text_correction", "suggested_reference_correction",
)
COLUMNS = SOURCE_COLUMNS + REVIEW_COLUMNS


def _canonical(value: str) -> str:
    # Excel/Git on Windows may change line endings inside quoted CSV cells.
    # No semantic whitespace, punctuation or Unicode changes are accepted.
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _json_hash(value) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()


def _dataset_bytes(dataset_path: Path) -> bytes:
    return dataset_path.read_bytes().replace(b"\r\n", b"\n")


def compute_dataset_fingerprint(dataset_path: Path) -> str:
    return hashlib.sha256(_dataset_bytes(dataset_path)).hexdigest()


def load_dataset(dataset_path: Path) -> tuple[list[dict], str]:
    """Read and fingerprint the same snapshot; reject ambiguous control links."""
    raw = _dataset_bytes(dataset_path)
    records = []
    by_id = {}
    for line in raw.decode("utf-8").split("\n"):
        if not line.strip():
            continue
        record = json.loads(line)
        if not isinstance(record, dict):
            raise ValueError("Dataset record must be an object")
        for key in ("prompt_id", "intent_id", "language", "form", "task", "difficulty", "text"):
            if not isinstance(record.get(key), str) or not record[key].strip():
                raise ValueError(f"Missing or invalid dataset field: {key}")
        pid = record["prompt_id"]
        if pid in by_id:
            raise ValueError(f"Duplicate dataset prompt_id: {pid}")
        if record["language"] not in LANGUAGES:
            raise ValueError(f"Unsupported dataset language: {record['language']}")
        if record.get("reference") is not None and not isinstance(record["reference"], str):
            raise ValueError(f"Invalid reference: {pid}")
        records.append(record)
        by_id[pid] = record
    if not records:
        raise ValueError("Dataset contains no prompts")
    for record in records:
        pid = record["prompt_id"]
        source_id = record.get("source_prompt_id")
        if record["language"] == "en":
            if record["form"] != "english" or source_id is not None:
                raise ValueError(f"Invalid English control: {pid}")
        else:
            control = by_id.get(source_id) if isinstance(source_id, str) else None
            if (record["form"] not in ("native", "romanized", "codemixed")
                    or not control or control["language"] != "en"
                    or control["form"] != "english"
                    or control["intent_id"] != record["intent_id"]):
                raise ValueError(f"Missing or invalid English control: {pid}")
    return records, hashlib.sha256(raw).hexdigest()


def _source_row(record: dict, lookup: dict) -> dict[str, str]:
    values = {key: record[key] for key in SOURCE_COLUMNS[:6]}
    control = lookup.get(record.get("source_prompt_id"))
    values.update(
        english_control=control["text"] if control else "",
        prompt_text=record["text"],
        reference=record.get("reference") or "",
    )
    return {key: _canonical(value) for key, value in values.items()}


def _scope(records, language):
    if language is not None and language not in LANGUAGES:
        raise ValueError(f"Invalid language filter: {language}")
    selected = [r for r in records if language is None or r["language"] == language]
    if not selected:
        raise ValueError("Language filter selected no prompts")
    return selected


def _scope_hash(records):
    return _json_hash(sorted(r["prompt_id"] for r in records))


def _distinct_output(output, *inputs):
    if any(output.resolve() == p.resolve()
           or (output.exists() and p.exists() and os.path.samefile(output, p))
           for p in inputs):
        raise ValueError(f"Output must not overwrite an input: {output}")


def _atomic_write(path: Path, content: str, *, replace=False):
    """Write only complete files, and never silently overwrite a review."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False,
        ) as stream:
            temp_path = Path(stream.name)
            stream.write(content)
        if replace:
            os.replace(temp_path, path)
        else:
            # Hard link atomically creates the destination or fails if it exists
            # (supported on NTFS and standard local POSIX file systems).
            os.link(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def export_review_sheet(dataset_path: Path, output_path: Path, filter_language: Optional[str] = None):
    records, fingerprint = load_dataset(dataset_path)
    lookup = {r["prompt_id"]: r for r in records}  # BEFORE filtering
    selected = _scope(records, filter_language)
    metadata_path = output_path.with_suffix(".metadata.json")
    _distinct_output(output_path, dataset_path, metadata_path)
    _distinct_output(metadata_path, dataset_path)
    if output_path.exists() or metadata_path.exists():
        raise FileExistsError("Review sheet or metadata already exists; use a fresh output name.")

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writeheader()
    for record in selected:
        writer.writerow({**_source_row(record, lookup), **dict.fromkeys(REVIEW_COLUMNS, "")})
    metadata = {
        "metadata_version": 2,
        "dataset_path": str(dataset_path),
        "dataset_version": dataset_path.stem,
        "dataset_fingerprint": fingerprint,
        "export_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_prompts": len(selected),
        "filter_language": filter_language,
        "row_scope_sha256": _scope_hash(selected),
    }
    _atomic_write(output_path, buffer.getvalue())
    try:
        _atomic_write(metadata_path, json.dumps(metadata, indent=2, ensure_ascii=False) + "\n")
    except Exception:
        # Do not leave a new sheet with an incomplete/missing source sidecar.
        output_path.unlink(missing_ok=True)
        raise
    print(f"Exported {len(selected)} prompts to {output_path}")
    print(f"Dataset fingerprint: {fingerprint}")
    return metadata


def _applicable(record, criterion):
    if criterion == "semantic_equivalence":
        return record["language"] != "en"
    if criterion == "reference_correctness":
        return record.get("reference") is not None
    return True


def _decision_errors(annotation, record, *, strict_na=False):
    """Keep historical files readable; only complete, coherent decisions count."""
    errors = []
    applicable = []
    for criterion in CRITERIA:
        value = getattr(annotation, criterion)
        if _applicable(record, criterion):
            applicable.append(value)
            if value == "not_applicable":
                errors.append(f"{criterion} is applicable")
            if annotation.overall_assessment != "uncertain" and value not in ("pass", "fail"):
                errors.append(f"{criterion} requires pass or fail")
        elif value != "not_applicable" and (strict_na or value not in (None, "not_reviewed")):
            # A partial uncertain review may leave a non-applicable field blank.
            if not (annotation.overall_assessment == "uncertain" and value in (None, "not_reviewed")):
                errors.append(f"{criterion} must be not_applicable")

    text = annotation.suggested_text_correction
    reference = annotation.suggested_reference_correction
    if text is not None and _canonical(text) == _canonical(record["text"]):
        errors.append("suggested_text_correction is unchanged")
    if reference is not None and (
        record.get("reference") is None or _canonical(reference) == _canonical(record["reference"])
    ):
        errors.append("suggested_reference_correction is unchanged or not applicable")
    overall = annotation.overall_assessment
    reason = bool(annotation.issues or (annotation.notes and annotation.notes.strip()))
    if overall == "accept" and (any(v != "pass" for v in applicable) or text or reference):
        errors.append("accept requires all applicable criteria to pass and no corrections")
    if overall == "accept_with_corrections" and (not (text or reference) or not reason):
        errors.append("accept_with_corrections requires a changed value and a reason")
    if overall == "reject" and ("fail" not in applicable or not reason):
        errors.append("reject requires a failed criterion and a reason")
    return errors


def generate_annotation_id(prompt_id: str, reviewer_id: str, timestamp: str) -> str:
    return "ANN_" + _json_hash([prompt_id, reviewer_id, timestamp]).upper()


def import_annotations_from_csv(
    csv_path: Path, reviewer_id: str, review_type: str, output_path: Path,
    metadata_path: Optional[Path] = None, *, dataset_path: Optional[Path] = None,
    replace=False,
) -> AnnotationBatch:
    if metadata_path is None:
        metadata_path = csv_path.with_suffix(".metadata.json")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    if metadata.get("metadata_version", 1) not in (1, 2):
        raise ValueError("Unsupported review metadata version")
    if dataset_path is None:
        dataset_path = Path(metadata["dataset_path"])
    _distinct_output(output_path, csv_path, metadata_path, dataset_path)
    records, fingerprint = load_dataset(dataset_path)
    if fingerprint != metadata["dataset_fingerprint"] or dataset_path.stem != metadata["dataset_version"]:
        raise ValueError("Dataset fingerprint or version mismatch; export a fresh sheet.")
    selected = _scope(records, metadata.get("filter_language"))
    if metadata["total_prompts"] != len(selected):
        raise ValueError("Metadata prompt count mismatch")
    if metadata.get("metadata_version", 1) == 2 and metadata.get("row_scope_sha256") != _scope_hash(selected):
        raise ValueError("Metadata row scope mismatch")
    lookup = {r["prompt_id"]: r for r in records}
    permitted = {r["prompt_id"] for r in selected}
    annotations = []
    seen = set()
    errors = []
    with csv_path.open("r", encoding="utf-8-sig", newline=None) as stream:
        reader = csv.DictReader(stream, strict=True)
        if len(reader.fieldnames or []) != len(COLUMNS) or set(reader.fieldnames or []) != set(COLUMNS):
            raise ValueError("CSV columns must match the exported sheet exactly")
        for row_num, row in enumerate(reader, start=2):
            try:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("Malformed CSV row (missing/extra fields)")
                pid = row["prompt_id"]
                if pid in seen:
                    raise ValueError(f"Duplicate prompt_id: {pid}")
                seen.add(pid)
                if pid not in permitted:
                    raise ValueError(f"Unknown or out-of-scope prompt_id: {pid}")
                record = lookup[pid]
                source = _source_row(record, lookup)
                for key, value in source.items():
                    if _canonical(row[key]) != value:
                        raise ValueError(f"Immutable {key} mismatch for {pid}")
                overall = row["overall_assessment"].strip().lower()
                if not overall:
                    if any(row[k].strip() and not (k in CRITERIA and row[k].strip().lower() == "not_reviewed")
                           for k in REVIEW_COLUMNS):
                        raise ValueError("Missing overall_assessment for nonempty review")
                    continue
                timestamp = datetime.now(timezone.utc).isoformat()
                scores = {k: row[k].strip().lower() or "not_reviewed" for k in CRITERIA}
                ann = ReviewAnnotation(
                    annotation_id=generate_annotation_id(pid, reviewer_id, timestamp),
                    prompt_id=pid, intent_id=record["intent_id"],
                    dataset_fingerprint=fingerprint, dataset_version=dataset_path.stem,
                    schema_version=record.get("schema_version", 1),
                    reviewer_id=reviewer_id, review_type=review_type, timestamp=timestamp,
                    source_row_fingerprint=_json_hash(source),
                    english_control_id=record.get("source_prompt_id"),
                    overall_assessment=overall, issues=[i.strip() for i in row["issues"].split(";") if i.strip()],
                    notes=row["notes"].strip() or None,
                    suggested_text_correction=_canonical(row["suggested_text_correction"]) if row["suggested_text_correction"].strip() else None,
                    suggested_reference_correction=_canonical(row["suggested_reference_correction"]) if row["suggested_reference_correction"].strip() else None,
                    **scores,
                )
                problems = _decision_errors(ann, record, strict_na=True)
                if problems:
                    raise ValueError("; ".join(problems))
                annotations.append(ann)
            except ValueError as exc:
                errors.append(f"Row {row_num}: {exc}")
    if errors:
        raise ValueError(f"CSV import failed with {len(errors)} errors:\n" + "\n".join(errors[:10]))
    if not annotations:
        raise ValueError("No completed annotations to import")
    batch = AnnotationBatch(
        batch_version=2, dataset_fingerprint=fingerprint, dataset_version=dataset_path.stem,
        reviewer_id=reviewer_id, review_type=review_type,
        batch_created_at=datetime.now(timezone.utc).isoformat(), annotations=annotations,
    )
    _atomic_write(output_path, "".join(json.dumps(a.model_dump(), ensure_ascii=False, allow_nan=False) + "\n"
                                       for a in annotations), replace=replace)
    print(f"Imported {len(annotations)} annotations to {output_path}")
    return batch


def load_all_annotations(annotations_dir: Path) -> list[ReviewAnnotation]:
    annotations = []
    for path in sorted(annotations_dir.glob("*.jsonl")):
        with path.open(encoding="utf-8-sig") as stream:
            for line_number, line in enumerate(stream, 1):
                if line.strip():
                    try:
                        annotations.append(ReviewAnnotation.model_validate_json(line))
                    except ValueError as exc:
                        raise ValueError(f"{path}:{line_number}: invalid annotation: {exc}") from exc
    return annotations


def _timestamp(annotation):
    return datetime.fromisoformat(annotation.timestamp.replace("Z", "+00:00"))


def generate_coverage_report(dataset_path: Path, annotations_dir: Path, output_path: Path, *, replace=False):
    _distinct_output(output_path, dataset_path, *annotations_dir.glob("*.jsonl"))
    records, fingerprint = load_dataset(dataset_path)
    lookup = {r["prompt_id"]: r for r in records}
    all_annotations = load_all_annotations(annotations_dir)
    matching = [a for a in all_annotations if a.dataset_fingerprint == fingerprint
                and a.dataset_version == dataset_path.stem]
    unique = {}
    reviewer_types = {}
    current = {}
    for ann in matching:
        record = lookup.get(ann.prompt_id)
        if (record is None or ann.intent_id != record["intent_id"]
                or ann.schema_version != record.get("schema_version", 1)
                or ann.english_control_id != record.get("source_prompt_id")):
            raise ValueError(f"Annotation source identity mismatch: {ann.annotation_id}")
        if ann.source_row_fingerprint is not None and ann.source_row_fingerprint != _json_hash(_source_row(record, lookup)):
            raise ValueError(f"Annotation row fingerprint mismatch: {ann.annotation_id}")
        previous_type = reviewer_types.setdefault(ann.reviewer_id, ann.review_type)
        if previous_type != ann.review_type:
            raise ValueError(f"Reviewer {ann.reviewer_id} uses mixed review types; use separate reviewer IDs")
        prior = unique.setdefault(ann.annotation_id, ann)
        if prior != ann:
            raise ValueError(f"Conflicting annotation ID: {ann.annotation_id}")
        key = (ann.reviewer_id, ann.prompt_id)
        previous = current.get(key)
        if previous is None or _timestamp(ann) > _timestamp(previous):
            current[key] = ann
        elif _timestamp(ann) == _timestamp(previous) and ann != previous:
            raise ValueError(f"Conflicting latest decisions with same timestamp: {key}")

    effective = list(current.values())
    # Obsolete history is never used for current coverage.
    complete = [a for a in effective if a.overall_assessment != "uncertain"
                and not _decision_errors(a, lookup[a.prompt_id], strict_na=a.source_row_fingerprint is not None)]
    bound = [a for a in complete if a.source_row_fingerprint is not None]
    by_prompt = defaultdict(list)
    # A dissenting incomplete/uncertain review also blocks unanimous approval.
    for ann in effective:
        by_prompt[ann.prompt_id].append(ann)
    reviewed = {a.prompt_id for a in complete}
    complete_ids = {a.annotation_id for a in complete}
    contested = {pid for pid, group in by_prompt.items()
                 if len({a.overall_assessment for a in group}) > 1}
    accepted = {pid for pid, group in by_prompt.items()
                if all(a.overall_assessment == "accept" and a.annotation_id in complete_ids for a in group)}
    independent_accepted = {pid for pid in accepted if any(
        a.review_type == "human" and a.source_row_fingerprint is not None for a in by_prompt[pid]
    )}
    n = len(records)

    def stats(ids, denominator=n):
        return {"prompts": len(ids), "coverage": len(ids) / denominator if denominator else 0.0}

    criterion_coverage = {}
    for criterion in CRITERIA:
        eligible = {r["prompt_id"] for r in records if _applicable(r, criterion)}
        assessed = {a.prompt_id for a in effective
                    if a.prompt_id in eligible and getattr(a, criterion) in ("pass", "fail")}
        criterion_coverage[criterion] = {
            "completed_prompts": len(assessed), "applicable_prompts": len(eligible),
            "coverage": len(assessed) / len(eligible) if eligible else 0.0,
        }

    def grouped(field):
        values = sorted({r[field] for r in records})
        return {v: stats({pid for pid in reviewed if lookup[pid][field] == v},
                         sum(r[field] == v for r in records)) for v in values}

    report = {
        "report_version": 2, "report_type": "review_coverage",
        "dataset_path": str(dataset_path), "dataset_version": dataset_path.stem,
        "dataset_fingerprint": fingerprint, "report_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_prompts": n, "total_annotations": len(matching),
        "stale_annotations": len(all_annotations) - len(matching),
        "duplicate_annotations": len(matching) - len(unique),
        "superseded_annotations": len(unique) - len(effective),
        "effective_annotations": len(effective),
        "incomplete_decisive_annotations": sum(a.overall_assessment != "uncertain" for a in effective) - len(complete),
        "legacy_unbound_annotations": sum(a.source_row_fingerprint is None for a in effective),
        "unique_reviewed_prompts": len(reviewed), "coverage": len(reviewed) / n,
        "row_verified_coverage": stats({a.prompt_id for a in bound}),
        "review_type_coverage": {rt: stats({a.prompt_id for a in complete if a.review_type == rt}) for rt in REVIEW_TYPES},
        "row_verified_review_type_coverage": {rt: stats({a.prompt_id for a in bound if a.review_type == rt}) for rt in REVIEW_TYPES},
        "criterion_coverage": criterion_coverage,
        "overall_assessment_counts": dict(Counter(a.overall_assessment for a in effective)),
        "unanimously_accepted_prompts": len(accepted),
        "human_labeled_row_verified_unanimously_accepted_prompts": len(independent_accepted),
        "contested_prompts": len(contested),
        "language_coverage": grouped("language"), "task_coverage": grouped("task"),
        "form_coverage": grouped("form"),
        "reviewers": sorted(reviewer_types),
    }
    _atomic_write(output_path, json.dumps(report, indent=2, ensure_ascii=False) + "\n", replace=replace)
    print("Coverage Report:")
    print(f"  Total prompts: {n}")
    print(f"  Reviewed prompts: {len(reviewed)}")
    print(f"  Coverage: {report['coverage']:.1%}")
    print(f"  Human-labeled, row-verified review coverage: {report['row_verified_review_type_coverage']['human']['coverage']:.1%}")
    print(f"  Contested prompts: {len(contested)}")
    print(f"Report written to {output_path}")
    return report


def main():
    parser = argparse.ArgumentParser(description="Dataset review infrastructure")
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export-sheet", help="Export review sheet CSV and metadata")
    export.add_argument("--dataset", required=True, type=Path)
    export.add_argument("--output", required=True, type=Path)
    export.add_argument("--language", choices=LANGUAGES)
    importer = sub.add_parser("import-annotations", help="Import completed annotations")
    importer.add_argument("--csv", required=True, type=Path)
    importer.add_argument("--reviewer-id", required=True)
    importer.add_argument("--review-type", required=True, choices=REVIEW_TYPES,
                          help="Use human only for genuinely independent human review")
    importer.add_argument("--output", required=True, type=Path)
    importer.add_argument("--metadata", type=Path)
    importer.add_argument("--dataset", type=Path, help="Source dataset override (same version and hash)")
    importer.add_argument("--replace", action="store_true", help="Explicitly replace an existing batch after backing it up")
    coverage = sub.add_parser("coverage-report", help="Generate coverage report")
    coverage.add_argument("--dataset", required=True, type=Path)
    coverage.add_argument("--annotations-dir", default=Path("private_review/annotations"), type=Path)
    coverage.add_argument("--output", required=True, type=Path)
    coverage.add_argument("--replace", action="store_true", help="Replace existing report")
    args = parser.parse_args()
    try:
        if args.command == "export-sheet":
            export_review_sheet(args.dataset, args.output, args.language)
        elif args.command == "import-annotations":
            import_annotations_from_csv(args.csv, args.reviewer_id, args.review_type, args.output,
                                        args.metadata, dataset_path=args.dataset, replace=args.replace)
        else:
            generate_coverage_report(args.dataset, args.annotations_dir, args.output, replace=args.replace)
    except (ValueError, OSError, KeyError, csv.Error) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
