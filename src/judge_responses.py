import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv
from google import genai
from google.genai import types


ROOT = Path(__file__).resolve().parents[1]

POINT_LIMITS = {
    "correctness": 30,
    "relevance_instruction": 25,
    "language": 15,
    "script": 5,
    "completeness": 15,
    "clarity": 10,
}


def load_jsonl(path):
    records = []

    with Path(path).open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON in {path}, line {line_number}"
                ) from exc

            if not isinstance(record, dict):
                raise ValueError(
                    f"Expected JSON object in {path}, line {line_number}"
                )

            records.append(record)

    return records


def load_config(path):
    with Path(path).open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)["judge"]

    return config


def is_success(record):
    return (
        record["error_code"] is None
        and isinstance(record["raw_output"], str)
        and bool(record["raw_output"].strip())
    )


def request_key(record):
    return (
        record["run_id"],
        record["prompt_id"],
        record["model_name"],
        record["repeat_index"],
    )


def scoring_key(record):
    return request_key(record) + (
        record["scorer"],
        record["scorer_version"],
        record["scoring_prompt_version"],
        record["rubric_version"],
    )


def validate_judge_output(output):
    if not isinstance(output, dict):
        raise ValueError("Judge output must be a JSON object")

    expected_keys = set(POINT_LIMITS) | {"rationale"}

    if set(output) != expected_keys:
        raise ValueError("Unexpected or missing judge output fields")

    for field, maximum in POINT_LIMITS.items():
        value = output[field]

        if type(value) is not int:
            raise ValueError(f"{field} must be an integer")

        if not 0 <= value <= maximum:
            raise ValueError(
                f"{field} must be between 0 and {maximum}"
            )

    rationale = output["rationale"]

    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("Rationale must be non-empty text")

    return output


def normalize_scores(output):
    validate_judge_output(output)

    total = sum(output[field] for field in POINT_LIMITS)

    language_total = output["language"] + output["script"]

    return {
        "score": round(total / 100, 4),
        "language_fidelity": round(language_total / 20, 4),
        "component_scores": {
            field: output[field]
            for field in POINT_LIMITS
        },
        "rationale": output["rationale"],
    }



def build_evaluation_data(prompt, result, protocol_version="v1"):
    if protocol_version not in {"v1", "v2"}:
        raise ValueError("Unsupported evaluation protocol")

    data = {
        "user_prompt": prompt["text"],
        "task": prompt["task"],
        "input_language": prompt["language"],
        "input_form": prompt["form"],
        "reference": prompt.get("reference"),
        "reference_type": prompt.get("reference_type"),
        "candidate_response": result["raw_output"],
    }

    if prompt.get("schema_version") == 2:
        if protocol_version != "v2":
            raise ValueError(
                "Schema V2 requires evaluation protocol v2"
            )

        if prompt["task"] == "translate":
            fields = (
                "instruction",
                "source_text",
                "source_language",
                "target_language",
            )

            for field in fields:
                value = prompt.get(field)

                if not isinstance(value, str) or not value.strip():
                    raise ValueError(
                        f"Invalid translation metadata: {field}"
                    )

                data[field] = value

            for field in ("source_language", "target_language"):
                if data[field] not in {"en", "te", "ta", "hi"}:
                    raise ValueError(
                        f"Unsupported translation language: {field}"
                    )

    return data


def evaluate_response(client, config, instructions, prompt, result):
    evaluation_data = build_evaluation_data(
        prompt, result, config.get('scoring_prompt_version', 'v1')
    )

    response = client.models.generate_content(
        model=config["model_id"],
        contents=json.dumps(
            evaluation_data,
            ensure_ascii=False,
        ),
        config=types.GenerateContentConfig(
            system_instruction=instructions,
            temperature=config["temperature"],
            max_output_tokens=config["max_output_tokens"],
            response_mime_type="application/json",
        ),
    )

    raw_text = response.text

    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Judge returned an empty response")

    output = json.loads(raw_text)
    normalized = normalize_scores(output)

    return normalized


def append_jsonl(path, record):
    with Path(path).open("a", encoding="utf-8") as file:
        file.write(
            json.dumps(
                record,
                ensure_ascii=False,
                allow_nan=False,
            )
            + "\n"
        )
        file.flush()


def utc_timestamp():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate existing LLM responses"
    )

    parser.add_argument(
        "--config",
        default="configs/judge.yaml",
    )

    parser.add_argument(
        "--prompts",
        default="data/prompts/pilot.jsonl",
    )

    parser.add_argument(
        "--results",
        required=True,
    )

    parser.add_argument(
        "--output",
        required=True,
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be a positive integer")

    config = load_config(ROOT / args.config)

    instructions = (
        ROOT / config["prompt_file"]
    ).read_text(encoding="utf-8")

    prompts = load_jsonl(ROOT / args.prompts)
    results = load_jsonl(ROOT / args.results)

    if not prompts or not results:
        raise SystemExit("Prompt and result files must not be empty")

    protocol = config['scoring_prompt_version']
    if protocol not in ('v1', 'v2'):
        raise SystemExit('Unsupported evaluation protocol')
    for prompt in prompts:
        try:
            build_evaluation_data(prompt, {'raw_output': 'Preflight'}, protocol)
        except (ValueError, KeyError, TypeError) as exc:
            raise SystemExit(f'Evaluation preflight failed: {exc}') from exc

    prompt_index = {}

    for prompt in prompts:
        prompt_id = prompt["prompt_id"]

        if prompt_id in prompt_index:
            raise SystemExit(f"Duplicate prompt: {prompt_id}")

        prompt_index[prompt_id] = prompt

    result_keys = set()
    run_ids = set()

    for result in results:
        key = request_key(result)

        if key in result_keys:
            raise SystemExit(f"Duplicate result: {key}")

        result_keys.add(key)
        run_ids.add(result["run_id"])

        if result["prompt_id"] not in prompt_index:
            raise SystemExit(
                f"Unknown prompt: {result['prompt_id']}"
            )

    if len(run_ids) != 1:
        raise SystemExit("Results contain multiple run IDs")

    output_path = (ROOT / args.output).resolve()

    error_path = output_path.with_name(
        output_path.stem + "_errors.jsonl"
    )

    scores_dir = (ROOT / "data/scores").resolve()

    if not output_path.is_relative_to(scores_dir):
        raise SystemExit("Output must be inside data/scores")

    if output_path.suffix != ".jsonl":
        raise SystemExit("Output must use the .jsonl extension")

    completed = set()

    if output_path.exists():
        for record in load_jsonl(output_path):
            key = scoring_key(record)

            if key in completed:
                raise SystemExit(
                    f"Duplicate stored score: {key}"
                )

            if request_key(record) not in result_keys:
                raise SystemExit(
                    "Stored score does not match the input results"
                )

            completed.add(key)

    pending = []
    technical_failures = 0
    skipped = 0

    for result in results:
        if not is_success(result):
            technical_failures += 1
            continue

        key = request_key(result) + (
            config["name"],
            config["model_id"],
            config["scoring_prompt_version"],
            config["rubric_version"],
        )

        if key in completed:
            skipped += 1
            continue

        pending.append(result)

    if args.limit is not None:
        groups = {}
        for result in pending:
            prompt = prompt_index[result['prompt_id']]
            key = (prompt['intent_id'], result['model_name'])
            groups.setdefault(key, []).append(result)
        ordered = []
        keys = sorted(groups)
        for index, key in enumerate(keys):
            group = groups[key]
            offset = (0, 1, 5, 9, 2)[(index // 2) % 5] % len(group)
            groups[key] = group[offset:] + group[:offset]
        while any(groups.values()):
            for key in keys:
                if groups[key]:
                    ordered.append(groups[key].pop(0))
        pending = ordered[:args.limit]

    print("Automated LLM Judge")
    print("Judge model:", config["model_id"])
    print("Total results:", len(results))
    print("Technical failures:", technical_failures)
    print("Previously evaluated:", skipped)
    print("Pending this execution:", len(pending))

    if args.dry_run:
        for result in pending:
            print(result['prompt_id'], result['model_name'])
        print("Dry run complete. No API calls made.")
        return

    if not pending:
        print("No pending responses.")
        return

    if config["provider"] != "google":
        raise SystemExit("Unsupported judge provider")

    load_dotenv(ROOT / ".env", override=True)

    api_key = os.getenv(config["api_key_env"])

    if not api_key:
        raise SystemExit("Judge API key is missing")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=int(config["timeout_seconds"] * 1000)
        ),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    successful = 0
    failed = 0

    for index, result in enumerate(pending, 1):
        prompt = prompt_index[result["prompt_id"]]

        identity = {
            "run_id": result["run_id"],
            "prompt_id": result["prompt_id"],
            "model_name": result["model_name"],
            "repeat_index": result["repeat_index"],
            "scorer": config["name"],
            "scorer_version": config["model_id"],
            "scoring_prompt_version": config[
                "scoring_prompt_version"
            ],
            "rubric_version": config["rubric_version"],
        }

        try:
            evaluation = evaluate_response(
                client,
                config,
                instructions,
                prompt,
                result,
            )

        except Exception as exc:
            error_record = {
                **identity,
                "error_type": type(exc).__name__,
                "timestamp": utc_timestamp(),
            }

            append_jsonl(error_path, error_record)

            failed += 1

            code = getattr(exc, 'code', None)
            status = getattr(exc, 'status_code', None)
            if str(code) in {'401', '403', '429'} or str(status) in {'401', '403', '429'}:
                print('Stopping evaluation: API authentication, permission or quota error.')
                break

            print(
                f"[{index}/{len(pending)}] "
                f"FAILED {result['prompt_id']} "
                f"{result['model_name']} "
                f"{type(exc).__name__}"
            )

        else:
            score_record = {
                **identity,
                **evaluation,
                "timestamp": utc_timestamp(),
            }

            append_jsonl(output_path, score_record)

            successful += 1

            print(
                f"[{index}/{len(pending)}] "
                f"OK {result['prompt_id']} "
                f"{result['model_name']} "
                f"score={evaluation['score']:.2f}"
            )

        if index < len(pending):
            time.sleep(config["pause_seconds"])

    print("\nEvaluation complete")
    print("New valid scores:", successful)
    print("Evaluation failures:", failed)
    print("Previously evaluated:", skipped)
    print("Technical failures excluded:", technical_failures)
    print("Score output:", output_path)


if __name__ == "__main__":
    main()
