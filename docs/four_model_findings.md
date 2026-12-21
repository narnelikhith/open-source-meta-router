# Four-Model Pilot Research Findings

## 1. Experimental Scope

50 prompts representing five underlying intents across English, Telugu, Tamil and Hindi. Four candidate models generated 200 responses, all evaluated by one automated judge.

## 2. Model Performance

| Model | Quality (%) | Fidelity (%) | Mean latency (ms) | Mean tokens |
|---|---:|---:|---:|---:|
| Gemini Flash-Lite | 100 | 100 | 1060.24 | 141.54 |
| Gemma 3 4B | 75.62 | 80.10 | 10017.12 | 215.26 |
| Qwen 3 8B | 77.48 | 89.20 | 27608.80 | 382.12 |
| Gemma 4 E4B | 97.60 | 98.10 | 37141.88 | 571.56 |

## 3. Local Oracle Findings

The retrospective local oracle achieved 98.44 percent judge-assigned quality with mean latency of 21386.34 ms and mean token consumption of 341.12. Compared with always selecting Gemma 4, this represents a 0.84 percentage-point quality improvement, approximately 42.42 percent lower latency and 40.32 percent fewer reported tokens.

Oracle selections: Gemma 3 = 15, Qwen 3 = 13, Gemma 4 = 22.

## 4. Pareto Analysis

Gemini dominates the measured global comparison under the selected quality, latency and token metrics. All three local models are Pareto-optimal within the local comparison.

## 5. Multilingual Findings

Gemma 4 achieved 98.13 percent quality on Romanized prompts, compared with 51.73 for Qwen 3 and 45.67 for Gemma 3. These are preliminary observations from a small pilot dataset.

## 6. Reproducibility

Twelve four-model CSV reports containing 360 data rows were exported. All twelve reproduced reports were byte-identical under SHA-256 comparison. All twelve original three-model reports were also reproduced byte-identically after the software changes.

## 7. Limitations

- Automated judge self-evaluation bias remains possible.
- Independent human validation remains pending.
- The pilot contains only five underlying intents.
- The oracle uses retrospective knowledge and is not a deployed router.
- Different tokenizers and execution configurations limit direct comparisons.
- Local hardware and electricity costs are excluded.
- Gemini API cost is unknown, not zero.
- Report reproducibility does not establish inference reproducibility.
- Gemma 4 uses LM Studio with reasoning behaviour not explicitly controlled.
- GPU acceleration remains unresolved; local CPU inference was used for Gemma 4.
- Held-out routing evaluation remains pending.

## 8. Conclusion

The pilot demonstrates potential for quality-aware local model selection. A learned router must be trained and evaluated on a larger intent-disjoint dataset before claiming actual routing improvements.
