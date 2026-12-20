import pytest

from src.judge_responses import (
    POINT_LIMITS,
    normalize_scores,
    validate_judge_output,
    is_success,
    build_evaluation_data,
    request_key,
    scoring_key,
)


def valid_output():
    return {
        **POINT_LIMITS,
        "rationale": "Valid response",
    }


def test_maximum_score():
    result = normalize_scores(valid_output())
    assert result["score"] == 1.0
    assert result["language_fidelity"] == 1.0


def test_minimum_score():
    output = dict.fromkeys(POINT_LIMITS, 0)
    output["rationale"] = "Poor response"

    result = normalize_scores(output)

    assert result["score"] == 0.0
    assert result["language_fidelity"] == 0.0


def test_partial_score():
    output = {
        "correctness": 24,
        "relevance_instruction": 20,
        "language": 12,
        "script": 4,
        "completeness": 12,
        "clarity": 8,
        "rationale": "Partial response",
    }

    result = normalize_scores(output)

    assert result["score"] == 0.8
    assert result["language_fidelity"] == 0.8


@pytest.mark.parametrize("field,maximum", POINT_LIMITS.items())
def test_above_maximum(field, maximum):
    output = valid_output()
    output[field] = maximum + 1

    with pytest.raises(ValueError):
        validate_judge_output(output)


@pytest.mark.parametrize("field", POINT_LIMITS)
def test_negative_score(field):
    output = valid_output()
    output[field] = -1

    with pytest.raises(ValueError):
        validate_judge_output(output)


@pytest.mark.parametrize("value", [True, False, 1.5, "10", None])
def test_invalid_score_type(value):
    output = valid_output()
    output["correctness"] = value

    with pytest.raises(ValueError):
        validate_judge_output(output)


@pytest.mark.parametrize("field", [*POINT_LIMITS, "rationale"])
def test_missing_field(field):
    output = valid_output()
    del output[field]

    with pytest.raises(ValueError):
        validate_judge_output(output)


def test_unexpected_field():
    output = valid_output()
    output["unexpected"] = 1

    with pytest.raises(ValueError):
        validate_judge_output(output)


@pytest.mark.parametrize("value", ["", "   ", None, 123])
def test_invalid_rationale(value):
    output = valid_output()
    output["rationale"] = value

    with pytest.raises(ValueError):
        validate_judge_output(output)


@pytest.mark.parametrize("value", [None, [], "text", 123])
def test_invalid_output_object(value):
    with pytest.raises(ValueError):
        validate_judge_output(value)


@pytest.mark.parametrize(
    "error_code,raw_output,expected",
    [
        (None, "Valid answer", True),
        (None, "", False),
        (None, "   ", False),
        (None, None, False),
        (None, 123, False),
        ("API_ERROR", "Answer", False),
    ],
)
def test_technical_success(error_code, raw_output, expected):
    record = {
        "error_code": error_code,
        "raw_output": raw_output,
    }

    assert is_success(record) is expected


def test_model_identity_masking():
    prompt = {
        "text": "Test question",
        "task": "factual",
        "language": "en",
        "form": "english",
        "reference": "Answer",
        "reference_type": "short_answer",
    }

    result = {
        "raw_output": "Answer",
        "model_name": "Hidden model",
        "latency_ms": 100,
        "cost_usd": 0,
        "input_tokens": 10,
        "output_tokens": 20,
    }

    data = build_evaluation_data(prompt, result)

    forbidden = {
        "model_name",
        "latency_ms",
        "cost_usd",
        "input_tokens",
        "output_tokens",
    }

    assert not forbidden.intersection(data)
    assert data["candidate_response"] == "Answer"


def test_request_key():
    record = {
        "run_id": "pilot",
        "prompt_id": "INT001_en_english",
        "model_name": "model_a",
        "repeat_index": 0,
    }

    assert request_key(record) == (
        "pilot",
        "INT001_en_english",
        "model_a",
        0,
    )


def test_scoring_key():
    record = {
        "run_id": "pilot",
        "prompt_id": "INT001_en_english",
        "model_name": "model_a",
        "repeat_index": 0,
        "scorer": "judge_a",
        "scorer_version": "model_version",
        "scoring_prompt_version": "v1",
        "rubric_version": "1.0",
    }

    assert scoring_key(record) == (
        "pilot",
        "INT001_en_english",
        "model_a",
        0,
        "judge_a",
        "model_version",
        "v1",
        "1.0",
    )
    from unittest.mock import MagicMock
    import json

    from src.judge_responses import (
        evaluate_response,
        append_jsonl,
        load_jsonl,
    )

    def mock_evaluation_inputs():
        config = {
            "model_id": "test-model",
            "temperature": 0.0,
            "max_output_tokens": 2048,
        }

        prompt = {
            "text": "What is 2 + 2?",
            "task": "factual",
            "language": "en",
            "form": "english",
            "reference": "4",
            "reference_type": "exact",
        }

        result = {
            "raw_output": "4",
        }

        return config, prompt, result

    def test_mock_judge_success():
        client = MagicMock()

        client.models.generate_content.return_value.text = (
            json.dumps(valid_output())
        )

        config, prompt, result = mock_evaluation_inputs()

        evaluation = evaluate_response(
            client, config, "Test rubric", prompt, result
        )

        assert evaluation["score"] == 1.0
        assert evaluation["language_fidelity"] == 1.0

        client.models.generate_content.assert_called_once()

    def test_mock_judge_invalid_json():
        client = MagicMock()
        client.models.generate_content.return_value.text = "Invalid JSON"

        config, prompt, result = mock_evaluation_inputs()

        with pytest.raises(json.JSONDecodeError):
            evaluate_response(
                client, config, "Test rubric", prompt, result
            )

    def test_mock_judge_empty_response():
        client = MagicMock()
        client.models.generate_content.return_value.text = ""

        config, prompt, result = mock_evaluation_inputs()

        with pytest.raises(ValueError):
            evaluate_response(
                client, config, "Test rubric", prompt, result
            )

    def test_mock_judge_invalid_scores():
        client = MagicMock()

        output = valid_output()
        output["correctness"] = 100

        client.models.generate_content.return_value.text = (
            json.dumps(output)
        )

        config, prompt, result = mock_evaluation_inputs()

        with pytest.raises(ValueError):
            evaluate_response(
                client, config, "Test rubric", prompt, result
            )

    def test_mock_judge_api_failure():
        client = MagicMock()

        client.models.generate_content.side_effect = (
            RuntimeError("Simulated API failure")
        )

        config, prompt, result = mock_evaluation_inputs()

        with pytest.raises(RuntimeError):
            evaluate_response(
                client, config, "Test rubric", prompt, result
            )

    def test_jsonl_append_and_read(tmp_path):
        path = tmp_path / "scores.jsonl"

        first = {"score": 0.8}
        second = {"score": 0.9}

        append_jsonl(path, first)
        append_jsonl(path, second)

        assert load_jsonl(path) == [first, second]

    def test_jsonl_invalid_record(tmp_path):
        path = tmp_path / "invalid.jsonl"
        path.write_text("Invalid JSON", encoding="utf-8")

        with pytest.raises(ValueError):
            load_jsonl(path)

    def test_jsonl_unicode_preservation(tmp_path):
        path = tmp_path / "scores.jsonl"

        record = {
            "rationale": "తెలుగు தமிழ் हिन्दी",
            "score": 0.9,
        }

        append_jsonl(path, record)

        assert load_jsonl(path) == [record]