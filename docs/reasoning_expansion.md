# Reasoning dataset expansion

This fifth expansion batch implements INT114–INT125 from the approved
briefs and allocation. It adds 120 prompts and leaves the previous
1,080 records and their manifests unchanged. The combined candidate
contains 1,200 prompts and 120 intent groups, with 720/140/340
train/validation/test records. The legacy pilot remains separate.

## Authoring and reference verification

Each group has an English control and Telugu, Tamil and Hindi native,
Romanized and code-mixed variants. The prose is independently localized,
while neutral mathematical notation, table rows, labels and formulas are
shared within a group where appropriate. Numeric literals are retained
across languages; literal order may differ as required by grammar.
All references are short-answer references with an explanation, not
exact-match strings. All scenarios and data are synthetic.

The structured inputs and expected solutions are stored in
`data/intents/reasoning_reference_cases.json`. The executable tests in
`tests/test_reasoning_expansion.py` recompute all twelve answers from the
inputs, without using the expected answers in the solving functions.
The tests also independently render the shared fact/answer blocks from
the inputs and computed answers, then compare them to the frozen
fixtures and every language variant. For prose-only results, selected
literal anchors check the weekday and negative decisions; the
remaining linguistic and qualitative explanation checks were performed
during AI-assisted authoring. The numeric multisets alone cannot prove
that all conditions or logical relations are translated correctly.

| Intent | Difficulty | Problem and verified reference | Verification / ambiguity guard |
|---|---|---|---|
| INT114 | Easy | Wednesday + 23 days = Friday; 3 weeks and 2 days | Modular arithmetic; count today as day zero |
| INT115 | Easy | Only C; A cannot fit 15 L, B leaves 3 L, C leaves 4 L | Capacity enumeration; one container, at least 4 L remaining |
| INT116 | Easy | Both statements cannot be true | Enumerate on/off states of one lamp at exactly 14:30; no simultaneous states |
| INT117 | Easy | 42 − 17 + 8 = 33, short of 35 by 2 | Arithmetic; explicitly no other stock changes |
| INT118 | Medium | Only B overlaps P, 10:00–10:45 | Half-open interval endpoints; A ends at P start, C begins at P end |
| INT119 | Medium | A=10, B=10, C=8; A ranks first on wins | Points and lexicographic tie rule; if wins also tie, share rank |
| INT120 | Medium | B rules out H1; C rules out H2; A rules out neither | Exhaust compatible truth assignments using necessary conditions only; no cause is established |
| INT121 | Medium | AB and AC within weight limit; only AC provides both X and Y | Enumerate all six distinct pairs; boundary 6 kg allowed |
| INT122 | Hard | S→A→T wins at 15 adjusted minutes; alternatives 17, 18, 17 | Enumerate all four paths in the directed acyclic network; 4 minutes per intermediate stop |
| INT123 | Hard | Union is 46, not the reported 49 | Inclusion-exclusion; total and both group counts and intersection independently verified within the fictional problem; no ambiguity about which count changes |
| INT124 | Hard | Proposed allocation fails A's Y minimum and total Y supply; feasible example A=(3,2), B=(4,3), C=(2,4) | Check all minima, integer/nonnegative constraints and total supply; example totals (9,9); unused resources allowed |
| INT125 | Hard | Smallest counterexample 24: divisible by 8 and 12, not 48 | Exhaust integers in a complete divisibility period, verify quotients and minimality |

The allocation question (INT124) deliberately permits multiple feasible
answers. Its reference gives one valid witness, not the only answer.
The evaluator must accept any feasible witness that identifies all
violated constraints. For all other questions, the requested result is
determinable under the stated problem rules (with equivalent reasoning
explanations allowed). A negative control on the solver changes an
appointment, tie rule inputs and weight limit, and checks an alternative
allocation, reducing the risk of tests that merely repeat answer
constants.

The stipulated plant conditions are artificial rules for a logical
problem, not general botanical diagnoses. Likewise the survey's
verified figures are given premises, not assertions about real survey
data. The route network is a small hypothetical directed graph, not
travel guidance.

## Structural and leakage checks

- 12 English controls; 36 prompts each for Telugu, Tamil and Hindi.
- 40 easy, 40 medium and 40 hard prompts. The batch has 60 train,
  10 validation and 50 test prompts, matching the approved allocation.
- Every intent has ten variants in one split. All new prompts have
  `machine` provenance and `unreviewed` review status.
- All 120 new records and all 1,200 combined records pass existing
  full-matrix validation. The batch regenerates byte-for-byte.
- The combined candidate is the exact concatenation of V5 and all five
  expansion batches. Regression tests preserve every prior component
  hash and verify the combined audit.
- The full-prompt audit checks 393,200 cross-split pairs, with zero
  detected intent overlap, exact duplicates, normalized duplicates or
  lexical near duplicates at threshold 0.90.
- The separate translation-content audit remains unchanged in scope:
  20 translation intents, 40 payloads, 432 cross-split comparisons,
  zero findings. Reasoning examples add no translation payloads.

This is not proof of semantic independence across train/test splits:
similar reasoning procedures can appear in different problems without
high lexical similarity. The twelve new reasoning groups differ from
the original eight scenarios, but logic methods (necessary conditions,
constraint satisfaction, deduction) necessarily recur. Before drawing
generalization claims, assess semantic/topic overlap at intent level.
Do not count localized variants as independent reasoning samples.

## Review limitations

The source prompts and explanations were generated and checked with
AI assistance, not independently human-reviewed. All twelve mathematical
or logical solutions are executable and verified, but tests cannot
prove that every Indic rendering preserves the intended logic and
naturalness. In particular, ask future language reviewers to check
half-open interval phrasing, tie precedence, necessary-condition
implications, the distinction between group overlap and union,
transfer-penalty scope and divisibility vocabulary. The symbolic blocks
reduce factual variation, but also make the benchmark partly dependent
on shared notation rather than natural language alone. Report this
design choice when interpreting results.

Validation commands:

    python -m src.validate_data data/prompts/reasoning_expansion_candidate.jsonl --full-matrix
    python -m pytest tests/test_reasoning_expansion.py -q

The regression suite reconstructs the combined 1,200-prompt candidate
and repeats both leakage audits. The remaining authoring work is 30
intent groups / 300 prompts: mathematics (INT126–INT140) and coding
(INT141–INT155). Independent linguistic verification, full-benchmark
consolidation and subsequent research gates remain pending.
