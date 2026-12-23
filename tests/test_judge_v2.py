
import pytest

from src.judge_responses import build_evaluation_data


def translation_prompt():
    return {
        "schema_version": 2,
        "text": "Translate into Hindi:\n\nKnowledge is power.",
        "task": "translate",
        "language": "en",
        "form": "english",
        "instruction": "Translate into Hindi:",
        "source_text": "Knowledge is power.",
        "source_language": "en",
        "target_language": "hi",
        "reference": "ज्ञान ही शक्ति है।",
        "reference_type": "translation",
    }


def candidate_result():
    return {
        "raw_output": "ज्ञान ही शक्ति है।",
        "model_name": "Hidden model",
        "latency_ms": 100,
        "cost_usd": 0,
        "input_tokens": 20,
        "output_tokens": 15,
    }


def test_v2_translation_metadata():
    prompt = translation_prompt()
    data = build_evaluation_data(
        prompt, candidate_result(), "v2"
    )

    for field in (
        "instruction",
        "source_text",
        "source_language",
        "target_language",
    ):
        assert data[field] == prompt[field]

    assert data["input_language"] == "en"
    assert data["target_language"] == "hi"
    assert data["user_prompt"] == prompt["text"]


def test_v2_preserves_blind_evaluation():
    data = build_evaluation_data(
        translation_prompt(), candidate_result(), "v2"
    )

    forbidden = {
        "model_name",
        "latency_ms",
        "cost_usd",
        "input_tokens",
        "output_tokens",
    }

    assert not forbidden.intersection(data)


@pytest.mark.parametrize(
    "field",
    [
        "instruction",
        "source_text",
        "source_language",
        "target_language",
    ],
)
def test_missing_translation_metadata(field):
    prompt = translation_prompt()
    del prompt[field]

    with pytest.raises(ValueError, match=field):
        build_evaluation_data(
            prompt, candidate_result(), "v2"
        )


@pytest.mark.parametrize(
    "value",
    [None, "", "   ", 123, [], {}],
)
def test_invalid_translation_instruction(value):
    prompt = translation_prompt()
    prompt["instruction"] = value

    with pytest.raises(ValueError, match="instruction"):
        build_evaluation_data(
            prompt, candidate_result(), "v2"
        )


@pytest.mark.parametrize(
    "field",
    ["source_language", "target_language"],
)
def test_unsupported_translation_language(field):
    prompt = translation_prompt()
    prompt[field] = "unknown"

    with pytest.raises(ValueError, match=field):
        build_evaluation_data(
            prompt, candidate_result(), "v2"
        )


def test_v1_rejects_schema_v2():
    with pytest.raises(ValueError, match="requires"):
        build_evaluation_data(
            translation_prompt(), candidate_result(), "v1"
        )


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_legacy_translation_compatibility(version):
    prompt = translation_prompt()

    for field in (
        "schema_version",
        "instruction",
        "source_text",
        "source_language",
        "target_language",
    ):
        del prompt[field]

    data = build_evaluation_data(
        prompt, candidate_result(), version
    )

    assert data["task"] == "translate"
    assert "target_language" not in data
    assert data["user_prompt"] == prompt["text"]


@pytest.mark.parametrize(
    "task",
    [
        "chat",
        "factual",
        "summarize",
        "reasoning",
        "math",
        "coding",
    ],
)
def test_v2_non_translation_tasks(task):
    prompt = {
        "schema_version": 2,
        "text": "Example question",
        "task": task,
        "language": "en",
        "form": "english",
        "reference": "Example answer",
        "reference_type": "short_answer",
    }

    data = build_evaluation_data(
        prompt, candidate_result(), "v2"
    )

    assert data["task"] == task
    assert "target_language" not in data
    assert "source_text" not in data


@pytest.mark.parametrize(
    "version",
    ["v0", "v3", "", None],
)
def test_unsupported_protocol(version):
    with pytest.raises(ValueError, match="Unsupported"):
        build_evaluation_data(
            translation_prompt(),
            candidate_result(),
            version,
        )



def test_v2_mock_api_payload():
    import json
    from unittest.mock import MagicMock
    from src.judge_responses import (
        evaluate_response,
        POINT_LIMITS,
    )

    client = MagicMock()
    client.models.generate_content.return_value.text = (
        json.dumps({
            **POINT_LIMITS,
            "rationale": "Mock evaluation",
        })
    )

    config = {
        "model_id": "test-model",
        "temperature": 0.0,
        "max_output_tokens": 2048,
        "scoring_prompt_version": "v2",
    }

    evaluation = evaluate_response(
        client,
        config,
        "Test instructions",
        translation_prompt(),
        candidate_result(),
    )

    payload = json.loads(
        client.models.generate_content.call_args.kwargs[
            "contents"
        ]
    )

    assert payload["target_language"] == "hi"
    assert payload["source_language"] == "en"
    assert "model_name" not in payload
    assert evaluation["score"] == 1.0


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_cli_protocol_preflight(tmp_path, version):
    import json
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]

    prompt = translation_prompt()
    prompt.update(
        intent_id="INT901",
        prompt_id="INT901_en_english",
    )

    result = {
        "run_id": "synthetic_test",
        "prompt_id": prompt["prompt_id"],
        "model_name": "test_model",
        "repeat_index": 0,
        "error_code": None,
        "raw_output": "Example translation",
    }

    prompts = tmp_path / "prompts.jsonl"
    results = tmp_path / "results.jsonl"

    prompts.write_text(
        json.dumps(prompt) + "\n",
        encoding="utf-8",
    )
    results.write_text(
        json.dumps(result) + "\n",
        encoding="utf-8",
    )

    config = (
        "configs/judge.yaml"
        if version == "v1"
        else "configs/judge_v2.yaml"
    )

    output = (
        "data/scores/"
        "ds04_synthetic_preflight_dryrun.jsonl"
    )

    assert not (root / output).exists()

    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.judge_responses",
            "--config", config,
            "--prompts", str(prompts),
            "--results", str(results),
            "--output", output,
            "--dry-run",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )

    if version == "v1":
        assert process.returncode != 0
        assert "Evaluation preflight failed" in process.stderr
    else:
        assert process.returncode == 0, process.stderr
        assert "No API calls made" in process.stdout

    assert not (root / output).exists()
