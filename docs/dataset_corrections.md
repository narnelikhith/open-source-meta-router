# Dataset correction reconciliation

## Source and scope

Owner checkpoint: `ab373b7` (842 Windows tests passed). The three owner-uploaded
JSON files matched the local checkpoint by parsed content, including the 17
field proposals in nine findings, and the measured embedding triage summary
and initial targeted control review. The original 1,500-record dataset and
all component sources, prior reviews, approved splits and historical audits
remain unchanged.

The new version, `data/prompts/multilingual_corrected_candidate.jsonl`, is
**an unfrozen candidate**, SHA-256
`a16c65781bb4d9e6b5a0ba893fe326b1c4573b27cc05ad803a26ee22691c9849`.
Its deterministic assembly is the original consolidation plus the explicit
field decisions in `data/reviews/full_correction_decisions.manifest.json`.
The decisions bind the full parent hash, original proposal manifest canonical
digest, old field contents and per-record fingerprints. Only text and
reference changes are permitted. All unrelated records are byte-identical.

## Adjudication

| Finding | Decision | Rationale |
|---|---|---|
| QA001 (10 reference proposals) | Refine and apply, plus 10 companion text edits | The exact finite-result domain was ambiguous. Avoid intermediate overflow and unintended additional rounding. |
| QA002 (1 reference proposal) | Apply | Preserve the possible, not guaranteed, decrease in electricity bills and fossil-fuel dependence. |
| QA003–QA005 (6 text proposals) | Defer | Unusual but understandable Tamil nonempty phrasing; fluent reviewer not available. |
| QA006 | Defer | Existing Telugu references are not proved erroneous; historical alternative wording is stylistic. |
| QA007 | Open protocol gate | Define language and script fidelity separately in the judge rubric, with language-independent tasks exempted as appropriate. |
| QA008 | Open protocol gate | Difficulty labels require development-set outcome calibration; no tuning on held-out test outcomes. |
| QA009 | Not an error | Native and Romanized number words express the same seating position as digit 3. |

QA001: the old calculation 9*c/5+32 overflows for 5e307 even though the
mathematical result is representable. The original divide-first proposal
addresses that example but differs by one ULP at a finite boundary input
near 9.98718408256842e307. The adopted reference uses Python's standard-library
Fraction to compute the exact rational expression, then converts once to float.
Each of the ten prompts now states that the exact mathematical result must
lie within the finite floating-point range, requiring a float return with
no extra decimal-place rounding. Tests compare the reference against an
independent high-precision Decimal oracle on ordinary values, large integers,
both signs near the range boundary, subnormal inputs and deterministic random
values. This is a numerical correctness decision, not a requirement that
model answers use Fraction specifically. The ten linguistically revised
prompts still need independent review; no changed wording is human verified.
QA002 changes only the English reference of INT023.

Total: 11 original field proposals applied or refined, six deferred, ten
additional prompt-text clarifications; 21 field edits on 11 distinct records
in two train intents. The 1,489 untouched rows include nine siblings whose
intent context changed. Exactly 1,480 records have identical row and complete
intent context. No old acceptance or review coverage is transferred as a
new approval. Provenance and review_status are unchanged.

## Prioritized semantic screening

The first-pass control report `data/reviews/priority_control_screen.json`
binds the real parent queue to 125 AI-authored control descriptions (in
`configs/priority_control_requirements.json`), fingerprints, task/split,
English and maximum full/payload similarity, and any previous targeted note.
The actual parent queue covers 6,408 cross-split intent pairs. All 189 P1
and 225 P2 pair IDs are included. Of these, 176 share a described concept
or algorithm (or earlier related-template note), 211 have the same task
but different described requirements, and 27 have different tasks and
described requirements. These are triage categories, not adjudicated
duplicate judgments: broad families such as string operations contain
different functions, and summarization shares instructions across passages.
Thirteen prioritized pairs involve a changed intent context. All 414 pairs
remain pending for variant-level and final leakage decisions. The remaining
5,994 cross-split pairs are not cleared by priority.

The workflow compares per-intent descriptions, then joins them to each
selected pair; it does **not** constitute independent reading of all 4,140
pair/variant comparisons or a proof of all 1,500 prompts' linguistic accuracy.
Translation descriptions reflect the passage meaning, not just instruction
words. The earlier 60 targeted comparisons remain evidence tied to the parent,
not approvals of the corrected candidate. A new version-bound embedding
screen is required because ten texts changed; the existing model runner
is explicitly pinned to the original candidate and must not be run against
the new one by replacing its inputs. No fresh model inference was executed
in this correction step.

## Reproduce on Windows

From the repository root with the prior real run/cache and triage queue
preserved:

```cmd
python -m src.reconcile_dataset --check --audit
python -m src.review_priority_pairs --check
python -m pytest -q
```

If the ignored queue is missing, regenerate it via the existing
`python -m src.triage_embeddings` against the original cache and report first.
The first command verifies the exact candidate bytes and two lexical audits;
the second compares the 414-pair screen with the actual parent queue
(tolerating only small score roundoff). Neither reruns encoder inference.
Both are read-only when invoked with --check. The full schema/matrix, all
distribution checks, 640,800 prompt comparisons and 432 translation payload
comparisons were verified; lexical overlap, exact, normalized and near
duplicate findings are all zero. The original version-specific tests remain
intact and are complemented by correction, reference and review regression
tests. A fresh semantic audit and invariant source checks are needed before
freeze; do not publish routing performance yet.
