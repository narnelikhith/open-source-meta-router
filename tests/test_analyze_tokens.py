import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "src")
)

import analyze_tokens as at


def row(**kwargs):
    data = {
        "model": "model_a",
        "intent_id": "INT001",
        "prompt_id": "INT001_te_native",
        "language": "te",
        "form": "native",
        "input_tokens": 20,
        "output_tokens": 40,
        "cost_usd": None,
        "success": True,
        "truncated": False,
    }
    data.update(kwargs)
    return data


def english(**kwargs):
    data = row(
        prompt_id="INT001_en_english",
        language="en",
        form="english",
        input_tokens=10,
    )
    data.update(kwargs)
    return data


def prompt():
    return {
        "prompt_id": "INT001_te_native",
        "intent_id": "INT001",
        "language": "te",
        "form": "native",
        "text": "Example prompt",
    }


def result(**kwargs):
    data = {
        "run_id": "test_run",
        "prompt_id": "INT001_te_native",
        "model_name": "model_a",
        "repeat_index": 0,
        "raw_output": "Example answer",
        "error_code": None,
        "finish_reason": "stop",
        "latency_ms": 100,
        "cost_usd": None,
        "input_tokens": 20,
        "output_tokens": 40,
    }
    data.update(kwargs)
    return data


def test_analyze_valid_record():
    rows = at.analyze([prompt()], [result()])
    assert len(rows) == 1
    assert rows[0]["input_tokens"] == 20
    assert rows[0]["output_tokens"] == 40
    assert rows[0]["success"] is True


@pytest.mark.parametrize("field", [
    "input_tokens", "output_tokens"
])
def test_missing_token_field(field):
    record = result()
    del record[field]

    with pytest.raises(ValueError, match="Missing required token field"):
        at.analyze([prompt()], [record])


@pytest.mark.parametrize("value", [
    -1, True, 1.5, "20", float("nan"), float("inf")
])
def test_invalid_token_values(value):
    with pytest.raises(ValueError, match="Invalid input_tokens"):
        at.analyze(
            [prompt()],
            [result(input_tokens=value)]
        )


def test_null_token_values():
    rows = at.analyze(
        [prompt()],
        [result(input_tokens=None, output_tokens=None)]
    )
    assert rows[0]["input_tokens"] is None
    assert rows[0]["output_tokens"] is None


def test_summary_token_totals():
    rows = [
        row(input_tokens=10, output_tokens=20),
        row(input_tokens=30, output_tokens=60),
    ]

    summary = at.summarize(rows, ["model"])[0]

    assert summary["requests"] == 2
    assert summary["total_input_tokens"] == 40
    assert summary["total_output_tokens"] == 80
    assert summary["mean_input_tokens"] == 20
    assert summary["median_input_tokens"] == 20
    assert summary["mean_output_tokens"] == 40


def test_unknown_cost_not_zero():
    summary = at.summarize(
        [row(cost_usd=None)], ["model"]
    )[0]

    assert summary["known_cost_usd"] is None
    assert summary["unknown_cost_records"] == 1


def test_known_zero_cost():
    summary = at.summarize(
        [row(cost_usd=0)], ["model"]
    )[0]

    assert summary["known_cost_usd"] == 0
    assert summary["known_cost_records"] == 1
    assert summary["unknown_cost_records"] == 0


def test_missing_token_summary():
    summary = at.summarize(
        [row(input_tokens=None, output_tokens=None)],
        ["model"]
    )[0]

    assert summary["total_input_tokens"] is None
    assert summary["total_output_tokens"] is None
    assert summary["input_token_records"] == 0
    assert summary["output_token_records"] == 0


def test_truncation_rate():
    rows = [
        row(truncated=True),
        row(truncated=False),
    ]

    summary = at.summarize(rows, ["model"])[0]

    assert summary["truncated"] == 1
    assert summary["truncation_rate_pct"] == 50


def test_english_ratio():
    ratios = at.english_ratios([english(), row()])

    assert len(ratios) == 1
    assert ratios[0]["english_relative_ratio"] == 2


@pytest.mark.parametrize("baseline", [0, None])
def test_unavailable_english_baseline(baseline):
    ratios = at.english_ratios([
        english(input_tokens=baseline),
        row(),
    ])

    assert ratios[0]["english_relative_ratio"] is None


def test_missing_english_reference():
    with pytest.raises(ValueError, match="Missing English reference"):
        at.english_ratios([row()])


def test_duplicate_english_reference():
    with pytest.raises(ValueError, match="Duplicate English reference"):
        at.english_ratios([english(), english()])


def test_configurable_exclusion():
    rows = [english(), row()]

    assert at.english_ratios(
        rows, exclude_intents=["INT001"]
    ) == []


def test_no_hardcoded_exclusion():
    rows = [
        english(intent_id="INT004"),
        row(intent_id="INT004"),
    ]

    assert len(at.english_ratios(rows)) == 1


def test_model_specific_english_reference():
    rows = [
        english(model="model_a", input_tokens=10),
        english(model="model_b", input_tokens=20),
        row(model="model_a", input_tokens=20),
        row(model="model_b", input_tokens=20),
    ]

    ratios = at.english_ratios(rows)

    assert ratios[0]["english_relative_ratio"] == 2
    assert ratios[1]["english_relative_ratio"] == 1


def test_empty_csv_rejected(tmp_path):
    path = tmp_path / "empty.csv"

    with pytest.raises(ValueError, match="No analysis rows"):
        at.write_csv(path, [])

    assert not path.exists()