# Gnani Evon v3.5 — integration pilot results

Date: 2027-01-01. Run: `gnani_pilot_001`. Owner-confirmed implementation
commit: `8e25e93` (924 regression tests passed on Windows).

## Scope and verification

The owner supplied the actual JSONL result file from the first ten
requests using `configs/gnani_pilot.yaml`. All ten expected INT001 prompt
IDs, unique run keys, result schemas and settings hashes were verified
against the local original pilot dataset and recorded configuration.
The source report byte fingerprint and detailed aggregated/per-form
measurements are preserved in
[`data/reviews/gnani_pilot_summary.json`](../data/reviews/gnani_pilot_summary.json).
The source result file remains private under the ignored
`data/outputs/` directory. No new API requests were made for analysis.

- One easy training-split chat intent (greeting and fatigue), four
  languages, ten forms, one repeat.
- Model identifier reported: `evon-v3.5`. Profile: thinking disabled.
  Temperature 0, maximum output 256 tokens, timeout 60 seconds, no retries.
- Success: 10/10, zero failures, zero truncations and zero retries.
- Every finish reason was `stop`. No time-to-first-token measurement.

## Measured token use and latency

| Metric | Total | Mean | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|---:|
| Input tokens | 1,436 | 143.6 | 142.5 | 137 | 152 |
| Output tokens | 498 | 49.8 | 50.5 | 25 | 86 |
| Request latency (ms) | 15,204 | 1,520.4 | 846 | 589 | 4,008 |

Total reported tokens: **1,934** (mean 193.4 per request).
Latency is the recorded end-to-end request duration, including network
time; the sum is not the entire experiment's wall time.

| Input form | Input tokens | Output tokens | Latency (ms) | Observed output |
|---|---:|---:|---:|---|
| English | 137 | 25 | 589 | English |
| Telugu native | 141 | 62 | 3,357 | Native Telugu |
| Telugu Romanized | 146 | 86 | 847 | Romanized Telugu |
| Telugu code-mixed | 142 | 39 | 766 | Native Telugu |
| Tamil native | 139 | 58 | 845 | Native Tamil |
| Tamil Romanized | 152 | 49 | 2,488 | Native Tamil |
| Tamil code-mixed | 141 | 25 | 4,008 | English |
| Hindi native | 144 | 52 | 1,081 | Native Hindi |
| Hindi Romanized | 151 | 53 | 633 | Native Hindi |
| Hindi code-mixed | 143 | 49 | 590 | Native Hindi |

The three Romanized inputs averaged 149.67 reported input tokens versus
141.33 for their native-form counterparts (5.9% more). The English control
used 137. These are paired observations for one intent only. Provider
reported input tokens can include template and other overhead. They
cannot establish general tokenization efficiency or predict the benefit
of rewriting.

## Preliminary qualitative observations

All ten responses address the greeting and fatigue with appropriate
supportive conversation in this AI-assisted descriptive inspection.
Telugu Romanized retains Latin-script Telugu, though some expressions
are less natural. Native Tamil is conversational. Romanized Tamil and
Hindi are understood but answered in their native scripts. Telugu-English
and Hindi-English inputs produce native Indic outputs. The Tamil-English
input produces English; the request is still understood, but the Indic
component is not carried into the answer.

Nine of ten responses use the dataset-labelled input language (treating
the three mixed inputs as their Indic language for this diagnostic).
Five of ten mirror the input form as labelled. These are **not** rubric
accuracy or language-fidelity scores: INT001 does not explicitly require
an output script, and a code-mixed prompt can appropriately receive a
single-language response. Retain these observations for later rewrite
and output preference experiments, rather than penalizing automatically.

The task has no reference answer and only one independent intent. No
numerical quality score, independent human review, judge calibration,
factual/reasoning/mathematics/coding evaluation, model ranking, or
generalized accuracy estimate has been established.

## Credits and costs

Owner-reported starting account balance was 5,000.00 credits; current
displayed balance after the pilot was 4,999.81 credits. The 0.19 credit
difference includes earlier playground and API requests. There is no
immediately pre-run balance, so exact pilot credit expenditure and USD
cost are unknown. All result records correctly contain null USD cost.
Account-level credits are not a dollar-price benchmark.

For subsequent authorized runs, capture immediate before/after balances
with the same account, no other requests, documented billing units,
and the dashboard's display precision. Do not infer a per-token rate
from this cumulative account balance.

## Decision and follow-up

Retain Gnani as a candidate for BM01 because the actual provider adapter
and the basic multilingual input pathway work. Do not promote it to
default or assert outperforming other providers. The script-selection
behavior is directly relevant to RW01/RW02: later matched testing can
separate input rewrite from desired output language and script.

Resume the pending corrected dataset embedding run and semantic
adjudication before finalizing dataset quality. Then calibrate scoring
and plan a task- and split-aware pilot, with controlled settings,
verified pricing and explicit expenditure approval. Do not send all
1,500 benchmark prompts yet. Preserve this run and the earlier evidence.
