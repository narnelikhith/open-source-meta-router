# Translation dataset expansion

INT102–INT113 implement the twelve directed translation pairs specified
by the approved expansion briefs, with 120 new prompts. The combined
candidate now contains 1,080 prompts and 108 intents, with 660/130/290
train/validation/test records. All previous 960 records and their
manifests are unchanged. The legacy pilot remains separate.

## Design

The `language` and `form` fields label the translation instruction,
not the language of the passage being translated. Each intent contains
one original source passage, one reference in the requested target
language (native script for Indic languages), and ten instruction
variants. The source, reference, direction and split are identical
across all ten variants. The structured schema-version-2 fields
`instruction`, `source_text`, `source_language` and `target_language`
are populated, and `text` is the instruction, two newlines and the
unchanged source passage. Instruction templates are the same as the
existing V5 translations for each target language; do not transliterate
or code-mix the source passage to match the instruction form.

Consequently, the new batch has twelve translation content pairs, not
120 independent source passages: ten controlled instruction treatments
per pair. This supports within-intent analysis of language/form effects,
but gives only one new source passage per direction. Direction and
difficulty are not independently balanced by this allocation, and the
eight older translation intents add unequal support across directions.
Do not claim statistically robust direction-specific effects from this
sample. Group statistical resampling by intent, not by prompt.

The source passages are original synthetic examples; policies, times,
prices and other conditions are fictional scenario details, not advice
about a real warranty, reimbursement arrangement or institution.

## Reference review

During authoring, each translation reference was compared with its
source for meaning, tense, modality, negation, formatting, names of
objects, units, conditions and procedural order. The checklist records
the content carried into the target-language reference. All twelve
source/reference pairs were reviewed in this way; because source and
reference are frozen within each group, the same assessment applies
to the ten renderings. The review is AI-assisted authoring, not
independent human verification.

| Intent | Source → target | Required content and critical scope |
|---|---|---|
| INT102 | English → Hindi | Polite collection request; own parcel; reception; today **before** 5 pm, not at 5 pm |
| INT103 | Telugu → English | Informal polite question to return my notebook **on Monday**, not by Monday |
| INT104 | Tamil → Hindi | Visitors arriving at the workshop must enter through the side door |
| INT105 | Hindi → Tamil | Meeting at the bus stop at 6 pm; message the speaker if delayed |
| INT106 | English → Telugu | Students may borrow a tripod and microphone from the media room; both due by 18 March; borrower responsible for any damage to equipment during the loan period |
| INT107 | Telugu → Hindi | Delivery address may be changed only before dispatch; send new address with order number; ensure confirmation of recorded change is received |
| INT108 | Tamil → English | Application must specify event date; ₹500 deposit refundable if hall returned without damage; cancellation notice at least 48 hours before event |
| INT109 | Hindi → Telugu | Ticket valid only on printed date; flash photography prohibited; groups of 10 or more must enter together |
| INT110 | English → Tamil | Manufacturing defects reported within 12 months are covered; dropping/spilled-liquid damage excluded even within the period; original receipt and clear defect photograph required; approval only after inspection confirms manufacturing origin |
| INT111 | Telugu → Tamil | At least 120 attendance hours; supervisor verifies and approves attendance; final report additionally required; certificate issued only after all conditions met |
| INT112 | Tamil → Telugu | Tuesday planned drinking-water interruption 9 am–2 pm for pipe maintenance; unexpected work issues may change restoration time; note any revised time; if no water after announced time, report street name and house number to maintenance office |
| INT113 | Hindi → English | Round-trip bus/rail fares and registration fee may be reimbursed; original tickets or receipts required; maximum ₹1500 total per participant; meals normally excluded, but prior written organizer approval allows them within the same total cap |

The English instruction is the control even if the supplied source
or requested target is not English. Translation judging must evaluate
the requested target language and adequacy against the original
source, not the language of the instruction. The reference is one
acceptable translation, not a unique string for exact-match scoring.
For route-and-rewrite experiments, rewriting the instruction must
leave the source passage and requested target language unchanged;
rewriting the passage would change the task.

## Validation and audits

- 12 English controls and 36 records each for Telugu, Tamil and Hindi
  instructions, with ten variants per intent. All twelve ordered
  language pairs are present, ten records per pair.
- 40 easy, 40 medium and 40 hard prompts; 60/10/50
  train/validation/test prompts in the new batch, matching the approved
  split allocation. The 120 records all have `machine` provenance,
  `unreviewed` review status and translation references.
- Regression tests compare the new intent definitions with the
  approved briefs, verify literal numeric and currency facts, check
  selected source/reference clause anchors and the expected source
  and target scripts, and ensure only the instruction changes.
- Rebuild matches the new JSONL byte-for-byte; rebuilding all 1,080
  records matches the concatenated components byte-for-byte. The
  combined dataset audit records the SHA-256 of all five components.
- The existing full-prompt audit checks 314,900 cross-split pairs.
  There are zero detected intent overlaps, exact duplicates,
  normalized duplicates or near duplicates at lexical similarity
  threshold 0.90.
- A supplemental `src.audit_translation` audit removes the instruction
  from the comparison. It examines one source and one target
  reference per structured translation intent (20 intents, 40
  payloads including V5), comparing source/source, reference/reference
  and source/reference across splits. There are 432 cross-split
  payload comparisons and zero findings at the same threshold.
  The two audit counts are not counts of independent semantic pairs.
  Deliberately repeated payloads and inconsistent groups are covered
  by regression tests.
- This supplemental audit is separate from the existing audit tool
  so historical reports remain reproducible and unchanged.

The checks cannot prove multilingual semantic equivalence or detect all
cross-language paraphrases. Script membership checks also do not
establish language proficiency, register or naturalness. Targeted
linguistic review should pay special attention to formal Telugu/Tamil
administrative wording, the Tamil internship term, Hindi reimbursement
terminology, and whether Tamil and Telugu references preserve the
scope of conditional or restrictive clauses. Neither source/reference
audit detects every possible overlap with a non-translation task.
Semantic leakage assessment and proficient human review remain pending.

Validation commands (from repository root):

    python -m src.validate_data data/prompts/translation_expansion_candidate.jsonl --full-matrix
    python -m pytest tests/test_translation_expansion.py -q
    python -m src.audit_translation --dataset data/prompts/translation_expansion_candidate.jsonl

The regression suite reconstructs and checks the full combined
candidate, including the payload audit across old and new translations.
The remaining authoring work is 42 intents / 420 prompts covering
reasoning, mathematics and coding; preserve existing files and splits.
