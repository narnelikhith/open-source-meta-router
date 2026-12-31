# Coding dataset expansion

## Scope

Approved briefs INT141–INT155, schema version 2, existing full configuration
and frozen intent allocation. This is the seventh and final expansion batch.

| Dimension | Count |
|---|---:|
| New intent groups | 15 |
| English controls | 15 |
| Telugu, Tamil, Hindi | 45 each |
| Native, Romanized, code-mixed | 45 each |
| Easy, medium, hard | 50 each |
| Train / validation / test | 60 / 20 / 70 |
| New records | 150 |

Each intent retains the established three-line coding format: a localized
Python 3 function-writing and return-not-print instruction, a literal
function signature, and a localized specification. All ten variants carry
the same executable Python reference source with `short_answer` type, in
keeping with the existing coding data. Identifiers and mathematical
expressions are not transliterated or translated. All 150 new records retain
machine provenance and unreviewed status.

## Function contracts and verification

Fixed cases in `data/intents/coding_expansion_reference_cases.json` distinguish
exact results, numeric comparisons, list-of-tuple returns and accepted
topological orders. The tests compile and execute the **authored references
from the candidate records**, rather than testing a detached substitute
implementation. Every variant is checked against its intent's cases (123
fixed cases × ten variants = 1,230 fixed-case reference executions). Separate
deterministic differential tests compare each unique solution with an
independent oracle on exhaustive small or seeded randomized inputs.

| Intent | Function | Key checks / independent verification |
|---|---|---|
| INT141 | count_vowels | Empty, repeated ASCII vowels, case, excluded y, non-ASCII lookalikes; character-class oracle |
| INT142 | celsius_to_fahrenheit | Negative, zero, nonintegral temperatures, unrounded formula; rational arithmetic oracle with floating-point tolerance |
| INT143 | sum_digits | Signed values, zero, embedded zeros, large integers; decimal digit oracle |
| INT144 | word_count | Tab, Unicode whitespace, newline, empty/whitespace-only and zero-width non-whitespace; regex oracle |
| INT145 | diagonal_sum | Empty square, 1×1, negative entries, main diagonal only; coordinate-selection oracle |
| INT146 | rotate_right | Empty, k=0, large k, multiples of length, no mutation and new list; repeated rotation oracle |
| INT147 | encode_runs | Empty, separated equal runs, case, spaces, tabs and Unicode; grouping and round-trip oracle |
| INT148 | transpose | Rectangular/single-row/single-column, fresh lists, no mutation; indexing and double-transpose oracle |
| INT149 | gcd | Signs, zeros, gcd(0,0), coprime and equal numbers; standard-library gcd oracle |
| INT150 | first_unique_index | Zero-based index, case, spaces, no unique character; naive frequency oracle |
| INT151 | shortest_distance | Start=goal, unreachable, direction, competing routes, self-loop/cycle; Floyd–Warshall oracle |
| INT152 | count_ways | n=0, ordered sequences, large n, nonrecursive function; binomial-count oracle |
| INT153 | topo_order | Empty graph, isolated vertices, unique and multiple answers, disconnected cycle and self-loop; exhaustive small-order oracle |
| INT154 | max_subarray_sum | Single element, zero, all-negative, disjoint peaks, large values; exhaustive contiguous-slice oracle |
| INT155 | edit_distance | Empty, identical, substitutions, spaces/case, Unicode, transposition not a one-operation edit; recursive memoized oracle |

Reference execution checks return types, exact integers/string/list outputs,
list-of-tuples for run encoding, preservation of input data and absence of
printing. The fixture uses JSON lists to describe tuples; the actual
implementation must return tuples. Topological sorting is checked by vertex
permutation and edge ordering, not by comparing with one arbitrary solution.
The empty graph and cyclic graphs legitimately return the same empty list.

### Ambiguity controls

- Vowels are restricted to literal ASCII a/e/i/o/u in either case. In
  particular, case folding non-ASCII letters must not accidentally count them.
- Celsius conversion uses the literal expression `9*c/5+32` with no explicit
  rounding. As a Python numeric task rather than symbolic real arithmetic,
  inputs are finite integers or floats for which the calculation (including
  intermediate steps) fits finite floating-point range. Ordinary Python float
  representation error is not additional rounding.
- Whitespace is Python's default `str.split()` behavior, not just U+0020.
- Rotations return a new shallow list even for zero rotation and never mutate
  the input. Matrices use lists, not tuples; transpose requires at least one row
  and one column, with equal row lengths.
- The graph's dictionary includes every vertex, including isolated/sink
  vertices. Every edge is directed and unweighted; both endpoints are present.
  The BFS result measures edges, not the number of visited vertices.
- Stair-climbing counts order-sensitive sequences. The O(1) storage requirement
  counts stored integers, not constant bits as the exact answer grows.
- Topological edge pairs are unique, oriented prerequisite → dependent,
  with endpoints in 0 through n−1; every valid topological ordering is accepted.
- A maximum subarray must be nonempty and contiguous, even for all-negative
  inputs. Edit distance allows individual insertions, deletions and
  substitutions only, each at unit cost, not swaps.

## Algorithmic complexity

The following are algorithm/source-level bounds, with time counted in
elementary operations under ordinary unit-cost arithmetic and expected hash
table access where used. Real Python arbitrary-precision arithmetic and
hashing can have additional bit-dependent costs. Additional space below
includes output and temporary data, measured in stored elements/integers
(not bits).

| Function | Time | Additional space including output |
|---|---|---|
| count_vowels | O(L) | O(1) |
| celsius_to_fahrenheit | O(1) numeric operations | O(1) |
| sum_digits | O(d) decimal digit extraction operations | O(1) stored integers |
| word_count | O(L) | O(L) for split words |
| diagonal_sum | O(n) | O(1) |
| rotate_right | O(n) | O(n) |
| encode_runs | O(L) | O(r) runs |
| transpose | O(R*C) | O(R*C) |
| gcd | O(log(min(abs(a),abs(b)))) Euclidean iterations for nonzero inputs | O(1) stored integers |
| first_unique_index | O(L) expected | O(u) distinct characters |
| shortest_distance | O(V+E) expected | O(V) |
| count_ways | O(n) arithmetic operations | O(1) stored integers |
| topo_order | O(n+E) | O(n+E) |
| max_subarray_sum | O(n) | O(1) |
| edit_distance | O((m+1)*(n+1)) | O(min(m,n)+1) |

L is string length, d is decimal digit count, r is number of runs, R/C are
matrix dimensions, u is number of distinct characters, V/E are graph
vertices/edges, and m/n are string lengths for edit distance.

The implementation uses one pass for vowels, digit extraction, word splitting,
main diagonal access and run encoding; modulo plus slices for rotation; zip
for transposition; Euclid's remainder loop; a two-pass frequency dictionary;
BFS and Kahn's indegree algorithm with deque; rolling integer recurrence for
stairs; Kadane's nonempty recurrence; and two DP rows for edit distance.
Eleven deterministic line-event growth probes double the input size and
check the expected linear/iteration-count or quadratic growth envelope,
without environment-sensitive wall-clock thresholds. Source-level checks
supplement the probes for queue operations, Euclid, and the required
constant-number-of-values/no-recursion storage patterns. Line events do not
measure hidden C-level operations or establish an asymptotic proof; the
algorithm analysis is also necessary.

## Script validation correction

The old native-script heuristic counted every Latin word in the prompt,
including the function signature. For example,
`shortest_distance(graph, start, goal)` and
`max_subarray_sum(nums)` exceed its three-word allowance before prose is
considered. These approved signatures must remain intact.

The narrow change in `src/validate_data.py` excludes only the second-line
standalone ASCII function signature from the native Latin-word count for a
schema-2 coding record if its reference contains the matching exact
`def ...:` header. The rest of the text remains subject to the existing
native-script and Latin-prose checks; the Romanized and other task rules
are unchanged. Regression cases reject foreign-script prose, mismatched
headers, appended English prose and non-coding uses of the exception.
No schema fields or prior dataset content were changed.

## Full candidate integrity and audit

The complete source-authoring target is now 150 intents and 1,500 prompts,
including 150 English controls. All seven expansion groups plus V5
are deterministically rebuilt with `require_complete=True` and compared
byte-for-byte against the concatenation of the eight component datasets.
The previous 1,350 records are preserved, with hashes pinned. Full-matrix
validation and intent-level allocation produce:

| Task | Prompts |
|---|---:|
| Chat | 200 |
| Factual | 200 |
| Summarization | 200 |
| Translation | 200 |
| Reasoning | 200 |
| Mathematics | 250 |
| Coding | 250 |
| Total | 1500 |

Train / validation / test: 840 / 180 / 480. The lexical audit checked
640,800 cross-split pairs at the existing threshold of 0.90 and found zero
intent overlaps, exact, normalized or near duplicates; the existing
structured translation payload audit also found zero issues across 432
cross-split pairs. These are lexical checks, not proof of semantic/template
independence or absence of model pretraining contamination.

- Coding batch SHA-256: `71f558231d0c17a7fb59c9a330fba25eb986195e569ddad5a806cfefc6bb6c38`
- Complete combined candidate SHA-256: `6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406`

The combined file is generated temporarily by the regression test; the eight
component files remain the versioned canonical records, pending final
consolidation. See `data/reviews/coding_expansion_audit.json`.

Run from repository root:

```text
python -m src.validate_data data/prompts/coding_expansion_candidate.jsonl --full-matrix
python -m pytest tests/test_coding_expansion.py -q
python -m pytest -q
```

## Limitations and remaining gates

The localized specifications received AI-assisted content checks, ordered
numeric-literal tests, exact signature checks, and selected literal
constraint checks. No independent human language verification is claimed.
Native-speaker review remains pending, and literal checks cannot prove
complete semantic equivalence.

These tests execute only the checked-in authored reference solutions.
They are **not** a secure runner for untrusted LLM outputs. The future
coding answer evaluator must isolate processes, constrain time/resources
and disable network access; keep references and hidden test cases out of
model prompts. The numeric, tuple and topological comparisons here should
inform judge calibration rather than automatically requiring model outputs
to match the reference source. No full benchmark or router gain is claimed.

Next: consolidate and version the complete 1,500-prompt candidate, review
and freeze its quality gates, calibrate judges, then run model sweeps and
held-out router/rewrite/auditor experiments.
