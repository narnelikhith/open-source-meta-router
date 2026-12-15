# Dataset and Results Schema

This file defines how the dataset and experiment results are stored. All data files use UTF-8 encoded JSONL, with one record per line. Missing values are written as `null`. Raw model outputs are never edited after they are saved.

## 1. Prompt Dataset

Stored in `data/prompts/`. Each record has these fields.

| Field | Type | Description |
|---|---|---|
| intent_id | string | Links all renderings of the same meaning, e.g. `INT001` |
| prompt_id | string | Unique ID, e.g. `INT001_te_romanized` |
| language | enum | `te`, `ta`, `hi`, `en` |
| form | enum | `native`, `romanized`, `codemixed`, `english` |
| task | enum | `chat`, `factual`, `summarize`, `translate`, `reasoning` |
| difficulty | enum | `easy`, `medium`, `hard` |
| text | string | The prompt text |
| reference | string or null | Expected answer or reference text, if one exists |
| reference_type | enum | `exact`, `short_answer`, `translation`, `none` |
| provenance | enum | `human`, `machine`, `machine_human_edited`, `external_dataset` |
| source_prompt_id | string or null | Prompt this one was derived from |
| transliteration_tool | string or null | Tool used if the text was transliterated |
| source_license | string or null | License of reused third-party material |
| split | enum | `train`, `val`, `test` |

Rules:
- Every `prompt_id` is unique.
- All prompts with the same meaning share one `intent_id`.
- All renderings of an intent share one `split`, so no intent appears in more than one split.
- English prompts use `form = english`.

## 2. Model Results

Stored in `data/outputs/`. One record per prompt, model, and repeat.

| Field | Type | Description |
|---|---|---|
| run_id | string | ID of the experiment run |
| prompt_id | string | Prompt that was evaluated |
| model_name | string | Model identifier |
| model_version | string or null | Version or API date |
| repeat_index | integer | 0 for the main run |
| timestamp | string | ISO 8601 time of the call |
| temperature | number | Sampling temperature |
| max_output_tokens | integer | Output limit |
| settings_hash | string | Hash of all settings, used for caching |
| input_tokens | integer | Input tokens reported by the API |
| output_tokens | integer | Output tokens reported by the API |
| cost_usd | number | Computed from the dated price table in `configs/` |
| latency_ms | number | Total response time |
| time_to_first_token_ms | number or null | Time to first token, if streamed |
| finish_reason | string | Why generation stopped |
| retry_count | integer | Number of retries |
| error_code | string or null | Error identifier |
| raw_output | string | Complete model response |

Local Ollama models have `cost_usd` set to `0` unless an estimated compute cost is defined in `configs/`. Latency for local and API models is reported separately.

## 3. Quality Scores

Stored in `data/scores/`. One record per answer and scorer, kept separate from results because one answer can have several scores.

| Field | Type | Description |
|---|---|---|
| run_id | string | Run being scored |
| prompt_id | string | Prompt |
| model_name | string | Model |
| scorer | string | `judge_a`, `judge_b`, or `human` |
| score | number | Quality, 0 to 1 |
| language_fidelity | number or null | Answered in the correct language and script, 0 to 1 |
| rationale | string or null | Short explanation |
| timestamp | string | ISO 8601 time |

## 4. Example Prompt Record

```json
{
  "intent_id": "INT001",
  "prompt_id": "INT001_te_romanized",
  "language": "te",
  "form": "romanized",
  "task": "factual",
  "difficulty": "easy",
  "text": "Bharatadesam rajadhani enti?",
  "reference": "New Delhi",
  "reference_type": "short_answer",
  "provenance": "human",
  "source_prompt_id": "INT001_en",
  "transliteration_tool": null,
  "source_license": null,
  "split": "train"
}
```

## 5. Example Results Record

```json
{
  "run_id": "run_001",
  "prompt_id": "INT001_te_romanized",
  "model_name": "model_a",
  "model_version": null,
  "repeat_index": 0,
  "timestamp": "2026-12-15T10:40:00+05:30",
  "temperature": 0,
  "max_output_tokens": 512,
  "settings_hash": "abc123",
  "input_tokens": 15,
  "output_tokens": 8,
  "cost_usd": 0.0001,
  "latency_ms": 850,
  "time_to_first_token_ms": 200,
  "finish_reason": "stop",
  "retry_count": 0,
  "error_code": null,
  "raw_output": "New Delhi"
}
```

## 6. Example Score Record

```json
{
  "run_id": "run_001",
  "prompt_id": "INT001_te_romanized",
  "model_name": "model_a",
  "scorer": "judge_a",
  "score": 0.95,
  "language_fidelity": 1.0,
  "rationale": "Correct answer.",
  "timestamp": "2026-12-15T10:45:00+05:30"
}
```
