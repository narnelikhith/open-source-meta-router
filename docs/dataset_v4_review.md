# Dataset V4 review and correction checkpoint

Date: 29 December 2026 (IST)

## Source evidence and scope

The previous owner-confirmed checkpoint is `b49311c` (620 passing tests
on Windows). The V3 dataset is preserved byte for byte:

- V3 SHA-256: `e501b658637b5b1011e8438346796de3ecad3c39d72b0e7e6cc4262bea2370eb`
- V4 SHA-256: `0f4ac57fb8607f46fe6f0924c6122d3a65b722b832d97b63259d067fba15dbfb`
- Both: 600 prompts, 60 intent groups, ten forms per group; 420 training,
  90 validation and 90 test prompts. No prompt, intent, split, task,
  difficulty, language, form, source link, translation structure, reference
  type, provenance or review-status field was added, removed or changed.

The four actual V3 annotation batches were parsed with the repository
annotation schema and checked against the V3 dataset fingerprint, source
row fingerprint (including English control and reference), prompt/intent
identity, applicable criteria and assessment rules. All 205 unique
annotations matched. One AI-assisted reviewer; **zero independent human
reviewers**. No duplicate IDs, duplicate prompt decisions, or conflicting
decisions were found in this snapshot. These are not 205 independent
votes: all ten INT037 uncertainty records refer to one shared reference.

| Language | Accept | Correction | Uncertain | Total |
|---|---:|---:|---:|---:|
| Telugu | 55 | 10 | 3 | 68 |
| Tamil | 44 | 11 | 3 | 58 |
| Hindi | 51 | 8 | 3 | 62 |
| English | 16 | 0 | 1 | 17 |
| Total | 166 | 29 | 10 | 205 |

Sample by split: 96 train, 19 validation, 90 test. The original source
report counted 195 decisive items (32.5% of V3); the other ten were
uncertain. V4 adjudicates those ten at the AI-assisted candidate level.
205/600 (34.17%) is the historical V3 sample size, not V4 independently
verified coverage. All V4 records remain machine-provenance and
`unreviewed`. A change to the dataset fingerprint requires fresh review
metadata for V4. No source annotations were relabeled or overwritten.

## Adjudication and cross-form consistency

All 29 reviewed correction proposals are included: 25 exactly as
proposed and four refined (the four reviewed interval prompts, to
unambiguously distinguish overlap from adjacency). Six of the 166
original accepts are superseded by matching interval-rule changes.
The other 160 accepted records are unchanged. The ten uncertain rows are
adjudicated together. The total is **62 unique changed prompts** across
16 intent groups (42 prompt changes, 22 reference changes; two overlap).
The 23 additional changes beyond the 29 proposals and ten uncertainty
records consist of six prior accepts and 17 not in the annotated sample.

| Intent | Action |
|---|---|
| INT009 | Nine Indic versions now clearly describe assignment submission deadlines, not merely completing work. |
| INT022 | Remove the extra vowel in Roman Telugu paragraph spelling. |
| INT026 | Hindi browsing-history terminology and the parallel strong/distinct-password precautions; meaning and two-sentence constraint preserved. |
| INT027 | Correct all ten references, including English: repair extends useful life; authorized recycling recovers materials and safely handles hazardous components. Two sentences retained. |
| INT037 | Replace the common Tamil target reference on all ten rows: regular monitoring means recurring monitoring, not necessarily continuous monitoring; the quality-standards qualifier is explicit. Source text, instruction, languages and translation task unchanged. |
| INT041 | Natural Hindi-English ordering expressions; A, B, C, D remains the unique solution. |
| INT043 | Hindi marks and attendance agreement across native, Romanized and code-mixed variants; thresholds and deadline unchanged. |
| INT045 | Clarify the interrogative in both Roman Telugu variants. |
| INT055 | Replace potentially vertical-wall wording with uncurved-wall wording in native and Roman Telugu; 450 square metres remains the answer. |
| INT056, INT058, INT059, INT060, INT062 | Clarify the full signed integer domain in native and Romanized Tamil, including negative values and zero. INT059 explicitly states the target-absent rule. |
| INT063 | Clarify Tamil bracket pairing and nesting in native and Romanized forms. |
| INT064 | All ten forms distinguish shared endpoints/overlap from disjoint intervals whose gap is one. Tamil signed endpoint terminology and reviewed Telugu start/end clarification retained. |

The INT037 final sentence is:
`எனவே சீரான இடைவெளிகளில் கண்காணிப்பது அவசியம்.`
The first sentence also explicitly conveys the required quality criteria
(`தேவையான தர அளவுகோல்களைப்`). This is a reasoned AI-assisted adjudication,
not a native-speaker certification. The ten identical proposed references
were not considered ten independent corroborating decisions.

The public correction manifest records every source assessment,
reconciliation disposition, every actual field-level before/after
difference and its reason. Private raw annotations, reviewer IDs,
timestamps and reviewer notes are not committed. The original 205
annotations remain in the owner's ignored private review directory.

## Automated validation and semantic checks

- 600/600 structurally valid schema-v2 records with complete language/form
  matrix and valid English control links. Translation instruction script
  and structured source/target fields checked by the existing validator.
- Every changed or analogous group (16 groups, 160 variants) examined for
  consistency of the affected meaning/condition. Numeric-token alignment
  checked for all 540 Indic versions against English controls; the six
  localized spellings of "third" in INT044 are recognized explicitly.
- All eight translation groups have one shared source and target reference
  per intent. All 100 math references recalculated independently; all
  100 coding references share the ten per-intent reference implementations,
  exercised with representative edge cases and bounded exhaustive checks
  for brackets, parity, prime numbers and unique substrings. Three
  reasoning problems independently enumerated for their unique answers.
- Byte-identical regeneration from the V4 source intents and unchanged
  allocation; V3 SHA-256 unchanged; every field edit recorded.
- 83,700 cross-split lexical comparisons at threshold 0.90: zero intent
  overlaps, exact duplicates, normalized duplicates or near duplicates.
  The 60 English controls were also inspected by topic/required outcome:
  no obvious repeated intent across different splits. This is a limited
  AI-assisted check, not an embedding-based or independent multilingual
  semantic leakage proof. The lexical audit cannot rule out paraphrase
  leakage; numeric checks cannot prove semantic equivalence.
- Working-snapshot full suite: **658 passed** (620 baseline, 38 new).
  Windows verification is pending owner execution.

The source annotation verifier checks the reconciliation against the
private inputs without writing or publishing them. It rejects duplicate
and conflicting identifiers, wrong fingerprint/source-row bindings,
incompatible review types, missing decisions and inconsistencies with
recorded proposal dispositions. It is not a cryptographic signature of the
reviewer or a substitute for linguistic adjudication.

## Reproduce on Windows (repository root)

```cmd
python -m src.verify_review_manifest --dataset data/prompts/multilingual_expanded_v3_candidate.jsonl --manifest data/reviews/ds06_v4_corrections.manifest.json --annotations private_review/v3_review/annotations/telugu_rev_901.jsonl private_review/v3_review/annotations/tamil_rev_901.jsonl private_review/v3_review/annotations/hindi_rev_901.jsonl private_review/v3_review/annotations/english_rev_901.jsonl
python -m src.validate_data data/prompts/multilingual_expanded_v4_candidate.jsonl --full-matrix
python -m src.audit_dataset --dataset data/prompts/multilingual_expanded_v4_candidate.jsonl
python -m pytest -q
```

Regenerate (use a new destination; the existing CLI refuses overwrite):

```cmd
python -m src.expand_dataset --intents data/intents/all_intents_v4_candidate.json --allocation data/prompts/intent_allocation.json --config configs/dataset_expansion_v4_candidate.json --output private_review/multilingual_expanded_v4_candidate_rebuild.jsonl --require-complete --generation-prompt-version ds06-v4-review-adjudication
```

The rebuilt JSONL should match the V4 hash; the regeneration manifest
will have its own creation time/name and does not reproduce the separate
review-evidence manifest.

## Next quality gates

1. Verify the patch and tests on the owner's machine; commit only the ten
   explicit public files. Keep the V3 annotation history private.
2. V4 is a candidate, not a frozen benchmark. The solo owner can make a
   fresh human assessment of the languages they actually know, with a
   new reviewer ID, recorded fluency, and a V4-bound sheet. Where no
   independent competent reviewer is available, report this as a
   limitation rather than relabeling AI-assisted decisions. No need to
   repeat identical AI reviews before authoring new intents.
3. Expand by 90 independent intents (900 prompts), keeping the existing
   42/9/9 intent assignment unchanged. Target 84/18/48 intents
   (840/180/480 prompts) overall; add 42/9/39 intents respectively.
   Reaudit candidates for semantic and lexical leakage; retain the
   predeclared evaluation split and do not use its model outcomes to
   select/tune the router. Freeze a distinct full dataset version after
   documented gates (or scope evaluation to validated subsets).
4. DS07 judge calibration, cost-approved BM01 sweep, learned router,
   paired route-and-rewrite experiment, and log-replay auditor follow.
   Earlier model outputs remain tied to their own dataset fingerprints;
   do not reuse them as V4 or final benchmark results.
