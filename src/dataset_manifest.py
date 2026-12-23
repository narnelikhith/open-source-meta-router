
"""Build provenance and integrity metadata for validated datasets."""

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src.validate_data import validate


def build_manifest(
    dataset_path,
    config,
    *,
    generator_model=None,
    generator_version=None,
    generation_date=None,
    generation_prompt_version=None,
):
    path = Path(dataset_path)

    raw = path.read_bytes()
    count, errors = validate(path, full_matrix=True)

    if errors:
        raise ValueError("\n".join(errors))

    if path.read_bytes() != raw:
        raise ValueError("Dataset changed during validation")

    records = [
        json.loads(line)
        for line in raw.decode("utf-8").splitlines()
    ]

    if count != len(records):
        raise ValueError("Dataset record count mismatch")

    intent_ids = {
        row["intent_id"] for row in records
    }

    schema_versions = {
        row.get("schema_version", 1)
        for row in records
    }

    return {
        "manifest_version": 1,
        "dataset_version": config["dataset_name"],
        "dataset_file": path.name,
        "schema_versions": sorted(schema_versions),
        "generator_model": generator_model,
        "generator_version": generator_version,
        "generation_date": generation_date,
        "generation_prompt_version": generation_prompt_version,
        "manifest_created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "split_seed": config["seed"],
        "intent_count": len(intent_ids),
        "prompt_count": len(records),
        "target_intents": config["target_intents"],
        "target_prompts": config["target_prompts"],
        "language_counts": dict(
            Counter(row["language"] for row in records)
        ),
        "task_counts": dict(
            Counter(row["task"] for row in records)
        ),
        "form_counts": dict(
            Counter(row["form"] for row in records)
        ),
        "split_counts": dict(
            Counter(row["split"] for row in records)
        ),
        "provenance_counts": dict(
            Counter(row["provenance"] for row in records)
        ),
        "review_status_counts": dict(
            Counter(row["review_status"] for row in records)
        ),
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
    }



def write_manifest(manifest, output):
    """Publish a complete manifest without overwriting files."""

    import os
    import tempfile

    output = Path(output)

    if output.suffix != ".json":
        raise ValueError("Manifest output must be a JSON file")

    if output.exists():
        raise FileExistsError(
            f"Manifest already exists: {output}"
        )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=output.parent,
            prefix=output.stem + "_",
            suffix=".tmp.json",
            delete=False,
        ) as file:
            temporary_path = Path(file.name)

            json.dump(
                manifest,
                file,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )

            file.write("\n")

        os.link(temporary_path, output)

        return output

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
