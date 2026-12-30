# Summarization dataset expansion

This third expansion batch implements INT090–INT101 from the allocation
already committed to main. It adds 120 machine-authored prompts, each
with a reference summary. All 840 records in V5, chat and factual
components are unchanged. The combined candidate has 960 records,
96 intent groups and 600/120/240 train/validation/test records. The
legacy pilot remains separate.

## Authoring and reference review

All source passages are original, synthetic examples. They describe
hypothetical arrangements rather than asserting that a real institution
has adopted a policy. No outside text or source is required for the
summarization task; assess references against their supplied passage,
not external world knowledge. All ten forms of each intent retain the
same scenario and requested content, in the existing `text` and
`reference` schema. The colon separates the instruction from the passage;
translation-only metadata fields remain null. Each localized
instruction asks for exactly one, two or three sentences and forbids
adding outside information.

The reference review was performed during AI authoring by comparing
each reference with its own passage and the English control. Corrections
during authoring included making projects (rather than students) pass
the science-fair inspection, preserving the seed packet unit, retaining
secure locking in the bicycle procedure, and describing keyboard
movement between fields. No independent human review has occurred.
The following matrix records the information that the reference
summaries were checked against, and doubles as a checklist for later
linguistic reviewers.

| Intent | Required reference coverage | Important scope or modality |
|---|---|---|
| INT090 | Weekend repair cafe, volunteer repair advice, visitors bring their own broken item | Advice, not guaranteed repair; bringing the item is required |
| INT091 | Museum exhibit explanations, several languages, adjustable playback speed | Adjustable, not a specified playback speed or language count |
| INT092 | Seed exchange, plant-name labels, at most 3 packets per participant | Maximum allowance, not three required packets |
| INT093 | Drinking water for reusable bottles, monthly filter checks, replacement as necessary | Replacement is conditional, not necessarily monthly |
| INT094 | Register, pass teacher safety inspection, display approved projects, judging | Only projects that pass may be displayed; retain order |
| INT095 | Return to free dock, secure lock, report a damaged lock and use another dock, weekly inspections and removal of faulty docks | Do not equate a damaged lock with a permitted return |
| INT096 | Clear field labels, keyboard navigation, error messages explaining corrections, planned testing with users before release | Testing is planned, not completed; no compliance certification |
| INT097 | Fruit and vegetable scraps accepted; plastic bags and plastic wrappers excluded; every Wednesday at the community entrance | Exclusion is mandatory; no unsupported extra accepted materials |
| INT098 | Native grasses planted, invasive plants removed, intended improvement of local bird habitat; seasonal plant-survival and bird-visit records guide further planting; potential loss of grazing land and discussion of alternatives | Benefit is a goal, not evidence of improvement; land-use impact is possible, not certain |
| INT099 | Low light and controlled humidity reduce damage risk; display limited to 4 weeks to limit light exposure; subsequent dark storage | Duration applies to the fictional display, not all museum textiles |
| INT100 | Downloaded lessons available offline, periodic sync when connected, outdated-content risk, proposed revision dates and warning after 30 days without an update, revised lessons downloadable online | Safeguard is proposed, not already implemented |
| INT101 | Unusual-flow alerts help notice possible leaks earlier, installation costs, normal-flow changes can cause false alarms, staff manually confirm leaks before arranging repair | Alerts indicate possible leaks; independent manual confirmation required |

All 120 references are short-answer references. The scoring rubric
should evaluate factual consistency with the passage, preservation of
required points, summary length, and language fidelity, rather than
exact word matching. Alternative faithful summaries are legitimate.
Some references reuse source phrasing; this is not a benchmark
requiring fully abstractive paraphrasing.

## Structural and quality checks

- 12 English controls; 36 each of Telugu, Tamil and Hindi.
- 40 easy references of one sentence, 40 medium of two sentences, and
  40 hard of three sentences. Every reference is shorter in characters
  and has fewer sentences than its passage. Sentence counting here
  uses final punctuation (including Hindi danda), not a universal
  multilingual sentence segmentation algorithm.
- INT092, INT099 and INT100 preserve the numeric facts 3 packets,
  4 weeks and 30 days in all ten sources and references. INT098 has
  three distinct paragraphs across all ten prompts.
- All 120 records are machine/unreviewed, remain in their approved
  intent-level splits, and regenerate byte-for-byte.
- Combined validation covers all 960 records. The audit compares
  244,800 cross-split pairs, with zero observed intent overlaps,
  exact/normalized duplicates or lexical near-duplicates at threshold
  0.90. Before the full benchmark, review semantic overlap separately.
  The new topics are distinct from the old summarization scenarios,
  though themes overlap (e.g., repair and waste, water conservation,
  environmental restoration, or campus activities). Standardized
  instruction wording is deliberately reused across different topics,
  so the lexical check is not proof of semantic independence.

Automated checks verify length, literal numerals, required matrix,
byte regeneration, manifests and hashes. They cannot establish that
every translated phrase is semantically equivalent or that every
reference is entailed. AI authoring checks do not substitute for
proficient human assessment of vocabulary, naturalness, transliteration
or code-mixing. The new records are still candidate material. In
particular, assess the wording of digital accessibility terminology,
native grasses and invasive species, storage and humidity, and offline
synchronization.

Validation commands:

    python -m src.validate_data data/prompts/summarization_expansion_candidate.jsonl --full-matrix
    python -m pytest tests/test_summarization_expansion.py -q

The remaining 54 new intent groups (540 prompts) cover translation,
reasoning, mathematics and coding. Keep the existing candidate batches
immutable while completing the remaining authoring and review gates.
