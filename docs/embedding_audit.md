# Multilingual embedding leakage audit

## Status and scope

Source checkpoint: owner-confirmed GitHub commit `1f1dc23`. The patch is
tested against the local reconstruction of that checkpoint. The full
candidate remains byte-identical (SHA-256
`6511e25c9cdcfa0865ec8c3d9dd63e9095e831077616149271fa6a69e97fb406`).
The existing 136 concept candidates remain intact. This is an additional
automated screening method, not a review approval or a freeze.

**Execution status at patch preparation:** configuration and dataset checks
and synthetic-vector regression tests executed locally. The execution
environment lacks PyTorch, Transformers, and cached E5 weights; the
allowed network does not include Hugging Face/PyPI. Real inference was
not executed. No calibrated numerical cutoffs, real embedding candidate
counts, or leakage conclusions are published. The owner can run the
pinned encoder offline after downloading its public files on Windows.
The result is an ignored machine-readable local report for subsequent
adjudication. Passing the synthetic tests is not model validation.

## Encoder selection

| Model | Published architecture / storage | License | Decision |
|---|---|---|---|
| [Multilingual E5 small](https://huggingface.co/intfloat/multilingual-e5-small) | 12 layers, 384 dimensions; ~471 MB float32 weights (~118M parameters); up to 512 tokens | MIT | Selected for the first CPU sweep |
| [LaBSE](https://huggingface.co/sentence-transformers/LaBSE) | 768 dimensions, 256-token Sentence Transformers configuration; ~1.88 GB main weights (~470M parameters) | Apache-2.0 | Optional future comparison, not executed |

E5 uses XLM-R multilingual tokenization and multilingual contrastive
training. The [XLM-R language list](https://github.com/facebookresearch/XLM/blob/main/README.md) includes Hindi, Tamil, Telugu and romanized versions, but this does not establish E5 accuracy on those forms. LaBSE is trained to align translations in a shared space
([paper](https://arxiv.org/abs/2007.01852)). Both are candidates for native
Indic-language text, not guaranteed reliable on Hindi, Tamil and Telugu
Romanization or code mixing. E5's model card explicitly cautions about
low-resource language quality. The choice is based on architecture,
multilingual suitability and CPU footprint, not a measured E5-vs-LaBSE
accuracy comparison on this benchmark. A 32 GB RAM laptop should have
ample room for E5's weights, but inference speed and peak memory have
not been measured.

The [pinned model tree](https://huggingface.co/intfloat/multilingual-e5-small/tree/fd1525a9fd15316a2d503bf26ab031a61d056e98)
and [weight checksum](https://huggingface.co/intfloat/multilingual-e5-small/blob/fd1525a9fd15316a2d503bf26ab031a61d056e98/model.safetensors)
are public. `configs/embedding_audit.json` binds the model revision,
weight SHA-256, expected dataset SHA-256 and canonical concept-report
digest. Download only six required files (~493 MB including tokenizer),
not alternate ONNX, pickle or OpenVINO weights. Use attention-mask mean
pooling, unit L2 normalization, float32 vectors, and the model-card
recommended symmetric `query: ` prefix for every language. CPU only,
batch size 16, four Torch threads, no remote code, safetensors only.
Truncation at 512 tokens is explicitly recorded before encoding.
The primary inference libraries are pinned; Python, platform, installed
NumPy and other direct inference package versions, code hash and all
model file digests enter the cache key. This does not guarantee bitwise
identity across hardware, BLAS or unpinned transitive dependencies.

## Windows execution (CMD, from repository root)

The existing Python 3.12 virtual environment is sufficient if dependency
installation succeeds. Install the CPU wheel from its official index
first (no GPU or paid API is required):

```bat
python -m pip install torch==2.8.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-embeddings.txt
python -m src.audit_embeddings --check
python -m src.audit_embeddings --prepare-model
python -m src.audit_embeddings --run
```

Use `python -m ensurepip --upgrade` first only if pip is missing. Internet
is required for package installation and model preparation, not for
`--run`. Package downloads and model preparation do not upload the
dataset or use inference APIs. Preparation resolves only the pinned
snapshot; inference resolves that same snapshot with local-only mode
and rechecks the published weight hash. No other model is substituted.
If preparation fails, stop and diagnose the actual error. Do not
replace the model revision or invent a result. The cache is under
`runs/embedding_audit/cache/`, already Git-ignored. The report is
`runs/embedding_audit/report.json`, replaced atomically on successful
execution. A failed run does not replace an earlier report; check the
terminal exit status. The exact cache binds all ordered inputs, model
file hashes, runtime and encoder settings; identity/ID/shape/checksum/
finite/norm errors fail closed. Caching does not authenticate an
untrusted file: keep it local and never import other people's caches.

## Views, calibration and findings

- **Full prompts:** all 1,500, every task and language form. Compare
  640,800 cross-split prompt pairs, 6,408 distinct intent pairs. Reduce
  each to its maximum-scoring pair, retaining IDs, text, forms, splits
  and truncation flag. Common coding/summarization boilerplate may
  dominate a score. In addition, compare all 6,750 within-intent pairs,
  reporting percentiles by task, language pair and form pair and
  each group's lowest pair.
- **Translation instructions:** 200 localized instruction strings
  only. Describe 900 within-intent scores and cross-split distributions
  by same/different target language. These scores are explicitly not
  leakage candidates: instructing translation into the same language
  is expected across different translation tasks.
- **Payloads:** 20 translation intents × source and target reference
  once per intent; 40 vectors, 432 cross-split comparisons and 20
  within-intent source/reference comparisons. Includes source/source,
  source/reference, and reference/reference across translation
  directions. Reject inconsistent sibling payloads or instruction
  decomposition. Target reference texts are used only by this
  dataset-quality audit, never fed into evaluated routing models.

Calibration anchors are explicit in the config: 42 positive and 39
negative full-prompt pairs; seven positive and 12 negative payload
pairs. Positives use selected matching intent siblings or matching
translation source/reference texts; negatives include unrelated
topics and hard contrasts with similar templates (DNS versus CPU cache,
arithmetic versus geometric sequences, library hours versus equipment
loan, etc.). Labels and rationales are AI-assisted provisional
judgments from this dataset, not independent bilingual assessments.
They use only train/validation, not test rows, and are not statistically
independent. Truncated anchors are excluded and disclosed; if either
class is empty calibration fails. The score is cosine in [-1,1].
Select the threshold on these anchors maximizing balanced accuracy;
ties prefer positive recall then the lower cutoff. Report measured
anchor scores, confusion counts, and sensitivity at threshold ±0.03.
Full and payload views have separate calibrated thresholds. Instruction
scores have no leakage threshold. The numerical threshold is determined
by real inference; it is not a predetermined universal E5 score.

The maximum over up to 100 comparisons per intent pair introduces a
multiple-comparison effect. The anchor metrics are pair-level in-sample
descriptions, not calibrated intent-level leakage probabilities.
High priority means at least 0.03 above the view threshold with an
untruncated witness, not a confirmed error. Other candidates still
require review. All comparison counts include truncated pairs but flag
truncation and do not give truncated witnesses high priority.
Within-intent low scores can indicate translation drift or encoder
failure; they do not establish linguistic faults. Report overlapping,
new and concept-only pairs relative to the 136 existing concept
candidates, their maximum scores in applicable views, and rank new
pairs by the largest margin above the corresponding view threshold
with evidence. Compare and adjudicate the actual text, constraints,
numbers, inputs and output specifications, not just the score.
Concept-only pairs remain unresolved, not cleared.

The output is descriptive and automated. No semantic model can certify
the absence of leakage, guarantee semantic equivalence, establish
independent human review, or detect pretraining contamination. Small
calibration samples, cross-language/script performance differences,
limited contexts, template effects, shared payloads and the use of
reference translations that may themselves contain errors all limit
interpretation. Real-run scores may change slightly with numerical
runtime differences. A large candidate list or poor anchor separation
is grounds to revise the method, not suppress findings. Review all
new candidates and the previously flagged concept pairs before
applying any corrections or freezing the benchmark.

## Tests and next checkpoint

`python -m pytest tests/test_embedding_audit.py -q` exercises snapshot
binding, structured views, development-only calibration, synthetic
cosine matrices, cache integrity, full comparison counts, candidate
deduplication and report serialization without downloading a model.
`python -m pytest -q` runs the complete regression suite. The synthetic
fixture is intentionally not written as a real report, and it tests
analysis logic, not encoder accuracy. The next checkpoint requires an
actual pinned CPU run, inspection of its report and human/AI-assisted
adjudication with honest provenance.

## Follow-on cache analysis

The owner subsequently supplied an actual run report and all three vector
caches. The cache-bound recomputation and targeted review are documented in
[semantic leakage triage](embedding_triage.md). This does not replace the
original run report or imply final leakage adjudication.
