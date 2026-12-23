

\# Multilingual Intent Generation



This directory stores the source intent batches used to

construct the expanded multilingual dataset.



\## Planned Files



\- chat.json

\- factual.json

\- summarization.json

\- translation.json

\- reasoning.json

\- mathematics.json

\- coding.json



Each batch contains a JSON array of independent intent objects.



The authoritative task and split assignments are defined in:



data/prompts/intent\_allocation.json



Each intent contains ten language and script variants.



All generated records initially have machine provenance

and unreviewed status.



Source intent files must be preserved for reproducibility.



The original pilot dataset must not be modified.



Final JSONL datasets are produced using the existing

src.expand\_dataset pipeline.



Generated content is provisional until reviewed.
