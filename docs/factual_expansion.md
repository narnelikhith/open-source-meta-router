# Factual dataset expansion

The second full-expansion batch covers INT078–INT089 from the committed
allocation. It adds 120 machine-authored prompts (12 independent intents,
ten variants each), each with a reference. The 600 V5 records and 120
chat records are unchanged. Together the three components contain 840
candidate prompts, 84 intents, and 540/110/190 train/validation/test rows.
The pilot remains separate.

## Reference evidence

The following sources were consulted on 30 December 2026 to check the
conceptual content of the English references. The prompt and reference
wordings are newly authored, not quotations of the source texts. The
nine Indic variants per intent were composed from the same answer
requirements, with an AI authoring-stage consistency check. This does
not establish independent linguistic verification, and source agreement
does not validate every translation.

| Intent | Key answer requirements | Supporting sources |
|---|---|---|
| INT078 | Sound requires a material medium; no ordinary sound propagation in a vacuum. | [OpenStax Physics, types of waves](https://openstax.org/books/physics/pages/13-1-types-of-waves) |
| INT079 | Approximately zero degrees Celsius, pure water at ordinary standard atmospheric pressure. | [OpenStax Chemistry, measurements](https://openstax.org/books/chemistry-atoms-first/pages/1-4-measurements) |
| INT080 | Conventional filename suffix .pdf. | [CLARIN standards information](https://standards.clarin.eu/sis/views/view-format.xq?id=fPDF); [TCEQ format help](https://www.tceq.texas.gov/help/help_pdf.html) |
| INT081 | Roots, especially root hairs, absorb water and minerals. | [OpenStax Biology 2e, roots](https://openstax.org/books/biology-2e/pages/30-3-roots) |
| INT082 | Axial tilt changes sunlight angle and day length; opposite hemispheric seasons, not distance alone. | [NASA Space Place](https://spaceplace.nasa.gov/seasons/en/) |
| INT083 | Energetic molecules preferentially escape; evaporation draws energy from the liquid and wet surface, cooling them when net heat loss occurs. | [OpenStax University Physics 2, kinetic theory](https://assets.openstax.org/oscms-prodcms/media/documents/University_Physics_Volume_2_-_WEB.pdf#page=104); [OpenStax College Physics, phase changes](https://openstax.org/books/college-physics/pages/14-3-phase-change-and-latent-heat) |
| INT084 | Identical ideal series batteries with additive polarity: voltages sum, Ah capacity unchanged compared to one battery. | [Victron Energy, series and parallel batteries](https://www.victronenergy.com/knowledge-articles/2026/10/23/batteries-in-series-or-parallel) |
| INT085 | One or more columns identifying a row; combined value unique, every component non-null; SQL NULL is not a zero or an empty string. | [PostgreSQL constraints, primary keys](https://www.postgresql.org/docs/current/ddl-constraints.html) |
| INT086 | Receiver window protects receive-buffer space; congestion window bounds load on network paths. | [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html); [RFC 5681](https://www.rfc-editor.org/info/rfc5681/) |
| INT087 | Mitosis: one nuclear division, typically two cells, chromosome count preserved, essentially identical genomes; meiosis: two divisions, typically four haploid products, genetic variation through crossing over and independent assortment. | [OpenStax Biology 2e, meiosis](https://openstax.org/books/biology-2e/pages/11-1-the-process-of-meiosis); [chapter summary](https://openstax.org/books/biology-2e/pages/11-chapter-summary); [cell growth and division](https://openstax.org/books/anatomy-and-physiology-2e/pages/3-5-cell-growth-and-division) |
| INT088 | Subsonic moving source, stationary observer and medium: higher frequency approaching, lower receding, because of wavefront spacing. | [OpenStax University Physics, Doppler effect](https://openstax.org/books/university-physics-volume-1/pages/17-7-the-doppler-effect) |
| INT089 | Private signing key, corresponding trusted public verification key; origin and integrity checks, not secrecy. | [NIST CSRC digital signature glossary](https://csrc.nist.gov/glossary/term/digital_signature) |

The reference for INT079 uses the conventional classroom approximation;
accept equivalent unit spellings. INT080 is the only exact-type intent,
with the literal .pdf reference in all ten variants. All other references
use short-answer scoring, including scientific explanations. Do not
score exact string matching on translated terminology or paraphrases.
The TCP question concerns protocol mechanisms, not a guarantee against
all losses. INT087 assumes a typical diploid starting cell, not the
production of four functional eggs. INT089 assumes appropriate trusted
key association and a sound implementation.

## Linguistic and structural gate

The authoring pass preserves the split and difficulty assignments,
uses script-specific prompts and references, and adds explicit
subsonic motion for INT088 to avoid ambiguity. Native and Romanized
variants use technical loanwords where needed; the strength of
code-mixing and naturalness of the terminology remain review targets.
In particular, check translations of NULL, primary key, meiosis,
independent assortment, congestion window, and public-key signature.
No independent human reviewer was involved. All 120 records are
machine/unreviewed. Source URLs live in this documentation rather than
being appended to model-facing prompts or answers.

The English controls were compared with the original eight factual
intents and the 12 chat additions; none are exact repetitions of an
existing goal. Topic proximity (e.g., networking and cell biology)
does not by itself establish leakage, and a full semantic overlap
review of the completed benchmark is still necessary.

The existing generator produces 120 records, with 60/10/50
train/validation/test prompts. Regression checks validate the complete
language-form matrix, byte-identical rebuild, manifest and parent
fingerprints, reference presence, exact literals, and the combined
840-record dataset. The combined lexical audit reports 182,900
cross-split comparisons and zero observed findings at threshold 0.90.
It is not proof of absence of semantic duplicates.

    python -m src.validate_data data/prompts/factual_expansion_candidate.jsonl --full-matrix
    python -m pytest tests/test_factual_expansion.py -q

The remaining 66 new intents (660 prompts) cover summarization,
translation, reasoning, mathematics and coding. The combined candidate
is not ready for the full sweep until these and the review gates are
complete.
