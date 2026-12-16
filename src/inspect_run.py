
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "data" / "outputs"


def load_records(path):
    records = []

    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                raise SystemExit(
                    f"Invalid JSON at line {line_number}"
                )

    return records


def record_key(record):
    return (
        record["run_id"],
        record["prompt_id"],
        record["model_name"],
        record["repeat_index"]
    )


def is_truncated(record):
    reason = str(
        record.get("finish_reason") or ""
    ).split(".")[-1].lower()

    return reason in {
        "length", "max_tokens", "max_output_tokens"
    }


def is_success(record):
    raw = record.get("raw_output")

    return (
        record.get("error_code") is None
        and isinstance(raw, str)
        and bool(raw.strip())
    )


def values(records, field):
    return [
        record[field]
        for record in records
        if isinstance(record.get(field), (int, float))
        and not isinstance(record.get(field), bool)
    ]


def average(numbers):
    return f"{mean(numbers):.2f}" if numbers else "N/A"


def middle(numbers):
    return f"{median(numbers):.2f}" if numbers else "N/A"


def summarize(records):
    successful = [
        record for record in records
        if is_success(record)
    ]

    failed = [
        record for record in records
        if not is_success(record)
    ]

    truncated = [
        record for record in successful
        if is_truncated(record)
    ]

    input_tokens = values(successful, "input_tokens")
    output_tokens = values(successful, "output_tokens")
    latency = values(successful, "latency_ms")
    costs = values(records, "cost_usd")

    print(f"Total records: {len(records)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    print(f"Truncated: {len(truncated)}")

    if records:
        rate = len(successful) / len(records) * 100
        print(f"Success rate: {rate:.2f}%")

    print(f"Average input tokens: {average(input_tokens)}")
    print(f"Average output tokens: {average(output_tokens)}")
    print(f"Average latency (ms): {average(latency)}")
    print(f"Median latency (ms): {middle(latency)}")

    print(f"Total reported input tokens: {sum(input_tokens)}")
    print(f"Total reported output tokens: {sum(output_tokens)}")

    print(f"Known cost records: {len(costs)}/{len(records)}")

    if costs:
        print(f"Known cost subtotal (USD): ${sum(costs):.6f}")
    else:
        print("Known cost subtotal (USD): N/A")

    print(f"Unknown cost records: {len(records) - len(costs)}")

    print(
        f"Total retries: "
        f"{sum(values(records, 'retry_count'))}"
    )

    reasons = Counter(
        str(record.get("finish_reason") or "unknown")
        for record in records
    )

    print("Finish reasons:")

    for reason, count in sorted(reasons.items()):
        print(f"  {reason}: {count}")


def main():
    parser = argparse.ArgumentParser(
        description="Inspect LLM experiment results"
    )

    parser.add_argument(
        "--run-id",
        required=True
    )

    args = parser.parse_args()

    if not args.run_id or not all(
        char.isascii()
        and (char.isalnum() or char in "-_")
        for char in args.run_id
    ):
        parser.error("Invalid run ID")

    path = OUTPUT_DIR / f"{args.run_id}.jsonl"

    if not path.exists():
        raise SystemExit(f"Run file not found: {path}")

    records = load_records(path)

    if not records:
        raise SystemExit("No result records found.")

    for record in records:
        if record["run_id"] != args.run_id:
            raise SystemExit("Run ID mismatch detected.")

    keys = Counter(
        record_key(record)
        for record in records
    )

    duplicates = [
        key for key, count in keys.items()
        if count > 1
    ]

    print("=" * 55)
    print("LLM EXPERIMENT INSPECTION")
    print("=" * 55)

    print(f"Run ID: {args.run_id}")
    print(f"Duplicate keys: {len(duplicates)}")

    if duplicates:
        for key in duplicates:
            print(f"Duplicate: {key}")

        raise SystemExit(
            "Duplicate records detected. Analysis stopped."
        )

    print("\nOVERALL SUMMARY")
    print("-" * 55)

    summarize(records)

    grouped = defaultdict(list)

    for record in records:
        grouped[record["model_name"]].append(record)

    for model_name, model_records in sorted(grouped.items()):
        print(f"\nMODEL: {model_name}")
        print("-" * 55)

        summarize(model_records)

    print("\nFAILED RESPONSES")
    print("-" * 55)

    failed = [
        record for record in records
        if not is_success(record)
    ]

    if not failed:
        print("None")

    for record in failed:
        print(
            f"{record['prompt_id']} | "
            f"{record['model_name']} | "
            f"{record.get('error_code') or 'EMPTY_RESPONSE'}"
        )

    print("\nTRUNCATED RESPONSES")
    print("-" * 55)

    truncated = [
        record for record in records
        if is_truncated(record)
    ]

    if not truncated:
        print("None")

    for record in truncated:
        print(
            f"{record['prompt_id']} | "
            f"{record['model_name']} | "
            f"Output tokens: {record.get('output_tokens')}"
        )

    print("\nInspection completed.")


if __name__ == "__main__":
    main()
