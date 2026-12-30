# Mathematics dataset expansion

## Scope and allocation

This candidate implements the approved mathematics briefs INT126–INT140,
using the existing schema version 2, full configuration and intent-level
split allocation without changing any existing record.

| Dimension | Count |
|---|---:|
| Intent groups | 15 |
| English controls | 15 |
| Telugu, Tamil, Hindi | 45 each |
| Native, Romanized, code-mixed | 45 each |
| Easy, medium, hard | 50 each |
| Train / validation / test | 60 / 20 / 70 |
| Total records | 150 |

Each intent contains one English control and nine Indic variants. All
references are exact-answer strings, with units specified in the question
and in the reference-case fixture, consistent with the existing mathematics
records. No float rounding or approximate substitution for pi is used.

## Answer verification

The fixture `data/intents/mathematics_reference_cases.json` records
problem inputs, units, expected answer strings, format constraints and
ordered numeric literals. The parameterized regression tests compute
solutions from inputs alone, then compare them with the fixture and all
ten actual references for each intent.

| Intent | Problem | Verified exact reference | Verification method |
|---|---|---|---|
| INT126 | Fraction subtraction | 11/24 | Rational subtraction |
| INT127 | Volume conversion | 2750 | Exact decimal-to-rational conversion × 1000 (mL) |
| INT128 | Arithmetic mean | 23 | Sum/count and statistics.mean |
| INT129 | Square perimeter | 54 | Sum of four equal sides (cm) |
| INT130 | Power quotient | 16 | Exact power division and exponent subtraction |
| INT131 | Periodic bells | 72 | Least common multiple and first-positive-time search (minutes) |
| INT132 | Annulus area | 40*pi | Difference of squared radii, symbolic pi coefficient (cm²) |
| INT133 | Distinct letter arrangements | 1260 | Multinomial count and distinct permutation enumeration |
| INT134 | Combined pump rates | 12/5 | Rational reciprocal of combined rates (hours) |
| INT135 | Median after insertion | 12 | Sort and select centre, checked against statistics.median |
| INT136 | Without-replacement probability | 7/22 | Enumerate selections and hypergeometric formula |
| INT137 | Large-power remainder | 4 | Modular exponentiation and direct integer remainder |
| INT138 | Expected game score | 1 | Exact weighted sum over six equiprobable faces (points) |
| INT139 | Triangle area | 19/2 | Vector determinant and shoelace formula (square units) |
| INT140 | Geometric series sum | 765 | Explicit sum and finite geometric-series formula |

Specific ambiguity controls:

- INT126 requires a reduced fraction; INT130 and INT137 explicitly
  define the caret as exponentiation, and INT137 asks for the nonnegative
  remainder rather than a quotient.
- INT131 specifies both bells ring together **now** and asks for the
  next coincidence, excluding zero.
- INT132 specifies concentric circles and radii, not diameters. The
  literal `pi` (ASCII) denotes the circle constant in all forms because
  the current Romanized/English script validator rejects Greek letters.
  The reference `40*pi` is exact, not a decimal approximation.
- INT133 uses all the letters of BALLOON; repeated L and O are
  indistinguishable.
- INT134 starts from an empty tank, uses simultaneous operation at
  constant rates, no outflow, and requests an exact simplified fraction
  in hours.
- INT135 adds an observation rather than adding a scalar to every entry.
- INT136 specifies exactly two green counters, uniform sampling at each
  draw, no replacement, and a simplified fraction.
- INT138 specifies one fair die roll and the signed payoff across all
  six faces. The negative payoff is preserved using the mathematical
  minus character.
- INT139 preserves the three ordered coordinate pairs and requests
  an exact area as a simplified fraction.
- INT140 uses a finite sum of the first eight terms, not an infinite
  series or the eighth term alone.

All numerical literals, signs, expressions, answer units and important
constraints were checked across the ten variants through an AI-assisted
content review plus targeted executable regression assertions. The anchor
tests detect missing or changed unit/constraint phrases but do not prove
linguistic correctness or mathematical equivalence of arbitrary translations.
All 150 records retain machine provenance and unreviewed status; independent
human verification is not claimed. Native-speaker review remains pending.

During judge calibration, accept mathematically equivalent expressions
when the requested answer format permits them. Do not confuse a matching
reference string with a full semantic evaluation or mark every equivalent
representation incorrect. For problems requiring simplified fractions or
an exact symbolic result, score the explicit format instruction separately.
This batch does not implement the downstream mathematics answer evaluator.

## Validation and leakage

The full candidate so far consists of V5 (600) plus chat, factual,
summarization, translation and reasoning (120 each) plus mathematics (150).
All 1,350 records validate with the full matrix enabled. The combined
candidate is rebuilt from the seven immutable source components and
checked byte-for-byte against their concatenation. Existing component
SHA-256 values are pinned in the regression tests.

The combined allocation is 780 train, 160 validation and 410 test records.
The combined lexical audit reviewed 510,200 cross-split pairs, with zero
reported intent overlaps, exact duplicates, normalized duplicates or near
duplicates at the existing 0.90 threshold (minimum 20 characters). The
separate structured translation payload audit retains zero findings across
432 cross-split pairs. The audit is a lexical check, not evidence of
semantic independence, template-disjoint splits or absence of pretraining
contamination. Related mathematical skills may legitimately occur across
splits even with distinct problem statements.

- Batch SHA-256: `46ff5f6c1fe9fe25560e9f809257b9cb6a985f2e216002fb505d16313e888e9b`
- Combined SHA-256: `aa35b21eaa975a87cb9c29242504b123c0d341880d8896aaa3e7be7a7c4bcd75`

Evidence: `data/reviews/mathematics_expansion_audit.json` and
`tests/test_mathematics_expansion.py`. Run from repository root:

```text
python -m src.validate_data data/prompts/mathematics_expansion_candidate.jsonl --full-matrix
python -m pytest tests/test_mathematics_expansion.py -q
python -m pytest -q
```

The regression suite checks all 15 solutions, signs and numeric ordering;
important unit/constraint anchors, alternate mathematical inputs and boundary
cases; approved allocation and schema; manifest integrity; and combined
rebuild/validation and both leakage audits. No existing test, validation
rule, record, prompt ID or split is modified.

Next: author the final 15 coding intents (INT141–INT155), then assemble and
validate the full 1,500-prompt dataset. Dataset size is not project completion;
review, judge calibration, benchmark, routing and auditor gates remain.
