
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import httpx
import ollama
import yaml
from dotenv import load_dotenv
from google import genai
from google.genai import types


ROOT = Path(__file__).resolve().parents[1]

# Preserve an explicitly supplied Gnani session key over any local .env entry.
_gnani_session_key = os.environ.get("GNANI_API_KEY")
load_dotenv(ROOT / ".env", override=True)
if _gnani_session_key is not None:
    os.environ["GNANI_API_KEY"] = _gnani_session_key
del _gnani_session_key

CONFIG = ROOT / "configs" / "models.yaml"
OUTPUT_DIR = ROOT / "data" / "outputs"

RETRY_CODES = {
    "408", "429", "500", "502", "503", "504"
}

GEMINI_PAUSE_SECONDS = 4
RUNNER_VERSION = "3.1"

_gemini_clients = {}


def acquire_run_lock(path):
    lock_path = path.with_name(path.name + '.lock')
    file = lock_path.open('a+b')
    try:
        file.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        file.close()
        raise SystemExit(f'Cannot acquire run lock: {lock_path}') from error
    return file


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def load_config(config_path=None):
    path = Path(CONFIG if config_path is None else config_path)

    with path.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError(
            f"Configuration must be a YAML mapping: {path}"
        )

    required_sections = ("experiment", "defaults", "models")

    for section in required_sections:
        if section not in config:
            raise ValueError(
                f"Missing required configuration section: {section}"
            )

    for section in ("experiment", "defaults"):
        if not isinstance(config[section], dict):
            raise ValueError(
                f"Configuration section '{section}' must be a mapping"
            )

    if not isinstance(config["models"], list) or not config["models"]:
        raise ValueError(
            "Configuration 'models' must be a non-empty list"
        )

    if not all(isinstance(model, dict) for model in config["models"]):
        raise ValueError(
            "Each model configuration must be a mapping"
        )

    return config


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


def validate_dataset(path):
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.validate_data",
            str(Path(path).resolve()),
            "--full-matrix"
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={
            **os.environ,
            "PYTHONIOENCODING": "utf-8"
        }
    )

    print(result.stdout)

    if result.returncode != 0:
        print(result.stderr)
        raise SystemExit(
            "Dataset validation failed. No model calls made."
        )


def settings_hash(settings):
    encoded = json.dumps(
        settings,
        sort_keys=True
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def build_hash(model, defaults, prompt):
    settings = {
        "runner_version": RUNNER_VERSION,
        "model": model,
        "defaults": defaults,
        "text": prompt["text"],
        "gemini_pause_seconds": GEMINI_PAUSE_SECONDS
    }
    # Do not invalidate historical run hashes for other providers.
    if model.get("provider") == "gnani":
        settings["gnani_adapter_version"] = 1
    return settings_hash(settings)


def normalize_finish_reason(reason):
    if reason is None:
        return None

    reason = str(reason).split(".")[-1].lower()

    aliases = {
        "max_tokens": "length",
        "max_output_tokens": "length",
        "end_turn": "stop"
    }

    return aliases.get(reason, reason)


def get_gemini_client(model, defaults):
    key = os.getenv(model["api_key_env"])

    if not key:
        raise ValueError("Gemini API key is missing")

    cache_key = (
        model["api_key_env"],
        defaults["timeout_seconds"]
    )

    if cache_key not in _gemini_clients:
        _gemini_clients[cache_key] = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=defaults["timeout_seconds"] * 1000
            )
        )

    return _gemini_clients[cache_key]


def run_gemini(model, defaults, prompt):
    client = get_gemini_client(model, defaults)

    response = client.models.generate_content(
        model=model["model_id"],
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=defaults["temperature"],
            max_output_tokens=defaults["max_output_tokens"]
        )
    )

    usage = response.usage_metadata
    candidates = response.candidates or []

    visible = getattr(
        usage, "candidates_token_count", None
    )

    thoughts = getattr(
        usage, "thoughts_token_count", None
    ) or 0

    return {
        "raw_output": response.text,
        "input_tokens": getattr(
            usage, "prompt_token_count", None
        ),
        "output_tokens": (
            None if visible is None
            else visible + thoughts
        ),
        "model_version": getattr(
            response, "model_version", None
        ),
        "finish_reason": normalize_finish_reason(
            candidates[0].finish_reason
            if candidates else None
        ),
        "cost_usd": None
    }


def make_ollama_client(model, defaults):
    return ollama.Client(
        host=model["base_url"],
        timeout=defaults["timeout_seconds"]
    )


def run_ollama(model, defaults, prompt):
    client = make_ollama_client(model, defaults)

    response = client.chat(
        model=model["model_id"],
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        think=model.get("think", False),
        options={
            "temperature": defaults["temperature"],
            "num_predict": defaults["max_output_tokens"],
            "num_ctx": model.get("context_window", 4096)
        }
    )

    return {
        "raw_output": response.message.content,
        "input_tokens": response.prompt_eval_count,
        "output_tokens": response.eval_count,
        "model_version": response.model,
        "finish_reason": normalize_finish_reason(
            response.done_reason
        ),
        "cost_usd": 0.0
    }


def run_lmstudio(model, defaults, prompt):
    url = model['base_url'].rstrip('/') + '/v1/chat/completions'
    payload = {
        'model': model['model_id'],
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': defaults['temperature'],
        'max_tokens': defaults['max_output_tokens'],
        'stream': False
    }
    response = httpx.post(
        url, json=payload, timeout=defaults['timeout_seconds']
    )
    response.raise_for_status()
    data = response.json()
    choice = data['choices'][0]
    usage = data.get('usage') or {}
    return {
        'raw_output': choice['message'].get('content'),
        'input_tokens': usage.get('prompt_tokens'),
        'output_tokens': usage.get('completion_tokens'),
        'model_version': data.get('model'),
        'finish_reason': normalize_finish_reason(choice.get('finish_reason')),
        'cost_usd': 0.0
    }


GNANI_URL = "https://api.vachana.ai/v1/chat/completions"
GNANI_EFFORTS = {"none", "minimal", "low", "medium", "high"}


def validate_gnani(model, defaults):
    # Fixed official destination: a misconfigured URL must never receive a key.
    if model.get("base_url") != "https://api.vachana.ai/v1":
        raise ValueError("Gnani requires its official HTTPS API base URL")
    if model.get("api_key_env") != "GNANI_API_KEY":
        raise ValueError("Gnani requires GNANI_API_KEY")
    if model.get("model_id") != "evon-v3.5":
        raise ValueError("Unsupported Gnani model ID")
    if model.get("execution") != "cloud" or model.get("billing_mode") != "credits":
        raise ValueError("Gnani requires cloud execution and credits billing")
    if model.get("reasoning_effort") not in GNANI_EFFORTS:
        raise ValueError("Set an explicit supported Gnani reasoning effort")
    cap = model.get("max_requests")
    if type(cap) is not int or cap < 1:
        raise ValueError("Gnani requires a positive integer request cap")
    # A retry can consume additional credits even if the first response timed out.
    if defaults["max_retries"] != 0:
        raise ValueError("Gnani pilot requires max_retries: 0")
    key = os.getenv("GNANI_API_KEY")
    if not key or not key.strip() or any(ch.isspace() for ch in key):
        raise ValueError("Gnani API key missing or malformed")
    if key.lower() in {"your_new_key_here", "your-actual-key", "paste_your_actual_key_here"}:
        raise ValueError("Gnani API key is a placeholder")


def run_gnani(model, defaults, prompt):
    validate_gnani(model, defaults)
    response = httpx.post(
        GNANI_URL,
        headers={"X-API-Key-ID": os.environ["GNANI_API_KEY"]},
        json={
            "model": model["model_id"],
            "messages": [{"role": "user", "content": prompt}],
            "temperature": defaults["temperature"],
            "max_tokens": defaults["max_output_tokens"],
            "reasoning_effort": model["reasoning_effort"],
            "stream": False,
        },
        timeout=defaults["timeout_seconds"],
        follow_redirects=False,
    )
    response.raise_for_status()
    data = response.json()
    choice = data["choices"][0]
    usage = data.get("usage") or {}
    content = choice["message"].get("content")
    version = data.get("model")
    if (content is not None and not isinstance(content, str)) or (
        version is not None and not isinstance(version, str)
    ):
        raise ValueError("Invalid Gnani response fields")
    # Provider completion_tokens already include thinking. Do not add it twice.
    for field in ("prompt_tokens", "completion_tokens"):
        value = usage.get(field)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("Invalid Gnani usage")
    return {
        "raw_output": content,
        "input_tokens": usage.get("prompt_tokens"),
        "output_tokens": usage.get("completion_tokens"),
        "model_version": version,
        "finish_reason": normalize_finish_reason(choice.get("finish_reason")),
        # Provider credits are not USD. Unknown is not free.
        "cost_usd": None,
    }


def warm_up_ollama(model, defaults):
    print(
        f"Warming up {model['name']}...",
        flush=True
    )

    start = time.perf_counter()

    try:
        client = make_ollama_client(model, defaults)

        client.chat(
            model=model["model_id"],
            messages=[
                {
                    "role": "user",
                    "content": "Hi"
                }
            ],
            think=model.get("think", False),
            options={
                "temperature": 0.0,
                "num_predict": 1,
                "num_ctx": model.get("context_window", 4096)
            }
        )

        elapsed = round(
            (time.perf_counter() - start) * 1000
        )

        print(
            f"Warm-up completed | {elapsed} ms",
            flush=True
        )

        return True

    except Exception as error:
        print(
            f"Warm-up failed: {type(error).__name__}",
            flush=True
        )

        return False


def execute(model, defaults, prompt, run_id, repeat):
    record = {
        "run_id": run_id,
        "prompt_id": prompt["prompt_id"],
        "model_name": model["name"],
        "provider": model["provider"],
        "model_version": None,
        "repeat_index": repeat,
        "timestamp": timestamp(),
        "temperature": defaults["temperature"],
        "max_output_tokens": defaults["max_output_tokens"],
        "settings_hash": build_hash(
            model, defaults, prompt
        ),
        "input_tokens": None,
        "output_tokens": None,
        "cost_usd": None,
        "latency_ms": None,
        "time_to_first_token_ms": None,
        "finish_reason": None,
        "retry_count": 0,
        "error_code": None,
        "raw_output": None
    }

    for attempt in range(defaults["max_retries"] + 1):
        start = time.perf_counter()

        record["retry_count"] = attempt

        try:
            if model["provider"] == "google":
                result = run_gemini(
                    model,
                    defaults,
                    prompt["text"]
                )

            elif model["provider"] == "ollama":
                result = run_ollama(
                    model,
                    defaults,
                    prompt["text"]
                )

            elif model['provider'] == 'lmstudio':
                result = run_lmstudio(
                    model,
                    defaults,
                    prompt['text']
                )

            elif model["provider"] == "gnani":
                result = run_gnani(model, defaults, prompt["text"])

            else:
                raise ValueError("Unsupported provider")

            record.update(result)

            raw = record["raw_output"]

            if not isinstance(raw, str) or not raw.strip():
                record["error_code"] = "EMPTY_RESPONSE"
            else:
                record["error_code"] = None

            record["latency_ms"] = round(
                (time.perf_counter() - start) * 1000
            )

            break

        except Exception as error:
            status = getattr(error, "status_code", None)
            status = status or getattr(error, "code", None)

            if isinstance(error, httpx.HTTPStatusError):
                status = error.response.status_code

            record["error_code"] = (
                str(status)
                if status
                else type(error).__name__
            )

            record["latency_ms"] = round(
                (time.perf_counter() - start) * 1000
            )

            retryable = (
                str(status) in RETRY_CODES
                or isinstance(
                    error,
                    (
                        TimeoutError,
                        ConnectionError,
                        httpx.TransportError
                    )
                )
            )

            if not retryable:
                break

            if attempt < defaults["max_retries"]:
                if str(status) == "429":
                    delay = min(
                        60, 15 * (2 ** attempt)
                    )
                else:
                    delay = min(60, 2 ** attempt)

                print(
                    f"Retrying after {delay}s | "
                    f"Error: {record['error_code']}",
                    flush=True
                )

                time.sleep(delay)

    return record


def record_key(record):
    return (
        record["run_id"],
        record["prompt_id"],
        record["model_name"],
        record["repeat_index"]
    )


def request_key(record):
    return (
        record["prompt_id"],
        record["model_name"],
        record["repeat_index"]
    )


def valid_run_id(value):
    return bool(value) and all(
        char.isascii() and (
            char.isalnum() or char in "-_"
        )
        for char in value
    )


def read_run_records(path):
    data = path.read_bytes()
    lines = data.splitlines(keepends=True)
    records = []
    offset = 0
    damaged = None
    for index, line in enumerate(lines):
        if not line.strip():
            offset += len(line)
            continue
        try:
            record = json.loads(line.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            if index != len(lines) - 1 or line.endswith(bytes([10])):
                raise SystemExit(f'Corrupted result record at line {index + 1}: {path}') from error
            damaged = data[offset:]
            break
        records.append(record)
        offset += len(line)
    return records, offset, damaged


def load_run(path, run_id, repair=True):
    records = {}
    if not path.exists():
        return records

    rows, offset, damaged = read_run_records(path)
    for record in rows:
        if not isinstance(record, dict):
            raise SystemExit('Invalid result record.')
        if record['run_id'] != run_id:
            raise SystemExit('Run ID mismatch.')
        key = record_key(record)
        if key in records:
            raise SystemExit('Duplicate result records detected.')
        records[key] = record

    if damaged is not None:
        if not repair:
            raise SystemExit('Source run contains an incomplete record.')
        index = 1
        while True:
            backup = path.with_name(f'{path.name}.damaged.{index}')
            try:
                with backup.open('xb') as file:
                    file.write(damaged)
                    file.flush()
                    os.fsync(file.fileno())
                break
            except FileExistsError:
                index += 1
        with path.open('r+b') as file:
            file.truncate(offset)
        print(f'Incomplete record preserved in: {backup}')

    if repair and path.stat().st_size:
        with path.open('r+b') as file:
            file.seek(-1, 2)
            if file.read(1) != bytes([10]):
                file.write(bytes([10]))

    return records


def main():
    parser = argparse.ArgumentParser(
        description="Multilingual LLM experiment runner"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    parser.add_argument(
        "--run-id",
        required=True
    )

    parser.add_argument(
        "--retry-failed-from",
        default=None,
        help="Recover failed requests using a new run ID"
    )

    parser.add_argument("--config", type=Path, default=None, help="Path to experiment configuration YAML")
    parser.add_argument("--allow-gnani", action="store_true",
                        help="Explicitly allow Gnani API credit consumption")
    args = parser.parse_args()

    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")

    if not valid_run_id(args.run_id):
        parser.error("Invalid run ID")

    if args.retry_failed_from:
        if not valid_run_id(args.retry_failed_from):
            parser.error("Invalid source run ID")

        if args.retry_failed_from == args.run_id:
            parser.error(
                "Recovery requires a different run ID"
            )

        if args.limit is not None:
            parser.error(
                "Do not combine --limit with recovery"
            )

    config = load_config() if args.config is None else load_config(args.config)

    experiment = config["experiment"]
    defaults = config["defaults"]

    dataset_path = ROOT / experiment["dataset"]

    print("Validating dataset...")

    validate_dataset(dataset_path)

    prompts = read_jsonl(dataset_path)

    if args.limit is not None:
        prompts = prompts[:args.limit]

    models = [
        model
        for model in config["models"]
        if model["enabled"]
    ]

    if not prompts:
        raise SystemExit("No prompts available.")

    if not models:
        raise SystemExit("No enabled models.")

    if len({m["name"] for m in models}) != len(models):
        raise SystemExit(
            "Duplicate model names detected."
        )

    if experiment["repeats"] < 1:
        raise SystemExit("Repeats must be positive.")

    if defaults["max_retries"] < 0:
        raise SystemExit(
            "Maximum retries cannot be negative."
        )

    if defaults["max_output_tokens"] < 1:
        raise SystemExit(
            "Output token limit must be positive."
        )

    if defaults["timeout_seconds"] <= 0:
        raise SystemExit("Timeout must be positive.")

    for model in models:
        if model["provider"] not in {"google", "ollama", "lmstudio", "gnani"}:
            raise SystemExit("Unsupported provider.")

        if model["provider"] == "gnani":
            if not args.allow_gnani:
                raise SystemExit("Gnani may consume credits; pass --allow-gnani explicitly.")
            try:
                validate_gnani(model, defaults)
            except ValueError as error:
                raise SystemExit(str(error)) from None

        if model["provider"] == "google":
            if not os.getenv(model["api_key_env"]):
                raise SystemExit(
                    "Gemini API key is missing. "
                    "Check your local .env file."
                )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR / f"{args.run_id}.jsonl"
    )

    with ExitStack() as locks:
        locks.enter_context(acquire_run_lock(output_file))

        recovery_records = None

        if args.retry_failed_from:
            source_file = (
                OUTPUT_DIR
                / f"{args.retry_failed_from}.jsonl"
            )

            if not source_file.exists():
                raise SystemExit(
                    "Source run file does not exist."
                )

            locks.enter_context(acquire_run_lock(source_file))

            source_records = load_run(
                source_file,
                args.retry_failed_from,
                repair=False
            )

            recovery_records = {
                request_key(record): record
                for record in source_records.values()
                if record["error_code"] is not None
            }

            if not recovery_records:
                print("No failed records to retry.")
                return

        completed = load_run(
            output_file,
            args.run_id
        )

        jobs = []

        for prompt in prompts:
            for model in models:
                for repeat in range(experiment["repeats"]):
                    key = (
                        prompt["prompt_id"],
                        model["name"],
                        repeat
                    )

                    if recovery_records is not None:
                        if key not in recovery_records:
                            continue

                    expected_hash = build_hash(
                        model,
                        defaults,
                        prompt
                    )

                    if recovery_records is not None:
                        if (
                            recovery_records[key]["settings_hash"]
                            != expected_hash
                        ):
                            raise SystemExit(
                                "Recovery settings differ from "
                                "the original experiment."
                            )

                    jobs.append(
                        (prompt, model, repeat, expected_hash)
                    )

        if recovery_records is not None:
            if len(jobs) != len(recovery_records):
                raise SystemExit(
                    "Some recovery records do not match "
                    "the current dataset or models."
                )

        for prompt, model, repeat, expected_hash in jobs:
            key = (
                args.run_id,
                prompt["prompt_id"],
                model["name"],
                repeat
            )

            if key in completed:
                if completed[key]["settings_hash"] != expected_hash:
                    raise SystemExit(
                        "Settings changed. Use a new run ID."
                    )

        # Cap planned requests per Gnani profile, including completed jobs.
        # Recovery is a separate explicitly approved run, never an automatic retry.
        for model in models:
            if model["provider"] == "gnani":
                planned = {
                    (args.run_id, prompt["prompt_id"], model["name"], repeat)
                    for prompt, selected, repeat, _ in jobs
                    if selected["name"] == model["name"]
                }
                existing = {
                    key for key in completed if key[2] == model["name"]
                }
                if len(planned | existing) > model["max_requests"]:
                    raise SystemExit("Gnani request cap exceeded. Reduce --limit.")

        print(f"Runner version: {RUNNER_VERSION}")
        print(f"Run ID: {args.run_id}")
        print(f"Prompts: {len(prompts)}")
        print(f"Models: {len(models)}")
        print(f"Planned requests: {len(jobs)}")

        if args.retry_failed_from:
            print(
                f"Recovery source: {args.retry_failed_from}"
            )

        success = 0
        failed = 0
        skipped = 0
        truncated = 0

        warmed_models = set()

        with output_file.open(
            "a",
            encoding="utf-8"
        ) as file:

            for prompt, model, repeat, expected_hash in jobs:
                key = (
                    args.run_id,
                    prompt["prompt_id"],
                    model["name"],
                    repeat
                )

                if key in completed:
                    skipped += 1
                    continue

                if model["provider"] == "ollama":
                    if model["name"] not in warmed_models:
                        if not warm_up_ollama(model, defaults):
                            raise SystemExit(
                                "Ollama warm-up failed. "
                                "Check the local model and resume."
                            )

                        warmed_models.add(model["name"])

                print(
                    f"Running {prompt['prompt_id']} "
                    f"on {model['name']}...",
                    flush=True
                )

                record = execute(
                    model,
                    defaults,
                    prompt,
                    args.run_id,
                    repeat
                )

                file.write(
                    json.dumps(
                        record,
                        ensure_ascii=False
                    ) + "\n"
                )

                file.flush()

                completed[key] = record

                if record["error_code"] is not None:
                    failed += 1

                    print(
                        f"FAILED | {record['error_code']}",
                        flush=True
                    )
                    # Avoid spending credits on repeated auth/quota failures.
                    if model["provider"] == "gnani" and record["error_code"] in {
                        "401", "402", "403", "429"
                    }:
                        raise SystemExit("Gnani authentication, billing or rate limit error; stopping run.")

                else:
                    success += 1

                    if record["finish_reason"] == "length":
                        truncated += 1

                        print(
                            f"TRUNCATED | "
                            f"{record['latency_ms']} ms",
                            flush=True
                        )

                    else:
                        print(
                            f"OK | {record['latency_ms']} ms",
                            flush=True
                        )

                if model["provider"] == "google":
                    time.sleep(GEMINI_PAUSE_SECONDS)

        print("\nExperiment finished")
        print(f"Successful: {success}")
        print(f"Failed: {failed}")
        print(f"Truncated (subset of successful): {truncated}")
        print(f"Skipped: {skipped}")
        print(f"Results saved to: {output_file}")


if __name__ == "__main__":
    main()
