# Semantic screening of the corrected dataset

The parent embedding audit at the owner-confirmed `ab373b7` checkpoint and
the corrected dataset at `8206d5a` are preserved. This follow-on adds a
separate entry point; the original audit and triage scripts, model configuration,
reports, and dataset are not edited.

## Inputs and lineage

- Parent dataset SHA-256:
  `6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406`.
- Corrected dataset SHA-256:
  `a16c65781bb4d9e6b5a0ba893fe326b1c4573b27cc05ad803a26ee22691c9849`.
- Parent report and three cache matrices are validated against the committed
  triage summary, including the report's exact byte hash, encoder source,
  model weights, configuration, cache keys, shapes, IDs and matrix digests.
  The parent report and caches are local run artifacts, not tracked in Git.
- The deterministic correction manifest changes 11 records and 21 fields.
  INT023 has a reference-only change. INT142 has ten prompt-text changes;
  its revised temperature domain and reference must be reviewed in context.
- The existing 136 concept-based candidates are a historical baseline only.
  They are not recomputed concept judgments for the corrected dataset.

| Embedding view | Total inputs | Exact parent reuse | New encoding |
| --- | ---: | ---: | ---: |
| Full prompt | 1500 | 1490 | 10 |
| Translation instruction | 200 | 200 | 0 |
| Unique translation payload | 40 | 40 | 0 |
| Total | 1740 | 1730 | 10 |

Reuse requires the same ordered IDs, metadata and exact text. The run also
requires the original pinned model and tokenizer bytes, package versions,
Python version and recorded OS platform. Run on the original machine and
environment. A runtime mismatch fails closed; do not bypass it. Restore the
original environment or design a separate full recomputation if necessary.

## Run on Windows

Use the project's existing virtual environment. If the original pinned
model is not cached locally, follow the installation and preparation steps
in [embedding audit](embedding_audit.md), then restore the original report
and cache. Do not regenerate the old report in place: the original bytes
are bound to the reviewed triage summary.

From the repository root:

```cmd
python -m src.audit_corrected_embeddings --check
python -m src.audit_corrected_embeddings --run
python -m pytest tests/test_corrected_embedding_audit.py -q
```

The first command verifies the snapshots and actual parent caches, without
loading the model or writing output. The second runs offline CPU inference
on ten changed full-prompt inputs only, then recomputes similarity matrices,
anchor calibration, within-intent summaries, cross-split screening and
priority ordering on the corrected snapshot. It verifies the new serialized
cache before publishing. A successful run cannot overwrite an existing
corrected output directory.

Default parent inputs are `runs/embedding_audit/report.json` and
`runs/embedding_audit/cache/`. Explicit `--parent-report` and
`--parent-cache-dir` options allow pointing to preserved copies of those
same artifacts. A different report or cache snapshot is rejected.

## Output

All files are written under the separate ignored
`runs/embedding_audit_corrected/` directory only on successful completion:

- `configuration.json`: corrected snapshot and historical concept lineage.
- `report.json`: encoder identity, per-view matrix hashes, inference/reuse
  counts, tokenizer lengths, calibration and similarity results.
- `cache/`: three corrected-snapshot-bound matrices.
- `summary.json`: recomputed triage statistics (legacy fields named
  "original" refer to the corrected input report within this summary).
- `review_queue.json`: all cross-split intent pairs and current priorities.
- `comparison.json`: all 6,408 cross-split intent pairs, fixed-parent-cutoff
  and recalibrated additions/removals, score deltas, priority transitions,
  and the 13 previously prioritized pairs touching revised contexts.

The prior priority evidence is retained even for pairs whose score declines.
A change in cutoff can change membership without changing an embedding.
The corrected report includes both diagnostic comparisons rather than
confusing those effects. Reference-only INT023 changes affect review
context without being visible to the prompt encoder.

## Tests and limitations

Regression tests cover the deterministic change plan, exact vector reuse,
parent immutability, runtime binding, invalid matrices, metadata mismatches,
and reference-only context changes. A local development integration test
ran the complete analysis/publication path with the supplied actual parent
cache and synthetic vectors in place of inference for ten changed inputs.
That test ran in a disposable directory: the synthetic result is not a
research artifact. Actual corrected model inference is pending owner
execution, and no corrected similarity or candidate counts are claimed.

The parent cache check validates consistency with the supplied report,
not the origin of the vectors independently. New batches can produce
floating-point variation due to padding and hardware. The same provisional,
AI-assisted development anchors are reused, not independently calibrated.
Neither cosine similarity nor priority proves leakage, absence of leakage,
linguistic correctness or equivalent task constraints. The historical
control screen is not exhaustive variant-level adjudication. No independent
human verification, final leakage verdict or dataset freeze is claimed.

## Actual corrected run verification (1 January 2027 IST)

The owner supplied all five JSON reports and all three corrected NPZ caches.
The previous pending-inference note describes the development checkpoint,
not the latest run. The read-only verifier recomputed the complete numerical
report, queue and comparison from those supplied matrices and the verified
parent matrices. No inference was repeated and no paid API was used.
All 1,740 inputs match their snapshot IDs and cache digests; 1,730 rows'
vector values and token lengths exactly match the parent, while precisely
the ten INT142 rows differ. No input exceeded the configured length limit.
All report comparisons reproduce within the existing 1e-9 tolerance.

```cmd
python -m src.verify_corrected_embedding_results
```

The command uses the existing parent and corrected run directories, or the
explicit `--parent-dir` and `--corrected-dir` options. It checks the
five original report byte hashes against
`data/reviews/corrected_embedding_verification.json`. Keep the original
files; regenerated or reformatted JSON must not replace this evidence.
The NPZ matrices, raw run reports and private review history stay outside Git.
The saved compact evidence includes control fingerprints, not human labels.

| Result | Parent | Corrected |
| --- | ---: | ---: |
| Full-prompt candidate intent pairs | 3176 | 3173 |
| Payload candidate intent pairs | 3 | 3 |
| P1 | 189 | 189 |
| P2 | 225 | 225 |
| P3 | 2787 | 2784 |
| P4 | 3207 | 3210 |

All 414 priority IDs and their levels are unchanged. At the unchanged
full-prompt threshold of approximately 0.881887, three pairs with INT142
drop below cutoff (INT009, INT083, INT131); no new candidates appear.
All 6,408 cross-split intent pairs and 640,800 full-prompt comparisons
remain in scope. Payload screening covers 432 comparisons. No decrease
in cosine is clearance.

A targeted AI-assisted meaning comparison of the three flagged payload
pairs found distinct requests: window closing versus parcel collection
(INT030/INT102), lost ID versus delivery-address changes (INT035/INT107),
and parcel collection versus a bus-stop meeting (INT102/INT105).
The three comparisons use actual source/reference fields and shared
payload consistency across the variants, not an independent translation
review of all instructions. The 13 priority pairs touching revised
INT142 were rechecked at English-control level: they share coding
boilerplate but the required functions differ. All 16 targeted notes are
bound to current controls, and the other 398 priority pairs have no new
targeted note in this checkpoint. Historical control notes are retained,
not automatically upgraded to final decisions. All 414 priority pairs
still require disposition under the chosen leakage policy, including
variant-level evidence where relevant.

The original provisional calibration achieved 69.51% balanced accuracy
(25 true positives of 42, 31 true negatives of 39). Romanized matches
are particularly susceptible to high cross-intent scores; neither a
single cutoff nor a high score proves duplicate intent. The cache
verification confirms consistency with the reported owner execution,
not independent proof of model inference or human linguistic quality.
The corrected candidate remains unfrozen and no confirmed leakage count
is asserted.
