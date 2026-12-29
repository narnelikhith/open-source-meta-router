# DS06 linguistic review checkpoint

## Scope and review provenance

The v2 candidate contained 600 prompts derived from 60 intents covering English,
Hindi, Tamil and Telugu. All 600 received an AI-assisted assessment in a
fingerprint-bound review sheet (reviewer REV_901); 532 were accepted and 68
were accepted with proposed corrections. This is review coverage, not
measured dataset accuracy or independent human agreement. The review is
preliminary and the resulting v3 candidate is not a frozen benchmark.

The 68 accepted-with-corrections records have now been changed in a new
versioned source-intent file and deterministically regenerated dataset. There
are 56 prompt-text adjustments and 22 reference adjustments, with 10 records
receiving both. The 68 records span 16 intents. The preceding v1 and v2 files
are preserved. Every prompt ID, intent ID, task, form, language, difficulty,
split, schema field and provenance field is unchanged.

Machine provenance and `unreviewed` status remain on all records. This
reflects the absence of completed independent native-speaker review on v3.
The source correction decisions are recorded with `ai_assisted` review type
in `data/reviews/ds06_v3_corrections.csv`. They are candidate-only changes,
not human approvals.

## Corrections

- Preserve the intended concepts in translated factual and summarization
  prompts, including affordable fares, compost, recycling, batteries and
  electricity demand.
- Preserve literal Python Boolean values, the meaning of arbitrary strings
  and specific algorithm constraints in localized coding prompts.
- Clarify the interval merging convention in all ten variants of INT064:
  overlapping intervals and shared endpoints merge; integer intervals that
  are merely adjacent with a difference of one do not merge. The existing
  reference implementation already follows this convention.
- Improve Romanized spelling, selected grammatical agreement and redundant
  Tamil reference wording.

## Verification

- V2 source SHA-256:
  `229b2a32f60f06174b4a85c73ced382967b8828cf645497d14cb440980ec59e2`
- V3 candidate SHA-256:
  `e501b658637b5b1011e8438346796de3ecad3c39d72b0e7e6cc4262bea2370eb`
- 600 structurally valid records, 60 intents
- Existing split allocation: 420 training, 90 validation and 90 test prompts
- 83,700 cross-split lexical comparisons at similarity threshold 0.90
- Zero intent overlaps, exact duplicates, normalized duplicates or near duplicates
- Added 14 regression tests covering logged edits, byte-identical regeneration,
  manifest/audit binding, Boolean literals and reference code examples

Lexical leakage checks cannot establish that all different intents are
semantically independent or that every translation is correct.

Run the following from the repository root:

```text
python -m src.validate_data data/prompts/multilingual_expanded_v3_candidate.jsonl --full-matrix
python -m src.audit_dataset --dataset data/prompts/multilingual_expanded_v3_candidate.jsonl
python -m pytest -q
```

Regeneration uses the existing allocation without altering earlier datasets:

```text
python -m src.expand_dataset --intents data/intents/all_intents_v3_candidate.json --allocation data/prompts/intent_allocation.json --config configs/dataset_expansion_v3_candidate.json --output data/prompts/multilingual_expanded_v3_candidate_rebuild.jsonl --require-complete --generation-prompt-version ds06-linguistic-review-v2
```

The resulting JSONL bytes should match the v3 SHA-256. The generated
manifest creation time and output filename will differ.

## Remaining quality gates

1. Bind any new independent linguistic annotations to the v3 candidate
   fingerprint. V2 annotations cannot certify changed V3 records.
2. Obtain fluent Telugu, Tamil and Hindi review of the proposed changes and
   independent checks across task and form groups. Record reviewer identity
   pseudonymously and record any uncertainty honestly. Retain private review
   sheets and reviewer records outside the public commit.
3. Resolve remaining issues, run regression tests and freeze a distinct
   benchmark version only after review. Expand the dataset toward the full
   project target under the same quality gates.
4. Keep previously collected model responses and quality scores bound to
   their original dataset version. Never silently relabel them as v3 results.
5. For the script-efficiency experiment, distinguish matched semantic variants
   from strictly transliterated pairs. Some existing Romanized and native
   variants differ in lexical choices and register as well as script; a separate
   controlled transliteration subset is needed to isolate the effect of script.
   This is separate from the trainable route-and-rewrite evaluation.
