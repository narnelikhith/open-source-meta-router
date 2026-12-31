# Full multilingual dataset candidate

## Source and reproduction

The owner confirmed GitHub commit `2a0f655` (coding expansion, 770
passing Windows tests). This consolidation was implemented against the
local reconstruction of those committed artifacts; the remote commit
object itself was not fetched or independently verified. The pinned
component hashes below identify the actual input bytes.

| Component | Intent IDs | Intents | Prompts |
|---|---|---:|---:|
| V5 corrected base | INT006–INT065 | 60 | 600 |
| Chat | INT066–INT077 | 12 | 120 |
| Factual | INT078–INT089 | 12 | 120 |
| Summarization | INT090–INT101 | 12 | 120 |
| Translation | INT102–INT113 | 12 | 120 |
| Reasoning | INT114–INT125 | 12 | 120 |
| Mathematics | INT126–INT140 | 15 | 150 |
| Coding | INT141–INT155 | 15 | 150 |
| Total | INT006–INT155 | 150 | 1,500 |

Pilot INT001–INT005 remain outside the consolidated candidate. All eight
source JSONL files, manifests, intent definitions and the approved full
allocation remain unchanged. Each intent has one English control and all
three variants in each of Telugu, Tamil and Hindi. The ten renderings
share a split, task and difficulty; they are not ten independent
observations.

**Candidate:** `data/prompts/multilingual_full_candidate.jsonl`

**SHA-256:** `6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406`

**Status:** candidate, not frozen; final quality audit pending. All 1,500
rows retain machine provenance and unreviewed status. Independent human
verification count is zero. Historical V4 AI-assisted annotations
cannot be reported as review coverage of the consolidated fingerprint.

### Rebuild and checks

From the repository root, using the project's Python environment:

```console
python -m src.consolidate_dataset --check --audit
python -m src.validate_data data/prompts/multilingual_full_candidate.jsonl --full-matrix
python -m pytest -q
```

To generate a separate reproducible copy, including its audit:

```console
python -m src.consolidate_dataset --output-dir runs/consolidation_rebuild --audit
python -m src.consolidate_dataset --output-dir runs/consolidation_rebuild --check --audit
```

The inventory `configs/dataset_components.json` pins all eight component
JSONL SHA-256 values, original intent sources, component manifests,
the full allocation, expansion config and expected final fingerprint.
JSON metadata hashes use sorted keys, compact separators, UTF-8 and
no ASCII escaping, rather than raw indentation or line endings. JSONL
hashes use the exact LF bytes. The assembly requires all 150 allocated
intents exactly once and verifies component boundaries and counts,
manifest statistics, ID uniqueness, matrix completeness, approved
task/split assignments, metadata agreement and English source links.
It independently re-expands all intent definitions through
`src.expand_dataset` and the existing full-matrix validator, then
requires byte-identical equality to the ordered component concatenation.
No input row is edited, including references and provenance.

Translation source text, source/target languages and references must
match across all ten instruction variants. Math and coding references
must also agree across forms, and chat references remain null. For
localized factual, reasoning and summarization references, raw string
equality is not a valid semantic test. Existing source hashes and
reference tests guard against unauthorized changes; they do not certify
that every localized answer is accurate.

The consolidated manifest is deterministic: no wall-clock timestamp,
absolute paths or platform-specific line endings. The optional audit
recomputes the lexical prompt and translation-payload reports and fails
if any findings appear. Existing mismatched output files are never
overwritten. `--check` does not publish files. The generator uses the
existing safe hard-link publication helper (requires a filesystem
supporting hard links). Hashes detect unintended changes relative to
the inventory; they are not cryptographic signatures of a trusted
publisher. Future intentional corrections must use a new versioned
inventory, candidate, evidence and tests rather than silently changing
the pins.

## Distribution verification

| Task | Easy | Medium | Hard | Total |
|---|---:|---:|---:|---:|
| Chat | 70 | 70 | 60 | 200 |
| Factual | 70 | 70 | 60 | 200 |
| Summarization | 70 | 70 | 60 | 200 |
| Translation | 70 | 70 | 60 | 200 |
| Reasoning | 70 | 70 | 60 | 200 |
| Mathematics | 80 | 90 | 80 | 250 |
| Coding | 80 | 90 | 80 | 250 |
| Total | 510 | 530 | 460 | 1,500 |

| Language | Native | Romanized | Code-mixed | English | Total |
|---|---:|---:|---:|---:|---:|
| Telugu | 150 | 150 | 150 | 0 | 450 |
| Tamil | 150 | 150 | 150 | 0 | 450 |
| Hindi | 150 | 150 | 150 | 0 | 450 |
| English | 0 | 0 | 0 | 150 | 150 |
| Total | 450 | 450 | 450 | 150 | 1,500 |

| Split | Intent groups | Prompts | Share |
|---|---:|---:|---:|
| Train | 84 | 840 | 56% |
| Validation | 18 | 180 | 12% |
| Test | 48 | 480 | 32% |

References: 200 none, 200 translation, 270 exact and 830 short answer.
All rows use schema version 2. Detailed task-by-split and
task-by-difficulty tables are included in the manifest. Preserve the
approved allocation, including the intentionally uneven split sizes.

## Evidence and limitations

The versioned audit (`data/reviews/full_dataset_audit.json`) records
640,800 cross-split prompt pairs and 432 cross-split translation payload
pairs (40 payloads from 20 translation intents). There are zero intent
overlaps, exact duplicates, normalized duplicates and near-duplicate
findings under the existing audit. The near-duplicate rule compares
same-language normalized text at similarity threshold 0.90 with a
minimum length of 20; the payload check also includes sources versus
references. This is not proof against paraphrases, translated semantic
duplicates, shared task templates or training contamination. Public
benchmark material can be seen by later models.

The consolidated local regression suite passed **797/797 tests** (770
existing plus 27 consolidation cases). The owner still needs to run the
Windows checks after applying the patch. The regression suite exercises
the original reasoning, mathematics and
coding reference checks and the existing expansion-specific invariants;
consolidation tests additionally cover corrupt and missing sources,
bad checksums, Windows line endings, duplicate IDs, missing variants,
metadata and reference conflicts, reproducibility and output protection.
Exact equality of references is an integrity check, not a new
independent solution test. Previously authored executable tests cover
specified and generated cases but cannot prove every solution's
correctness or worst-case complexity. Script checks are heuristic,
especially for Romanized and code-mixed text; linguistic accuracy,
register, semantic equivalence, difficulty and underspecified tasks
require review.

## Next quality gate (before freeze or full sweep)

1. Review all candidate intents and their ten sibling renderings for
   naturalness, task equivalence, reference validity, ambiguity and
   translation payload/target accuracy. Verify numerical and coding
   constraints independently of the supplied answer. Record uncertainty.
2. Supplement surface leakage detection with semantic similarity and
   intent/template review; examine borderline examples across splits.
   Never adjust test membership to improve a measured result.
3. Collect fingerprint-bound review annotations. If independent
   qualified human reviewers are unavailable, identify AI-assisted
   review as such and disclose the limitation explicitly. Do not reuse
   historical annotations to claim current coverage.
4. Reconcile proposed corrections in a new version, with old/new hashes
   and a reproducible change ledger. Rerun full validation, reference
   checks and leakage audits. Freeze only after documenting the final
   quality decision and unresolved limitations.
5. Keep the test split held out of routing training, prompt tuning and
   model selection. Send only prompt text (not references or split
   labels) to candidate answer models. Group evaluation and uncertainty
   estimates by intent rather than treating correlated variants as
   independent samples.

This milestone reaches the authored dataset size, not the full
research goal. Model sweep, calibrated judging, token/cost analysis,
learned routing, route-and-rewrite evaluation, auditor validation and
application integration remain separate gates.
