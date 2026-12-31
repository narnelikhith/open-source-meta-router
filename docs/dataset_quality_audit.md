# Consolidated dataset quality audit: screening checkpoint

Baseline: owner-confirmed GitHub commit `71713ba` (797 passing
Windows tests). The local implementation uses the reconstruction of that
commit from the already-validated patches, not an independently fetched
remote commit. The exact full candidate SHA-256 is:

`6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406`.

**Status: audit in progress, not frozen.** The existing JSONL and all
historical datasets, source intents, allocation and reference answers
remain unchanged. No independent human verification is claimed.

## Scope and evidence

| Check | Actual coverage and interpretation |
|---|---|
| Deterministic assembly / full matrix | 150 intent groups, 1,500 rows; every field preserved |
| Prompt-level screening | 1,500/1,500 rows: schema, script, digit-token comparison; fixed translation payload/reference consistency; coding signatures; summary sentence-boundary consistency |
| English control / intent semantics | AI-assisted inspection and content summaries for 150/150 English intent controls; not an independently verified per-row acceptance |
| Detailed linguistic and equivalence review | Targeted observations, **not** completed for every variant; no blanket pass labels |
| Existing technical reference tests | Executed existing suite, plus boundary regression demonstrating a previously untested ambiguity |
| Concept-based cross-split semantic screening | 6,408 intent pairs; 136 shared-concept candidates; 15 individually assessed at English-control level, 121 await adjudication |
| Embedding-based semantic check | Optional offline evaluator implemented; actual multilingual encoder not installed in this environment, so no embedding result or calibrated threshold |
| Historical V3 private source annotations | All 205 retrieved original annotations verified against the public V4 correction ledger and source dataset |
| V4 private review annotations | Owner previously reported 600 complete AI-assisted annotations. The full original JSONL is not present in this workspace. Do not promote the aggregate, partial CSVs or chat summaries into current review coverage. |
| Current fingerprint-bound independent reviews | 0 evidenced |
| Current fingerprint-bound AI-assisted review annotations | 0 in public evidence; fresh assessments must be imported on the current snapshot |

All 1,500 rows receive immutable record fingerprints and explicit
unverified linguistic/semantic/difficulty/reference status. The English
control summaries and concept assignments are AI-authored judgments,
not automatic language translations or proof that each sibling is
equivalent. The detailed 1,500-row report is a screening inventory and
review queue, not a completed linguistic audit. Difficulty labels are
preserved, not empirically calibrated. Code-mixed naturalness and
Romanization are especially subjective. Script heuristics are not
language identification or a grammar checker. A digit-token difference
can be legitimate number spelling: all six flags in INT044 represent
third-seat ordinal words in native and Romanized forms. No correction
is proposed for them.

## Reproduce

Run from the repository root:

```console
python -m src.audit_quality --check
python -m src.consolidate_dataset --check --audit
python -m pytest -q
```

The complete local suite passed **818/818 tests** (797 existing + 21 new).
The clean patch checkout also passed all 21 targeted tests. On Windows
without NumPy, the optional synthetic-vector test is skipped (817 passed
and 1 skipped is acceptable); this is not a real encoder result.

The public reports are reproduced without using private annotation
files. The `--check` mode fails on missing or differing reports and
does not write files. Default mode creates absent reports, refusing
to replace differing ones. JSON metadata is checked semantically to
tolerate Windows line endings; candidate JSONL bytes are pinned.

Files:

- `configs/intent_concept_index.json`: 150 AI-assisted control summaries
  and controlled concept labels.
- `configs/semantic_pair_review.json`: 15 targeted English-control
  assessments of related task families/algorithms.
- `configs/quality_findings.json`: evidence, severity, scope and proposed
  changes; no approvals.
- `data/reviews/full_quality_audit.json`: all row fingerprints, screening
  flags/status, cross-split candidate pairs and open review scope.
- `data/reviews/full_review_coverage.json`: historical record/context
  identity comparison and conservative public evidence counts.
- `data/reviews/full_correction_proposals.manifest.json`: exact before/after
  values for proposed edits, bound to current row fingerprints.
- `src/audit_quality.py` and `tests/test_quality_audit.py`.

## Findings and proposed changes

Severity is a triage label, not a probability of incorrectness.

| ID | Severity | Finding | Proposed action |
|---|---|---|---|
| QA001 | High | INT142 finite-result versus finite-intermediate ambiguity. At c=5e307, existing reference produces infinity though the mathematical result is about 9e307. Negative boundary behaves similarly. | Decide intended numeric domain in all variants. Candidate alternative divides first; test range edges and round-off before applying. |
| QA002 | Medium | INT023 English summary weakens modality by dropping “can” in the source. | Preserve possibility in reference. |
| QA003–005 | Low | INT144/148/154 Tamil native and Romanized nonempty wording is unusually literal. | Consider proposed more idiomatic wording, with fluent review and deliberate test-anchor updates. |
| QA006 | Review required | Two deferred INT025 Telugu stylistic reference proposals. | Do not mistake a stylistic preference for an error. |
| QA007 | Review required | Input form does not explicitly fix response script across most non-translation tasks. | Specify task-aware fidelity in judge rubric; do not change prompts in place. |
| QA008 | Review required | Selected mathematics difficulty labels may not reflect real model difficulty. | Calibrate separately, using training/validation outcomes and not test labels to tune. |
| QA009 | Low (explained) | Six INT044 digit-token differences represent the same ordinal spelled out. | No edit. |

There are 17 specific field-level proposals across 17 rows: ten coding
reference proposals, one summary reference proposal and six Tamil text
proposals. QA001 deliberately reports a conditional technical risk,
not a proof that the original implementation violates an unambiguously
specified domain. The alternative is tested only on representative
inputs, not every possible finite float. The Tamil proposals are
AI-assisted stylistic suggestions, not confirmed errors. No change has
been applied. Systematic scope issues apply to many prompts but are
not counts of defective rows.

## Semantic leakage methodology and limits

The existing lexical/payload audits remain in effect. The new
executed screening compares human-readable AI-authored concept labels
across every **cross-split pair of intent groups** (not 1,500 independent
items). This can flag common solution structures even when surface
strings differ, e.g. interval merging vs appointment overlap, the
frequency-count primitive in a first-unique-character problem, and
LCM in a divisibility counterexample. The 136 candidates have no
calibrated similarity score; some are deliberately broad topical
matches. Of these, 15 have targeted AI-assisted control-level notes
showing related but different constraints. Related algorithm families
may be desirable for measuring generalization; do not silently
relocate test rows. No semantic leakage count is asserted. All 136
remain open for final adjudication, including the 15 with notes.
The 121 others have only screening labels. Untagged paraphrases can
be missed, and this method cannot establish training-data contamination
or cross-language equivalence.

For a stronger second pass, an optional offline encoder interface
uses one embedding per prompt. It verifies correct prompt IDs,
dimension, finite values and the dataset hash, and selects the
maximum cross-split cosine witness per intent pair. The CLI accepts
a JSON object with dataset_sha256, model_id, model_revision and
vectors (object mapping every prompt_id to a numeric array), or
an already-installed local Sentence Transformers directory:

```console
python -m src.audit_quality --check --encoder-dir "C:\models\multilingual-encoder" --threshold 0.85
```

The directory must exist and include a compatible multilingual encoder.
This optional route requires NumPy and sentence-transformers; the
default screening and core tests do not. The code disables Hugging Face
network access, uses CPU and hashes model files. No model weights were
downloaded and no real embeddings were computed during this checkpoint.
The cosine test uses explicitly synthetic vectors only. Threshold 0.85
is a starting candidate-retrieval setting, not tuned or validated.
Review real pair evidence, including translations, before deciding
whether to apply corrections or retain related tasks. For external
vector files the claimed model identity and vector-to-text association
are supplied by the caller, not independently established.

## Review provenance reconciliation

The exact full historical record and a sorted fingerprint of all ten
intent records must match the current candidate to carry historical
evidence as an *unchanged acceptance candidate*. A change in any
sibling, control, reference, split or provenance blocks transfer. This
is intentionally more conservative than comparing prompt IDs or the
CSV source-text hash alone.

| Snapshot | Same full record and context | Changed record | Unchanged row, changed context |
|---|---:|---:|---:|
| V3 | 430 | 63 | 107 |
| V4 | 580 | 2 | 18 |
| V5 | 600 | 0 | 0 |

These counts describe record identity, **not** review coverage. V3's
205 published source decisions were matched to their source IDs.
In the local private check, the full 205 original JSONL annotations
were validated using the existing manifest verifier: 166 accept,
29 accept with corrections, 10 uncertain. Of the 166 accepts, 130
have unchanged full records and context, 30 have changed context,
and 6 have changed records. The 39 non-acceptance annotations
correspond to changed records. The 130 are historical AI-assisted
acceptance candidates only. Neither these nor the 600 unchanged V5
rows are current independent human approvals.

Your private review files stay local. Run on Windows:

```console
python -m src.audit_quality --check --private-annotation-dir private_review/v3_review/annotations --private-annotation-dir private_review/v4_review/annotations
```

Use actual directories if different. Each JSONL annotation must match
the source dataset version and fingerprint, prompt identity, English
control link, original review-row fingerprint, decision rules, and
reviewer type. Exact duplicate annotation IDs are deduplicated; changed
IDs, conflicting latest decisions and mixed reviewer types are
rejected. Effective latest decisions are tracked per source snapshot,
reviewer and prompt. Nonaccepted or incomplete records block promotion
conservatively; a historical acceptance does not become a new
annotation. The optional command prints aggregate reconciliation
only. Do not stage the private files or console logs. Human labels
are not themselves proof of reviewer independence.

## Remaining approval gate

1. Complete row-level assessment for grammar, naturalness,
   script, semantic equivalence, reference accuracy, ambiguity and
   difficulty, with reasoned uncertainty. Compare all ten siblings,
   not isolated variants. Fresh sheet:
   `python -m src.review_dataset export-sheet --dataset data/prompts/multilingual_full_candidate.jsonl --output private_review/full_quality_review.csv`.
   Work in manageable groups (e.g. ten intents, 100 rows per group);
   preserve all source columns and use the existing strict importer.
   Record ambiguity/difficulty observations in issues/notes.
2. Use qualified independent multilingual reviewers where feasible.
   If unavailable, record AI-assisted review with limitations and never
   claim independent human verification. Establish current coverage
   under the exact fingerprint rather than relying on old decisions.
3. Run optional real multilingual embedding screening and adjudicate
   candidates; document threshold selection and false positives.
4. Reconcile proposed corrections into a **new candidate version**
   only after approval, with source/target hashes and regression
   updates. Resolve genuine high-severity problems. Rerun all checks,
   then decide whether remaining uncertainty is acceptable.
5. Freeze only after this approval gate. Do not start the final
   benchmark or tune on the test split now.
