# Dataset review workflow

Review decisions are separate from the public dataset. A review records what a
reviewer assessed, not proof that the reviewer was human or fluent. The
project owner must recruit independent speakers and verify their eligibility.
Keep pseudonymous reviewer IDs and private artifacts separate from Git.

## Export

Run commands from the repository root. For the V3 candidate, export a fresh
sheet per language (example: Telugu):

```cmd
python -m src.review_dataset export-sheet --dataset data/prompts/multilingual_expanded_v3_candidate.jsonl --language te --output private_review/v3_telugu.csv
```

Use `ta`, `hi`, or `en` for the other languages; omit `--language` for all
600 prompts. The full dataset is loaded before filtering, so non-English
rows retain their English controls. The corresponding
`v3_telugu.metadata.json` binds the dataset version, normalized SHA-256,
language scope and exported prompt IDs. Preserve both files. Use a new
output name if either file already exists.

## Reviewer instructions

Prefer a UTF-8 CSV editor. If importing into a spreadsheet, import every
column as text and do not evaluate formula-like cells; exporting from a
spreadsheet can alter IDs, punctuation, or multiline text. Do not edit the
first nine source columns or the metadata. The importer accepts an unchanged
subset of exported rows, or the full sheet with unreviewed rows left blank.
It normalizes only CR/LF line endings in source cells, not spelling or
other whitespace.

Evaluate grammar, naturalness, script, semantic equivalence to the English
control, and reference correctness. English rows use `not_applicable` for
semantic equivalence; no-reference rows use `not_applicable` for reference
correctness. All other criteria are applicable. Use `pass`, `fail`,
`uncertain`, `not_reviewed`, or `not_applicable` where appropriate.

| Overall assessment | Requirements |
|---|---|
| accept | All applicable criteria pass, no suggested corrections |
| accept_with_corrections | All applicable criteria assessed pass/fail; concrete changed text or reference and reason |
| reject | All applicable criteria assessed pass/fail; at least one failure and reason |
| uncertain | Quality is unresolved; partial criteria and notes allowed |

Use semicolons between issues. Add a reason in issues or notes for any
correction/rejection. Put the full suggested replacement in its dedicated
correction column; do not change the original prompt/reference cells.
Reference-free tasks cannot acquire a reference via this review tool.
Leave all review columns blank for untouched rows (explicit
`not_reviewed` criterion values are also allowed). New imports must
explicitly mark non-applicable criteria for decisive assessments.

For a genuinely independent fluent human reviewer (example ID REV_001):

```cmd
python -m src.review_dataset import-annotations --csv private_review/v3_telugu_reviewed.csv --metadata private_review/v3_telugu.metadata.json --reviewer-id REV_001 --review-type human --output private_review/annotations/v3_telugu_rev_001.jsonl
```

Use `ai_assisted` if AI assisted the review, or `automated` for automated
checks; do not relabel an AI-generated decision as independent human
evidence. IDs must be distinct per reviewer/type. The CLI requires an explicit
review type. Reviews can be split across batches. Use new filenames for
follow-up batches; a later timestamp supersedes the same reviewer's earlier
annotation of the same prompt. If the dataset has moved, pass
`--dataset PATH` pointing to the same filename version and matching hash.
An edited dataset requires a fresh export and review. Legacy metadata is
supported when the original source columns match; old filtered exports
missing English controls must be regenerated.

Import validates every provided row before writing anything, including rows
with no completed assessment. Files are never overwritten unless
`--replace` is explicitly passed to import or coverage; back up valuable
files before using that flag. No-clobber output creation uses a local
filesystem supporting hard links (including NTFS). If a filesystem does not
support hard links, use a local NTFS or POSIX directory.

## Coverage

```cmd
python -m src.review_dataset coverage-report --dataset data/prompts/multilingual_expanded_v3_candidate.jsonl --annotations-dir private_review/annotations --output private_review/v3_coverage.json
```

Report version 2 measures current complete, coherent decisions, not just
non-uncertain overall labels. The denominator is the full dataset even
when reviewing a filtered sheet. Criterion coverage uses the number of
applicable prompts. For each reviewer/prompt the newest timezone-aware
timestamp wins; identical duplicates are counted once, different data with
a conflicting annotation ID or tied current decision is an error.
Stale dataset versions/hashes are excluded and counted. Invalid source
identity or row hash is an error. Distinct reviewers can disagree; the
report counts contested prompts separately.

- `coverage` counts unique prompts with at least one complete decisive
  review, including rejection and correction requests; it is not an approval
  rate. `overall_assessment_counts` is per current reviewer/prompt, not per
  unique prompt.
- `row_verified_coverage` separately counts complete decisions imported
  with an exact source-row binding. Legacy records lacking that binding
  remain visible as legacy evidence.
- `row_verified_review_type_coverage.human` is the coverage reported by
  human-labeled source-bound decisions, **not proof of reviewer identity,
  fluency or independence**. A human label must be verified by the owner.
- A prompt is unanimously accepted only when every current reviewer
  records complete acceptance. Pending, conflicting and rejected cases
  need adjudication. A correction decision does not certify the revised
  prompt; regenerate/fingerprint the candidate and review the revision.

Do not carry the V2 AI-assisted review over to V3. The next gate is independent
review of all 68 changed V3 prompts plus a stratified sample (and the held-out
intent forms called for in the roadmap). Record actual decisions, adjudicate
errors, and expand toward 150 independent intents. Do not report a 100%
coverage figure as full human approval.

## Repository hygiene

Review sheets, metadata and annotation batches belong in `private_review/`.
Raw model outputs, scores, local analyses and run artifacts are ignored by
default. Existing tracked files are unaffected by ignore rules; audit them
separately if necessary. Only explicitly vetted, non-sensitive public
aggregates and selected reproducibility evidence should be published, via
a dedicated staged-file review. Do not use `git add .`, and do not force-add
private artifacts. Do not publish API keys or reviewer identities.

```cmd
git check-ignore -v private_review/v3_coverage.json data/outputs/gemma4_pilot_001.jsonl data/scores/pilot_judge_v1.jsonl
python -m pytest -q tests/test_review_dataset.py
python -m pytest -q
```

The regression tests use synthetic review decisions and verify the real V3
export scope. Synthetic decisions are tests, not linguistic evidence.
