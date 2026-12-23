import argparse
import json
import os
import tempfile
from src.dataset_manifest import build_manifest, write_manifest
from src.text_normalization import normalize_text

from collections import Counter
from pathlib import Path

from src.validate_data import (
    EXPECTED_MATRIX,
    PromptRecord,
    validate,
)


PILOT_IDS = {f"INT{i:03d}" for i in range(1, 6)}

EXPECTED_VARIANTS = {
    f"{language}_{form}"
    for language, form in EXPECTED_MATRIX
}

TRANSLATION_TASKS = {"translate"}

TARGET_LANGUAGES = {"en", "te", "ta", "hi"}

VALID_SPLITS = {"train", "val", "test"}


def require_fields(record, fields, label):
    if not isinstance(record, dict):
        raise ValueError(f"Expected object: {label}")

    missing = set(fields) - set(record)

    if missing:
        raise ValueError(
            f"Missing fields in {label}: "
            f"{', '.join(sorted(missing))}"
        )


def validate_allocation(allocation, config=None):
    if not isinstance(allocation, list):
        raise ValueError("Allocation must be a list")

    if not allocation:
        raise ValueError("Allocation is empty")

    allocation_map = {}

    for row in allocation:
        require_fields(
            row,
            {"intent_id", "task", "split"},
            "allocation record",
        )

        iid = row["intent_id"]

        if iid in PILOT_IDS:
            raise ValueError(f"Pilot intent collision: {iid}")

        if iid in allocation_map:
            raise ValueError(f"Duplicate allocation ID: {iid}")

        if row["split"] not in VALID_SPLITS:
            raise ValueError(f"Invalid split: {iid}")

        allocation_map[iid] = row

    if config is not None:
        tasks = Counter(row["task"] for row in allocation)
        splits = Counter(row["split"] for row in allocation)

        if len(allocation) != config["target_intents"]:
            raise ValueError("Incorrect allocation size")

        if tasks != config["task_intents"]:
            raise ValueError("Incorrect task allocation")

        if splits != config["split_intents"]:
            raise ValueError("Incorrect split allocation")

        first = config["first_intent_number"]

        if first <= max(int(i[3:]) for i in PILOT_IDS):
            raise ValueError("first_intent_number overlaps pilot")

        expected_ids = {
            f"INT{i:03d}"
            for i in range(
                first,
                first + config["target_intents"],
            )
        }

        if set(allocation_map) != expected_ids:
            raise ValueError("Incorrect allocated intent IDs")

        for task in tasks:
            task_splits = {
                row["split"]
                for row in allocation
                if row["task"] == task
            }

            if task_splits != VALID_SPLITS:
                raise ValueError(
                    f"Missing split for task: {task}"
                )

    return allocation_map


def expand_intents(
    intents,
    allocation,
    config=None,
    require_complete=False,
):
    allocation_map = validate_allocation(
        allocation,
        config,
    )

    if not isinstance(intents, list):
        raise ValueError("Intents must be a list")

    records = []
    seen = set()

    for intent in intents:
        require_fields(
            intent,
            {
                "intent_id",
                "task",
                "difficulty",
                "variants",
            },
            "intent",
        )

        iid = intent["intent_id"]

        if iid in PILOT_IDS:
            raise ValueError(f"Pilot intent collision: {iid}")

        if iid in seen:
            raise ValueError(f"Duplicate intent: {iid}")

        seen.add(iid)

        if iid not in allocation_map:
            raise ValueError(f"Unallocated intent: {iid}")

        assigned = allocation_map[iid]

        if intent["task"] != assigned["task"]:
            raise ValueError(f"Task mismatch: {iid}")

        variants = intent["variants"]

        if not isinstance(variants, dict):
            raise ValueError(f"Invalid variants: {iid}")

        if set(variants) != EXPECTED_VARIANTS:
            raise ValueError(
                f"Incomplete or unexpected variant matrix: {iid}"
            )

        is_translation = intent["task"] in TRANSLATION_TASKS
        target = None

        if is_translation:
            target = intent.get("target_language")

            if target not in TARGET_LANGUAGES:
                raise ValueError(
                    f"Invalid translation target: {iid}"
                )

        if is_translation:
            for key, variant in sorted(variants.items()):
                require_fields(variant, {'target_language'}, f'{iid}_{key}') if not isinstance(variant, dict) else None
                if variant.get('target_language') != target:
                    raise ValueError(f'Translation target mismatch: {iid}_{key}')

        for key, variant in sorted(variants.items()):
            require_fields(
                variant,
                {"text", "reference", "reference_type"},
                f"{iid}_{key}",
            )

            language, form = key.split("_", 1)

            record = PromptRecord(
                schema_version=2,
                instruction=variant.get('instruction'),
                source_text=variant.get('source_text'),
                source_language=variant.get('source_language'),
                target_language=variant.get('target_language'),
                intent_id=iid,
                prompt_id=f"{iid}_{key}",
                language=language,
                form=form,
                task=intent["task"],
                difficulty=intent["difficulty"],
                text=variant["text"],
                reference=variant["reference"],
                reference_type=variant["reference_type"],
                provenance="machine",
                review_status="unreviewed",
                source_prompt_id=(
                    None if language == "en"
                    else f"{iid}_en_english"
                ),
                transliteration_tool=None,
                source_license=None,
                split=assigned["split"],
            )

            records.append(record.model_dump())

        if is_translation:
            group = records[-len(variants):]
            first = group[0]
            for field in ('source_text', 'source_language', 'target_language', 'reference'):
                if any(row[field] != first[field] for row in group[1:]):
                    raise ValueError(f'{iid}: inconsistent translation {field} across variants')

    if require_complete and seen != set(allocation_map):
        raise ValueError("Incomplete intent dataset")

    if not records:
        raise ValueError("No prompt records generated")

    texts = set()

    for row in records:
        key = (
            row["language"],
            row["form"],
            normalize_text(row["text"]),
        )

        if key in texts:
            raise ValueError(
                f"Duplicate prompt text: {row['prompt_id']}"
            )

        texts.add(key)

    return records


def dataset_statistics(records):
    def count(field):
        return dict(Counter(row[field] for row in records))

    return {
        "prompts": len(records),
        "intents": len({
            row["intent_id"] for row in records
        }),
        "languages": count("language"),
        "tasks": count("task"),
        "forms": count("form"),
        "splits": count("split"),
        "difficulties": count("difficulty"),
    }


def publish_file(temporary_path, output):
    try:
        os.link(temporary_path, output)

    except FileExistsError:
        raise

    except OSError as exc:
        raise OSError(
            "Unable to safely publish the dataset. "
            "The filesystem must support hard links."
        ) from exc


def write_validated_dataset(records, output):
    output = Path(output)

    if output.suffix != ".jsonl":
        raise ValueError("Output must be a JSONL file")

    if output.exists():
        raise FileExistsError(
            f"Output already exists: {output}"
        )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=output.parent,
            prefix=output.stem + "_",
            suffix=".tmp.jsonl",
            delete=False,
        ) as file:

            temporary_path = Path(file.name)

            for record in records:
                file.write(
                    json.dumps(
                        record,
                        ensure_ascii=False,
                        allow_nan=False,
                    ) + "\n"
                )

        count, errors = validate(
            temporary_path,
            full_matrix=True,
        )

        if errors:
            raise ValueError("\n".join(errors))

        if count != len(records):
            raise ValueError(
                "Validated record count mismatch"
            )

        publish_file(temporary_path, output)

        return count

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def write_dataset_with_manifest(records, output, config, *, generator_model=None, generator_version=None, generation_date=None, generation_prompt_version=None):
    output = Path(output)
    manifest_output = output.with_suffix('.manifest.json')
    if output.exists():
        raise FileExistsError(f'Dataset already exists: {output}')
    if manifest_output.exists():
        raise FileExistsError(f'Manifest already exists: {manifest_output}')
    count = write_validated_dataset(records, output)
    try:
        manifest = build_manifest(output, config, generator_model=generator_model, generator_version=generator_version, generation_date=generation_date, generation_prompt_version=generation_prompt_version)
        write_manifest(manifest, manifest_output)
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return count, manifest_output


def load_json(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8")
    )


def main():
    parser = argparse.ArgumentParser(
        description="Expand multilingual intents"
    )

    parser.add_argument("--intents", required=True)
    parser.add_argument("--allocation", required=True)

    parser.add_argument(
        "--config",
        default="configs/dataset_expansion.json",
    )

    parser.add_argument("--output", required=True)

    parser.add_argument(
        "--require-complete",
        action="store_true",
    )

    parser.add_argument('--generator-model')
    parser.add_argument('--generator-version')
    parser.add_argument('--generation-date')
    parser.add_argument('--generation-prompt-version')

    args = parser.parse_args()

    intents = load_json(args.intents)
    allocation = load_json(args.allocation)
    config = load_json(args.config)

    records = expand_intents(
        intents,
        allocation,
        config=config,
        require_complete=args.require_complete,
    )

    count, manifest_path = write_dataset_with_manifest(
        records,
        args.output,
        config,
        generator_model=args.generator_model,
        generator_version=args.generator_version,
        generation_date=args.generation_date,
        generation_prompt_version=args.generation_prompt_version,
    )
    print('Manifest published:', manifest_path)

    stats = dataset_statistics(records)

    print(f"Validated records: {count}")
    print("Allocated intents:", len(allocation))
    print("Supplied intents:", stats["intents"])

    print(
        "Missing allocated intents:",
        len(allocation) - stats["intents"],
    )

    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()