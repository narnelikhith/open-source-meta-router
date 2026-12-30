# Chat dataset expansion

The first new task batch implements INT066–INT077 from the full
allocation committed at `d150a97`. It adds 12 intent groups and
120 machine-authored prompts. The V5 600-prompt candidate remains
unchanged. Neither the original pilot nor any historical evaluation
outputs are part of this batch.

## Contents and checks

| Item | Count |
|---|---:|
| English control prompts | 12 |
| Telugu prompts | 36 |
| Tamil prompts | 36 |
| Hindi prompts | 36 |
| Easy / medium / hard prompts | 40 / 40 / 40 |
| Train / validation / test prompts | 60 / 10 / 50 |

Each group contains the original ten language/form combinations. Chat
is open-ended: all 120 references are null, with reference type
`none`. A later judge should use task adherence, usefulness and
language fidelity rather than exact answers. Existing review rules
therefore require `not_applicable` for reference correctness.

The authoring pass used ChatGPT; the exact generator version is not
recorded. All records have machine provenance and unreviewed status.
The authoring pass checked intended constraints against the English
control and aligned the nine Indic variants, including a second reading
of the numerical and script constraints. This is not an independent
review. Romanization spelling, naturalness, gender/register choices and
idiomatic code-mixing still need assessment by proficient reviewers.
Some native and Romanized variants use common borrowed terms such as
calculator, grade, laptop and wheelchair; those are not intended as
deliberate code-switches. The source does not establish empirically
natural differences in code-mixing intensity or difficulty.

## Intent-level review targets

| Intent | Shared requirements to verify in every form |
|---|---|
| INT066 | Polite message to classmate; borrowed calculator returned tomorrow; thanks |
| INT067 | Friendly self-introduction template; first club meeting; three lines |
| INT068 | Small study desk; four practical suggestions; only items already at home |
| INT069 | Short warm welcome for a new neighbor; no request for personal information |
| INT070 | Respectful message to lecturer; structure and clarity feedback; no grade-change request |
| INT071 | Upset friend after losing a friendly competition; acknowledge feelings; exactly two supportive suggestions; no minimization |
| INT072 | One-day indoor technical workshop; four required items; separate essential and optional items |
| INT073 | 45 minutes; six participants; introductions, individual opinions, closing vote; chance for everyone to speak |
| INT074 | Three roommates; fair four-week rotation; different Tuesday and Thursday unavailability; swap and missed-duty procedure |
| INT075 | Two hours; 30 visitors; clear signs, quiet break area, wheelchair-accessible route; four organizers |
| INT076 | Two clubs; same room from 3 to 5 pm; at least 45 uninterrupted minutes each; 10-minute changeover |
| INT077 | Eight first-time volunteers; concise orientation; roles, communication chain, accessibility support, reporting problems |

The English controls were compared with the original eight V5 chat
intents and the five pilot controls to identify obvious shared task
goals. No exact repeated chat goal was found. There is broad campus and
event-planning thematic overlap, especially INT011/INT076 and
INT013/INT075/INT077. Their requested tasks and constraints differ.
This is only an authoring-stage topic comparison, not a complete
multilingual semantic leakage analysis. No split was moved.

## Reproducibility

The source is `data/intents/expansion_chat.json`. Its generated batch
and manifest are `data/prompts/chat_expansion_candidate.jsonl` and
`data/prompts/chat_expansion_candidate.manifest.json`. Use the
committed full allocation/configuration to regenerate the batch.

    python -m src.validate_data data/prompts/chat_expansion_candidate.jsonl --full-matrix
    python -m pytest tests/test_chat_expansion.py -q

Tests rebuild the 120 prompts byte-for-byte from source and verify the
720-row concatenation with V5 (72 intents, 480/100/140 train/val/test).
The structural audit in `data/reviews/chat_expansion_audit.json` is
bound to the exact parent, batch and combined bytes: 129,200
cross-split pairs, zero observed intent overlap, exact duplicates,
normalized duplicates or lexical near-duplicates (threshold 0.90).
This does not prove semantic equivalence or absence of semantic leakage.

The combined 720-row file is not published as a second cumulative
candidate; it is reproducibly assembled for validation from the parent
and the separate batch. This avoids creating a new full-copy dataset
after every task. The final combined candidate will be generated when
all seven expansion batches exist.

## Next step

The remaining 78 new intents (780 prompts) cover factual, summarization,
translation, reasoning, mathematics and coding. All chat prompts
remain candidates until review. The full dataset is not ready for
a benchmark sweep or router training.
