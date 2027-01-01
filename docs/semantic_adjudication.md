# Semantic pair review checkpoint

Base: owner-confirmed Git commit `1dd2bd5`. The earlier corrected
embedding verification reproduced all 1,740 vectors' report-derived
scores and the 6,408 cross-split intent-pair queue. This checkpoint adds
AI-assisted semantic comparisons, not a new inference run, a linguistic
certification, or a dataset freeze. The original consolidated and
corrected datasets, manifests and earlier review evidence are unchanged.

## Evidence and reproducibility

- Corrected candidate SHA-256:
  `a16c65781bb4d9e6b5a0ba893fe326b1c4573b27cc05ad803a26ee22691c9849`.
- Corrected review queue SHA-256:
  `57e6d3efcd6a1530662f3fd52035efac25c4dd7753c80c3de5bdd2c0be135383`.
- `configs/semantic_adjudication.json`: authored AI-assisted requirement
  summaries, explicit pair roster and relationship assignments, targeted
  notes and deferred linguistic findings; bound to record fingerprints.
- `data/reviews/semantic_adjudication.json`: reproducible joined evidence,
  including scores, source and reference hashes, disposition and scope.
- `src/adjudicate_semantic_pairs.py`: validates snapshot, queue checksum,
  cross-split universe, priority counts, roster completeness, review type,
  and control/intent context hashes; compares the reproduced report to the
  committed report. No model calls or file writes.
- `tests/test_semantic_adjudication.py`: 11 regression cases, including
  rejection of missing, duplicate, stale and unexpected review evidence.

Run from the repository root with the previously generated corrected queue:

```cmd
python -m src.adjudicate_semantic_pairs --check
python -m pytest tests/test_semantic_adjudication.py -q
python -m pytest -q
```

An alternative queue location may be supplied using `--queue PATH`.
The full queue is a local run artifact; the public evidence records its
checksum rather than committing the cache. The unit tests do not need
that artifact. The full report check does.

## Scope and method

Compare actual English controls and reference meanings rather than
classifying by embedding score. A pair is a content-duplication concern
when the substantive request and required answer are substantially the
same across splits. Shared skills, algorithmic primitives, topics and
templates are not automatically duplicate content; related skill
families are nevertheless a risk to an unseen-skill generalization claim.

All 189 P1 and 225 P2 pairs were considered. The 40 lower-priority
comparisons were selected reproducibly: in each of P3 and P4 take the
eight highest English cosine pairs, then six same-task and six
different-task pairs from the remaining stratum sorted by salted
SHA-256 (seed `ds06-lower-priority-v1`). This mixes score-targeted and
hash-selected checks; it is **not** a statistically representative
sample. The 454 comparisons cover 136 distinct English controls.

| AI-assisted relationship | P1/P2 | Lower sample |
|---|---:|---:|
| Distinct requirements | 24 | 36 |
| Shared task template, distinct required content | 218 | 1 |
| Shared topic or format, distinct required content | 100 | 2 |
| Shared skill, distinct required output or constraint | 72 | 1 |
| Total | 414 | 40 |

The reviewed controls have distinct substantive requirements. This is
a scoped control-level disposition, not a final leakage verdict. No
positive duplicate was identified at that scope; the final number of
confirmed leakage cases is unknown (JSON null, not zero).

For 13 priority pairs, all ten forms of each participating intent were
inspected specifically for the constraints that discriminate the two
requests: 21 unique intent groups, 210 unique records. These observations
include the three translation payload candidates. They are not a complete
multilingual grammar, naturalness or reference re-review. 401 priority
pairs have no new pair-specific multilingual observation in this
checkpoint. 5,954 queue pairs have no pairwise control comparison in
this checkpoint.

## Examples and open scientific risks

- INT061/INT150: frequency counting and first unique character index
  require different outputs, but the same frequency-map helper can
  support both. This is a shared-skill risk, not proof of duplication.
- INT125/INT131: use of least common multiples in different questions
  is a related mathematical skill, not identical required content.
- INT064/INT118: closed interval merging and half-open positive-duration
  scheduling use related interval logic but have different contracts.
- INT030/INT102, INT035/INT107 and INT102/INT105: payload candidates have
  targeted source/reference notes; distinct described content does not
  establish final multilingual clearance.

Twenty-four related-skill pairs (23 priority and one sampled lower pair)
are explicitly flagged for follow-up. These are selected risks, not
exhaustive families. For subsequent experiments, report intent-disjoint
performance as such; do not claim generalization to unseen algorithmic
families. Consider a separate, predeclared family-grouped sensitivity
split, with its own version and metrics, rather than altering the
approved split assignments here.

QA003–QA005 (six Tamil native/Romanized records) retain the existing
nonempty-input wording pending fluent Tamil assessment. QA006 retains
the Telugu phrasing pending fluent consistency review; the evidence
does not establish a necessary reference correction. All four deferred
findings are fingerprinted in the report and no record is edited.

## Remaining gate

All final pair verdicts remain unadjudicated. Finish variant-level
review of remaining priority contexts, check the three payload cases
with fluent reviewers as available, address or explicitly document
deferred wording, and evaluate shared-family sensitivity before making
claims about unseen skills. Extend and document lower-priority review
or explicitly state its sampling limitations. A verified embedding
cache is not evidence that every translation is natural or that a
model has not seen the same skill before.

Independent human verification is not established. Do not change
historical review coverage or use this checkpoint as 1,500 approved
labels. No final freeze or benchmark-wide accuracy claim follows from
these comparisons. The next practical step is targeted multilingual
review and a documented, evidence-bound release decision before the
full model sweep.
