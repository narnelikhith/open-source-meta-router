

\# DS05 - Multilingual Dataset Generation Strategy



\## 1. Objective



Construct a multilingual benchmark dataset for evaluating

and training a language-aware LLM routing system.



The expanded dataset contains 60 independent intents and

600 prompt variants.



The original 50-prompt pilot remains separate.



\## 2. Language Distribution



\- English: 60 prompts

\- Telugu: 180 prompts

\- Tamil: 180 prompts

\- Hindi: 180 prompts



Each intent contains one English variant and three variants

for each supported Indic language:



\- Native script

\- Romanized

\- Code-mixed



\## 3. Task Distribution



| Task | Intents | Prompts |

|---|---:|---:|

| Chat | 8 | 80 |

| Factual | 8 | 80 |

| Summarization | 8 | 80 |

| Translation | 8 | 80 |

| Reasoning | 8 | 80 |

| Mathematics | 10 | 100 |

| Coding | 10 | 100 |

| Total | 60 | 600 |



\## 4. Dataset Splits



| Split | Intents | Prompts |

|---|---:|---:|

| Train | 42 | 420 |

| Validation | 9 | 90 |

| Test | 9 | 90 |



Use the existing allocation file and seed 42.



All variants of an independent intent must remain in

the same split.



Do not reassign splits based on observed model performance.



\## 5. Difficulty Distribution



For each eight-intent task:



\- Easy: 3

\- Medium: 3

\- Hard: 2



For each ten-intent task:



\- Easy: 3

\- Medium: 4

\- Hard: 3



Overall planned distribution:



\- Easy: 21 intents

\- Medium: 23 intents

\- Hard: 16 intents



Difficulty labels are provisional human-defined categories,

not empirically calibrated difficulty measurements.



\## 6. Generation Procedure



1\. Select the assigned intent identifier and task.

2\. Define the underlying task and expected outcome.

3\. Create the English control prompt.

4\. Prepare a reference answer where applicable.

5\. Generate native-script Indic variants.

6\. Generate natural Romanized variants.

7\. Generate natural code-mixed variants.

8\. Check semantic consistency across all ten variants.

9\. Save the intent in its task-specific JSON batch.

10\. Validate the batch using the existing expansion pipeline.



The English control is an anchor for semantic consistency,

not a requirement for literal word-for-word translation.



\## 7. Language Requirements



Native-script variants should use the appropriate script.



Romanized variants should use natural transliteration

rather than mechanical character substitution.



Code-mixed variants should contain meaningful mixing

of the Indic language and English.



All variants must preserve the underlying task,

constraints and expected outcome.



Avoid unnatural phrasing introduced solely to satisfy

script validation.



\## 8. Task-Specific Requirements



\### Chat



Use realistic conversational requests and practical advice.



Avoid requiring a single exact answer for open-ended tasks.



\### Factual



Prefer stable, verifiable facts.



Avoid questions that depend on current news, prices,

live statistics or changing public information.



Verify reference answers independently.



\### Summarization



Provide the source passage inside the prompt.



Preserve important facts across localized source passages.



References should capture the main information without

introducing unsupported claims.



\### Translation



Use Schema V2 structured translation metadata:



\- instruction

\- source\_text

\- source\_language

\- target\_language



Keep source text, source language, target language and

reference consistent across all ten variants.



Only the instruction language and presentation should vary.



Construct the full prompt using instruction, two newline

characters and source\_text.



\### Reasoning



Use clearly defined problems with sufficient information.



Avoid ambiguous assumptions and multiple unintended answers.



Provide independently checked reference solutions.



\### Mathematics



Include arithmetic, algebra, probability and other

appropriate mathematical reasoning tasks.



Preserve numerical values, units and constraints across

all language variants.



Verify calculations and reference answers independently.



\### Coding



Include programming tasks with clear requirements.



Preserve programming language, input-output constraints

and expected functionality across all variants.



Prefer tasks that can be checked using deterministic tests.



Reference code must not be described as execution-verified

unless actual execution has been performed.



\## 9. Reference Answer Policy



References must follow the existing dataset schema.



Use null references only where the task does not require

a fixed reference answer.



Allow alternative valid translations, equivalent mathematical

answers and functionally correct code implementations.



Reference answers are not automatically assumed correct.



\## 10. Provenance and Reproducibility



Generated records initially use:



\- provenance: machine

\- review\_status: unreviewed



Record the actual generation model, model version, date

and generation instruction version when available.



Do not fabricate unavailable metadata.



Preserve original source batches.



Use the existing dataset manifest implementation to

record dataset statistics and SHA-256 fingerprints.



Generation instruction version: ds05-v1



\## 11. Leakage Prevention



Do not reuse the original pilot intent identifiers.



Avoid duplicate and paraphrased intents across splits.



Run the existing lexical leakage auditor.



Review potential semantic overlap separately.



Lexical auditing alone cannot establish the absence

of semantic leakage.



Do not tune the router using held-out test outcomes.



\## 12. Review Requirements



Before treating the dataset as a research-quality benchmark:



\- Review factual references.

\- Check mathematical solutions.

\- Verify executable coding references where possible.

\- Review native-script language quality.

\- Review Romanized language naturalness.

\- Review code-mixed language naturalness.

\- Check semantic equivalence across variants.

\- Check translation source and target consistency.

\- Investigate potential semantic leakage.



Do not mark records as human-reviewed without actual

human review.



\## 13. Benchmarking Policy



Dataset generation and model benchmarking are separate stages.



Use the established four candidate models.



Use evaluation protocol v2 for expanded dataset responses.



Do not use candidate model outputs or test-set performance

to modify prompts for favorable routing results.



Independent judge evaluation and human review are required

to assess automated scoring reliability.



\## 14. Acceptance Criteria



DS05 is complete when:



\- All seven intent batches exist.

\- All 60 assigned intent identifiers are covered.

\- All 600 prompt variants are generated.

\- Task and language distributions match the configuration.

\- Split assignments match the allocation file.

\- Structural validation passes.

\- A dataset manifest is generated.

\- Lexical leakage findings are inspected.

\- Source batches and dataset artifacts are versioned.



DS05 completion establishes dataset construction,

not final linguistic quality or router accuracy.



Content review and semantic leakage assessment continue

in DS06.



\## 15. Resource Constraints



Use the existing repository and installed dependencies.



Avoid paid API calls during dataset construction.



Generate and validate one task batch at a time.



Do not introduce additional infrastructure unless an

identified blocker requires it.
