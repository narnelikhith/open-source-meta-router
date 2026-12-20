# Pilot Experiment and Preliminary Research Findings

## 1. Experiment Overview

- Project: Open-Source Meta Router for LLMs
- Experiment ID: pilot_run_001
- Experiment date: December 20, 2026
- Dataset size: 50 prompts
- Unique intents: 5
- Languages: English, Telugu, Tamil and Hindi
- Writing forms: English, native, Romanized and code-mixed
- Models evaluated: Gemini Flash Lite and Qwen3 8B
- Total experimental requests: 100
- Repeat index: 0

The pilot investigates multilingual token consumption, inference latency, technical success, truncation and preliminary model-routing behaviour.

## 2. Experimental Results

| Metric | Gemini Flash Lite | Qwen3 8B |
|---|---:|---:|
| Requests | 50 | 50 |
| Successful requests | 50 | 50 |
| Failed requests | 0 | 0 |
| Truncated responses | 0 | 8 |
| Mean final-attempt latency (ms) | 1060.24 | 27608.80 |
| Median final-attempt latency (ms) | 916 | 11667.50 |
| Total input tokens | 2096 | 4720 |
| Total output tokens | 4981 | 14386 |
| Total reported tokens | 7077 | 19106 |
| Known cost records | 0 | 50 |
| Unknown cost records | 50 | 0 |

Technical success does not establish response correctness or completeness.

## 3. Language-Wise Token Consumption

Mean reported input tokens:

| Language | Gemini | Qwen3 |
|---|---:|---:|
| English | 27.80 | 42.80 |
| Hindi | 38.27 | 83.73 |
| Tamil | 46.00 | 107.20 |
| Telugu | 46.20 | 109.47 |

Tamil and Telugu exhibited the highest mean input token consumption and were relatively close in both models within this pilot. The small sample does not support a reliable language ranking.

## 4. Writing-Format Analysis

Mean reported input tokens:

| Form | Gemini | Qwen3 |
|---|---:|---:|
| English | 27.80 | 42.80 |
| Native | 40.07 | 168.27 |
| Romanized | 51.20 | 73.87 |
| Code-mixed | 39.20 | 58.27 |

Gemini and Qwen3 exhibited different token consumption patterns across writing formats. Native Indic prompts consumed fewer input tokens than Romanized prompts in Gemini, whereas Qwen3 exhibited the opposite pattern.

These observations motivate model-specific prompt rewriting experiments.

## 5. English-Relative Token Ratios

The following values represent mean paired input token ratios relative to the corresponding English control within the same model.

| Language | Form | Gemini | Qwen3 |
|---|---|---:|---:|
| Hindi | Code-mixed | 1.2319 | 1.2808 |
| Hindi | Native | 1.1059 | 2.6737 |
| Hindi | Romanized | 1.4369 | 1.5234 |
| Tamil | Code-mixed | 1.3160 | 1.3150 |
| Tamil | Native | 1.2379 | 3.8087 |
| Tamil | Romanized | 1.9195 | 1.7507 |
| Telugu | Code-mixed | 1.2676 | 1.2808 |
| Telugu | Native | 1.5471 | 4.0630 |
| Telugu | Romanized | 1.5981 | 1.5589 |

Total valid paired comparisons: 72.

Missing ratios: 0.

The identical reported Qwen3 Hindi and Telugu code-mixed ratios of 1.2808 were independently verified from the original records. Their unrounded means were 1.2807919451 and 1.2807971014 respectively.

INT004 was excluded because the English and Indic prompts requested different translation target languages.

Each reported group contains four matched intents. These ratios are descriptive preliminary measurements, not statistically generalizable estimates. No statistical significance or reliable language ranking is claimed.

## 6. Offline Router Replay

Three routing policies were evaluated using previously recorded experimental results.

| Metric | Rule Router | Always Gemini | Always Qwen3 |
|---|---:|---:|---:|
| Requests | 50 | 50 | 50 |
| Technical success rate | 100% | 100% | 100% |
| Truncated responses | 7 | 0 | 8 |
| Mean final-attempt latency (ms) | 20364 | 1060 | 27609 |
| Median final-attempt latency (ms) | 6763.5 | 916 | 11667.5 |
| Unknown cost records | 15 | 50 | 0 |
| Missing records | 0 | 0 | 0 |

The illustrative rule-based policy selected Gemini for 15 prompts and Qwen3 for 35 prompts.

The router detects writing script rather than semantic language. All 15 native-script prompts were assigned to Gemini, while the 15 Romanized, 15 code-mixed and five English prompts were assigned to Qwen3. The routing distribution and replay measurements were independently reproduced.

Compared with the always-Qwen3 baseline, the rule-based router reduced mean latency by approximately 26.24%.

However, always-Gemini performed better than the rule-based router on the measured latency and truncation metrics.

The rule-based router is not a trained or optimized machine-learning model.

## 7. Truncation Analysis

Qwen3 produced eight truncated responses:

- Native: 1 out of 15
- Romanized: 6 out of 15
- Code-mixed: 1 out of 15
- English: 0 out of 5

Romanized prompts accounted for 75% of Qwen3 truncations.

Qwen3 latency by truncation status:

| Metric | Truncated | Non-truncated |
|---|---:|---:|
| Responses | 8 | 42 |
| Mean final-attempt latency (ms) | 90420.88 | 15644.60 |
| Median final-attempt latency (ms) | 93417 | 7566 |
| Mean output tokens | 1024 | 147.48 |

Truncated responses exhibited approximately 5.78 times higher mean latency. This association helps explain the overall mean-median latency difference but does not establish causation.

Lower input token consumption does not necessarily imply lower output token consumption or improved response completeness.

## 8. Software Verification

The automated test suite produced the following results:

| Component | Passing Tests |
|---|---:|
| Dataset validator | 22 |
| Experiment runner | 31 |
| Result inspector | 29 |
| Router prototype | 88 |
| Token analysis | 24 |
| Total | 194 |

The corrected V2 and V3 analysis reports were verified to be byte-identical across all six CSV files.

## 9. Reproduction Commands

Inspect the completed pilot:

```cmd
python src/inspect_run.py --run-id pilot_run_001
```

Replay the rule-based routing policy:

```cmd
python src/router_proto.py --prompts data/prompts/pilot.jsonl --results data/outputs/pilot_run_001.jsonl --default qwen3_8b --map te=gemini_flash_lite --map ta=gemini_flash_lite --map hi=gemini_flash_lite
```

Generate corrected token analysis reports in a new directory:

```cmd
python src/analyze_tokens.py --prompts data/prompts/pilot.jsonl --results data/outputs/pilot_run_001.jsonl --out-dir data/analysis/pilot_reproduction --exclude-intent INT004
```

Run automated tests:

```cmd
python -m pytest -q
```

## 10. Research Limitations

- The pilot contains only five underlying intents.
- The dataset is machine-generated and requires native-speaker verification.
- Response quality has not yet been evaluated.
- Gemini monetary cost is unavailable.
- Local API cost excludes hardware and electricity expenses.
- Local and cloud latency measurements reflect different execution environments.
- Token counts depend on model-specific tokenizers and provider accounting.
- Gemini input tokens are obtained from prompt_token_count, while Ollama input tokens are obtained from prompt_eval_count. The reported English means differ between Gemini (27.8) and Qwen3 (42.8). Tokenizer differences and possible internal formatting or template overhead may contribute to this difference. Exact overhead has not been isolated.
- Recorded latency represents the final request attempt.
- The script-based routing policy is illustrative and has not been independently optimized.
- English-relative comparisons exclude the non-equivalent translation intent.
- The original V1 analysis contains unsuitable translation comparisons and must not be used for paired research conclusions.

## 11. Preliminary Conclusion

The pilot establishes a functional multilingual experimental pipeline, offline routing prototype and reproducible token analysis process.

The observed differences in token consumption across models and writing formats motivate further investigation of model-specific routing and prompt rewriting.

Future work will focus on quality evaluation, native-speaker verification, dataset expansion, additional model integration and machine-learning-based routing.

The current findings do not establish improvements in response quality, monetary savings or superiority over the best single-model baseline.