# Three-Model Pilot Benchmark Findings

Date: 2026-12-21

## 1. Experimental Objective

Evaluate multilingual LLM performance and establish routing baselines across language, prompt form, response quality, latency and token consumption.

## 2. Experimental Methodology

- Dataset: 50 prompts representing five underlying intents.
- Languages: English, Hindi, Tamil and Telugu.
- Forms: English, native script, Romanized and code-mixed.
- Tasks: chat, factual, summarization, translation and reasoning.
- Models: Gemini 3.1 Flash-Lite, Gemma 3 4B and Qwen3 8B.
- Execution: Gemini through cloud API; Gemma and Qwen locally through Ollama on CPU.
- Total evaluated responses: 150.
- Repetitions: one per prompt per model.
- Evaluation: automated LLM judge using rubric version 1.0.
- Human evaluation: pending.

## 3. Overall Model Performance

| Metric | Gemini | Gemma | Qwen |
|---|---:|---:|---:|
| Responses | 50 | 50 | 50 |
| Technical success (%) | 100 | 100 | 100 |
| Judge-assessed quality (%) | 100 | 75.62 | 77.48 |
| Language fidelity (%) | 100 | 80.10 | 89.20 |
| Mean latency (ms) | 1060.24 | 10017.12 | 27608.80 |
| Mean input tokens | 41.92 | 50.92 | 94.40 |
| Mean output tokens | 99.62 | 164.34 | 287.72 |
| Perfect scores | 50 | 23 | 26 |
| Zero scores | 0 | 3 | 0 |
| Truncated responses | 0 | 1 | 8 |

All models achieved technical success on every prompt. However, technical success did not guarantee response quality. Gemma achieved lower mean latency than Qwen while Qwen achieved slightly higher mean quality and language fidelity according to the Gemini judge. Gemini achieved perfect automated scores, subject to potential self-evaluation bias.

## 4. Language-Wise Analysis

| Language | Gemini (%) | Gemma (%) | Qwen (%) |
|---|---:|---:|---:|
| English | 100 | 99.60 | 97.00 |
| Hindi | 100 | 95.80 | 90.93 |
| Tamil | 100 | 58.00 | 69.07 |
| Telugu | 100 | 65.07 | 65.93 |

Gemma achieved higher mean quality in English and Hindi, while Qwen achieved higher mean quality in Tamil and Telugu. These observations motivate language-aware routing but do not establish general model superiority.

## 5. Prompt-Form Analysis

| Form | Gemini (%) | Gemma (%) | Qwen (%) |
|---|---:|---:|---:|
| English | 100 | 99.60 | 97.00 |
| Native script | 100 | 98.67 | 95.40 |
| Romanized | 100 | 45.67 | 51.73 |
| Code-mixed | 100 | 74.53 | 78.80 |

Both local models achieved substantially lower quality on Romanized prompts than native-script prompts. Gemma exhibited an 86 percentage-point difference between Tamil native and Romanized prompts. This motivates testing native-script rewriting, but rewriting benefits have not yet been demonstrated.

## 6. Performance Trade-Offs

Gemma achieved 63.72% lower mean latency and 43.67% lower mean total token consumption than Qwen, with mean quality lower by 1.86 percentage points.

Gemini dominated both local models on the selected quality, latency and token-count metrics. Among local models, neither Gemma nor Qwen dominated the other.

Monetary cost was excluded from Pareto analysis because Gemini cost was unknown. Local recorded API cost was zero, excluding hardware and electricity. Token counts across different tokenizers are descriptive rather than equivalent measures of computational work.

## 7. Routing Strategy Analysis

| Strategy | Quality (%) | Fidelity (%) | Mean latency (ms) |
|---|---:|---:|---:|
| Always Gemini | 100 | 100 | 1060.24 |
| Always Gemma | 75.62 | 80.10 | 10017.12 |
| Always Qwen | 77.48 | 89.20 | 27608.80 |
| Language router | 79.20 | 90.10 | 24496.16 |
| Language-form router | 80.52 | 90.40 | 21013.54 |
| Local oracle | 82.22 | 90.80 | 17812.08 |
| Global oracle | 100 | 100 | 1060.24 |

In this illustrative in-sample replay, the language-form router recorded mean quality 3.04 percentage points higher and mean latency 23.89% lower than always selecting Qwen. These are in-sample replay results using known language and form labels, not independent deployment results.

The local oracle selected Gemma for 25 prompts and Qwen for 25 prompts. Its judge-assessed quality exceeded the strongest fixed local baseline by 4.74 percentage points, although evaluation noise may contribute to this retrospective gap. The oracle uses observed response scores and is not a deployable prediction system.

## 8. Failure Analysis

| Category | Gemini | Gemma | Qwen | Total |
|---|---:|---:|---:|---:|
| Technical failure | 0 | 0 | 0 | 0 |
| Zero quality | 0 | 3 | 0 | 3 |
| Low quality | 0 | 13 | 13 | 26 |
| Truncation | 0 | 1 | 8 | 9 |
| Low language fidelity | 0 | 8 | 1 | 9 |
| Missing evaluation | 0 | 0 | 0 | 0 |
| Unique flagged responses | 0 | 13 | 14 | 27 |

Low quality and low language fidelity use provisional thresholds below 0.50. Categories overlap and must not be summed to calculate unique failures.

Of 150 responses, 27 were flagged, representing 18%. Romanized prompts accounted for 18 of the 27 flagged responses. Tamil and Telugu accounted for 25 of the 27 flagged responses. These patterns motivate targeted language and script improvements.

## 9. Research Findings

- RF01: Technical success alone is insufficient to establish response quality.
- RF02: Local model performance varies across languages and prompt forms in this pilot.
- RF03: Romanized Tamil and Telugu prompts presented substantial challenges for the evaluated local models, based on five prompts per language per model.
- RF04: Gemma achieved lower overall latency and token consumption than Qwen on this pilot.
- RF05: According to the Gemini judge, Qwen achieved higher overall quality and language fidelity than Gemma on this pilot.
- RF06: Retrospective oracle selection suggests complementary local model capabilities, although scoring noise and single-run variability may contribute to the observed gap.
- RF07: In-sample language-form routing produced higher mean quality and lower mean latency than the strongest fixed local quality baseline. This result is illustrative rather than evidence of generalization.
- RF08: On the single reasoning intent in this pilot, both local models recorded their lowest task-level mean quality and highest task-level mean latency.
- RF09: Truncation and language fidelity failures differ across the evaluated local models.
- RF10: Native-script rewriting is a motivated research hypothesis requiring controlled evaluation.

These findings support further investigation of multilingual model routing. They do not establish novelty relative to all existing research or demonstrate generalization beyond this pilot.

## 10. Research Limitations

- The dataset contains only five underlying intents represented by 50 prompt variants.
- Task-level findings rest on one underlying intent per task and cannot establish general task-level performance differences.
- Each model was evaluated once per prompt; run-to-run variability was not measured.
- Gemini was used as both an automated judge and a candidate model, introducing potential self-evaluation bias.
- Independent human evaluation and native-language review remain pending.
- Rule-based routing policies were derived and evaluated using the same pilot dataset.
- Language and form labels were supplied from dataset metadata rather than predicted automatically.
- Cloud API and local CPU latency measurements are not hardware-equivalent comparisons.
- Token counts depend on model-specific tokenizers.
- Gemini monetary cost is unknown; local API cost excludes hardware and electricity.
- Failure thresholds are provisional and have not been independently calibrated.
- The retrospective oracle uses observed scores unavailable before inference and may benefit from evaluation noise.
- ML-based routing, input rewriting, mathematical verification and code verification remain unimplemented.

Future evaluation must use intent-disjoint training, validation and test splits to prevent variants of the same intent from leaking across partitions.

## 11. Reproduction Instructions

Run the analysis from the repository root using the existing Python environment.

### Required input files

- data/prompts/pilot.jsonl
- data/outputs/pilot_run_001.jsonl
- data/outputs/gemma_pilot_001.jsonl
- data/scores/pilot_judge_v1.jsonl
- data/scores/gemma_pilot_001_scores.jsonl

### Analysis implementation

- src/compare_models.py
- tests/test_compare_models.py

The match_records function validates and joins prompts, responses and evaluation scores. The build_reports function constructs analysis tables. The export_reports function writes CSV files without overwriting existing reports.

### Generated reports

Directory: data/analysis/three_model_pilot/

- matched_details.csv
- model_summary.csv
- language_summary.csv
- form_summary.csv
- language_form_summary.csv
- task_summary.csv
- script_summary.csv
- tradeoff_summary.csv
- oracle_summary.csv
- rule_routing_summary.csv
- failure_summary.csv
- failure_details.csv

The export contains 12 CSV files and 276 data rows, including detailed records and aggregated summaries.

### Verification checkpoint

- Comparison tests: 77 passed.
- Full regression suite: 345 passed.
- Saved report filenames and row counts: verified.
- CSV Unicode preservation and overwrite protection: tested.

Reproduction requires access to the original benchmark responses and judge scores, which are retained separately from derived reports.

### Reproduction command

```cmd
python -c "from src.compare_models import load_jsonl,match_records,export_reports; p=load_jsonl('data/prompts/pilot.jsonl'); r=load_jsonl('data/outputs/pilot_run_001.jsonl')+load_jsonl('data/outputs/gemma_pilot_001.jsonl'); s=load_jsonl('data/scores/pilot_judge_v1.jsonl')+load_jsonl('data/scores/gemma_pilot_001_scores.jsonl'); print(export_reports(match_records(p,r,s),'data/analysis/three_model_reproduction'))"
```

The reproduction directory must not already exist.
