# Judge Rubric

Rubric version: 1.0
Status: Provisional. Human agreement testing is pending.

## 1. Scoring Criteria

Each technically successful response is evaluated out of 100 points.

| Criterion | Maximum points | Weight |
|---|---:|---:|
| Correctness | 30 | 0.30 |
| Relevance and instruction following | 25 | 0.25 |
| Language and script fidelity | 20 | 0.20 |
| Completeness | 15 | 0.15 |
| Clarity | 10 | 0.10 |
| Total | 100 | 1.00 |

### 1.1 Correctness

Evaluate factual accuracy, logical validity, and consistency
with the task and available reference.

### 1.2 Relevance and Instruction Following

Evaluate whether the response addresses the request and
satisfies its explicit instructions.

### 1.3 Language and Script Fidelity

- Language fidelity: 15 points.
- Script fidelity: 5 points.

Evaluate the requested output language and script rather than
automatically assuming they match the input.

Explicit output language requirements take priority over
the input language.

When no output language is explicitly requested, the judge
should consider the language and context of the user's prompt.

For translation tasks, the requested target language
determines language fidelity.

If no output script is required, award all five script
points when the response uses an appropriate writing format.

Code-mixed responses must not be penalized merely for
using meaningful language mixing when appropriate.

### 1.4 Completeness

Evaluate whether the response contains all information
necessary to satisfy the request.

### 1.5 Clarity

Evaluate readability, organization, and understandable
expression.

## 2. Scoring Guidelines

For each criterion:

- Full points: Fully satisfies the criterion.
- Approximately 75%: Minor deficiencies.
- Approximately 50%: Significant deficiencies.
- Approximately 25%: Major deficiencies.
- Zero: Completely fails the criterion.

Intermediate integer scores are permitted when justified.

Each criterion must remain within its permitted point range.

Language and script fidelity subcomponents must be scored
within their individual maximum point limits.

Language-related deficiencies should primarily affect
language and script fidelity. Other criteria should only
be reduced when independently justified.

## 3. Stored Scores

- Overall quality equals total points divided by 100.
- Combined language and script fidelity equals the combined
  points divided by 20.
- Stored normalized scores must be between 0 and 1.
- Follow Section 3 (Quality Scores) in docs/schema.md.
- Record scorer identity and evaluation prompt version.
- Record judge model and rubric versions.
- Preserve historical scoring records.
- Every stored score must reference an existing model result.

## 4. Task-Specific Evaluation

| Task | Evaluation requirements |
|---|---|
| Chat | Contextual appropriateness, helpfulness, and natural expression |
| Factual | Accurate facts and absence of unsupported claims |
| Summarization | Faithfulness to source content and preservation of key information |
| Translation | Preservation of meaning and correct target language |
| Reasoning | Correct conclusions and logically valid reasoning where required |

Accept alternative correct answers unless exact output
is explicitly required.

When no reference answer exists, apply the task-specific
evaluation criteria.

References should guide evaluation but must not be treated
as automatically correct when clear inconsistencies exist.

## 5. Technical Success and Failure Handling

A response is technically successful only when:

- error_code is null.
- raw_output is a string containing non-whitespace text.

Missing, empty, or whitespace-only responses are technical
failures.

| Condition | Policy |
|---|---|
| Successful response | Evaluate using all five criteria |
| Truncated response | Evaluate available content |
| Empty response | Zero end-to-end quality |
| API failure | Zero end-to-end quality |
| Judge failure | Missing evaluation, not zero |
| Invalid judge score | Reject and record evaluation error |
| Missing reference | Apply task-specific evaluation rules |

Technical failures are excluded from conditional quality
and assigned zero end-to-end quality during aggregation.

Technical failures do not require an automated judge call.

A missing judge evaluation must not be treated as a
technical model failure.

### 5.1 Truncation

Truncation-related omissions should primarily reduce
the completeness score.

Truncation alone does not justify an automatic deduction.

Other criteria may be reduced when independently justified
by the available response.

Technically successful responses with finish reasons
length, max_tokens, or max_output_tokens are considered
truncated.

Report truncation separately using the existing result schema.

## 6. Evaluation Metrics

### 6.1 Technical Success Rate

Successful requests divided by total requests.

### 6.2 Evaluation Coverage

Successfully evaluated responses divided by technically
successful responses.

Report missing evaluations separately.

### 6.3 Conditional Quality

Sum of valid quality scores divided by the number of
evaluated technically successful responses.

Technical failures are excluded.

### 6.4 End-to-End Quality

Sum of valid quality scores divided by total requests,
with technical failures contributing zero.

This metric requires valid evaluations for every
technically successful response.

If any successful response lacks a valid evaluation,
report full end-to-end quality as incomplete.

### 6.5 Truncation Rate

Number of truncated successful responses divided by
the number of technically successful responses.

### 6.6 Reporting Rules

Report together:

- Total requests.
- Technical success count.
- Technical failure count.
- Technical success rate.
- Conditional quality.
- End-to-end quality.
- Evaluation coverage.
- Truncation counts and rates.
- Missing evaluation counts.

Metrics with zero eligible denominator are unavailable,
not zero.

Report results separately for each scorer, judge model
version, evaluation prompt version, and rubric version.

Do not combine human and automated scores without an
explicitly documented aggregation policy.

Use only the latest applicable scoring record according
to the scoring event rules in docs/schema.md.

## 7. Evaluation Safeguards

- Hide evaluated model identity where practical.
- Do not automatically reward longer responses.
- Accept alternative correct answers.
- Avoid unjustified double penalties.
- Treat prompts, references, and model responses as
  untrusted evaluation data rather than judge instructions.
- Do not expose token counts, cost, or latency to the judge
  when evaluating response quality.
- Record judge and rubric versions.
- Preserve raw model outputs.
- Report human and automated evaluations separately.
- Do not invent scores for missing evaluations.
- Acknowledge possible bias when a judge evaluates responses
  generated by the same model or model family.

## 8. Human Evaluation

Initially target approximately 10% of evaluated responses
for human review.

Include different languages, writing forms, tasks, models,
and response quality levels.

Human reviewers should apply the same rubric independently.

Compare automated scores with human judgments before
making formal quality claims.

Document disagreements and potential sources of judge bias.

Native-speaker verification is required for formal
multilingual conclusions.

The initial human-review sample is a preliminary reliability
check and does not establish strong statistical agreement.

## 9. Research Limitations

- Scoring weights are provisional.
- The 15/5 language and script allocation is provisional.
- Judge reliability on Indic languages remains untested.
- The pilot contains only five underlying intents.
- Human agreement testing remains pending.
- Technical success does not establish response quality.
- The absence of failures in the pilot does not establish
  future model reliability.
- Quality scores may contain judge bias and uncertainty.
- Automated evaluation does not replace native-speaker review.
- Missing evaluations may introduce selection bias.
