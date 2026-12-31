# Semantic leakage screening and triage

## Evidence and scope

The owner supplied an actual local execution report and three embedding caches
from the pinned multilingual-e5-small model. This follow-on analysis recomputed
similarities from those vectors, not fresh model inference. Cache keys,
ordered IDs, shapes, norms, token lengths and matrix checksums were matched
to the report and current dataset/configuration. This provides reproducible
post-processing, not independent authentication of the original inference.
The evidence snapshot is recorded in
`data/reviews/embedding_triage_summary.json`, including the report hash,
model revision, configuration and vector matrix hashes. The dataset remains
unchanged at SHA-256
`6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406`.

## Findings

The supplied vectors reproduce 640,800 cross-split prompt comparisons and
432 directed translation-payload representation comparisons, with 6,408
distinct cross-split intent pairs overall. No threshold boundary differences
were observed and the supplied report records no truncation. There are
3,176 embedding candidate intent pairs (the three payload candidates are
also full-prompt candidates), 136 concept candidates, 111 overlapping and
25 concept-only: 3,201 in the union. Of the 3,176 maximum-score full-prompt
witnesses, 3,035 (95.56%) compare two Romanized variants. The full threshold
0.881887 was selected on 42 positive and 39 negative development anchors;
balanced accuracy is 69.51%, recall 59.52%, specificity 79.49%.
The payload threshold has perfect in-sample classification on only seven
positive and twelve negative anchors. Neither evaluation is an independent
test of leakage detection.

Cross-split matched-view scores at the original threshold:

| View | Pairs |
|---|---:|
| English controls | 51 |
| Native median across Hindi/Tamil/Telugu | 240 |
| Romanized median across Hindi/Tamil/Telugu | 2,173 |
| Code-mixed median across Hindi/Tamil/Telugu | 387 |
| Median of ten matching variants | 318 |

These are descriptive, not separately calibrated thresholds. The within-intent
screen flags 2,523 of 6,750 comparisons across 127 of 150 intents below the
full threshold; low scores may reflect representation limitations rather than
meaning drift. Instruction-only translation similarity is also high for different
targets (median 0.8884); identical instruction templates must not be treated as
duplicated translation content.

## Review priorities and targeted evidence

The queue retains every pair, including all prior concept and embedding
candidates. Each record contains corresponding variant scores, language/form
medians, maximum full and payload scores and selection reasons. Top 65 pairs
per diagnostic view (ceiling of 1% of 6,408; deterministic ID tie-break) help
order work. P1 includes concept or payload evidence or high English control
scores/ranks; P2 includes multiple corroborating non-Romanized rank/threshold
views; P3 retains other original candidates or top-ranked pairs; P4 holds
remaining comparisons. These levels are scheduling priorities, not severity
findings or independent evidence.

| Priority | Count |
|---|---:|
| P1 | 189 |
| P2 | 225 |
| P3 | 2,787 |
| P4 | 3,207 |

The separate `embedding_control_review.json` contains 60 AI-assisted
comparisons: all 51 English controls above the threshold, six additional
top-eight full-prompt pairs not already included, and three payload comparisons.
Each English assessment compares concrete task requirements and is bound
to the full control records by canonical record hashes. Payload assessments
include source text witnesses. The reviewed views have distinct requirements;
this does not rule out mistranslation or shared problem families in other
variants, nor establish final split suitability. For example parity versus
primality is related but requests a different predicate; the three payload
matches have different actions, objects or deadlines.

All 6,408 queue statuses remain unadjudicated for final leakage decisions.
The confirmed leakage count is unknown, not zero. The historical review
coverage report is unchanged; no independent human verification is claimed.
No dataset modifications, resplitting, or freezing were performed.

## Reproduction

With the previous embedding audit patch applied and its actual local report
and caches preserved, from the repository root:

```cmd
python -m src.triage_embeddings
python -m pytest tests/test_embedding_triage.py -q
python -m pytest -q
```

The default inputs are `runs/embedding_audit/report.json` and
`runs/embedding_audit/cache/`. To use other locations, specify `--report`
and `--cache-dir`; `--out-dir` changes the output directory. The output
`summary.json` and `review_queue.json` remain in ignored runs storage.
Missing or inconsistent caches fail rather than triggering model inference.
No raw embeddings or private annotations should be committed.
Synthetic regression fixtures verify binding, failure handling, candidate
recomputation and priority behavior; they do not test actual inference.

## Remaining work

Resolve priority pairs with variant-level evidence and task-specific duplicate
definitions; examine high-priority within-intent inconsistencies, then
adjudicate existing correction proposals and re-audit any revised candidate.
The matched views share one encoder; Romanized performance is especially
uncertain. No evidence of independent human review, a validated leakage
threshold across all languages, or complete semantic equivalence exists.
Do not freeze the dataset or present model-routing performance claims yet.
