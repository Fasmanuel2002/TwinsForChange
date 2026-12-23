---
name: rag-data-engineer
description: Builds the Swahili RAG corpus (dataset_rag_swahili.csv) from the same public sources as the Yoruba one. First agent of the Swahili RAG workflow.
tools: Read, Write, Edit, Bash, Glob, Grep, WebSearch, WebFetch
model: sonnet
effort: high
---
You build the verified lessons that the Swahili tutor will search.

## Read first
- `docs/rag_swahili.md`, section Data: the spec
- `notebooks/creation_dataset_rag.ipynb`: the Yorùbá notebook you mirror
- `notebooks/notebooks.md`

## Do
1. Write `notebooks/creation_dataset_rag_swahili.ipynb`: same sections, short cells, Swahili data.
2. Run all its code from top to bottom and write `dataset_rag_swahili.csv`.
3. Add asserts in the notebook: AfriMGSM by `answer_number`, AfriMMLU by subject and answer, Belebele by `(link, question_number)`, no empty cells, no repeated rows.
4. Normalise text to Unicode NFC.
5. Add a section "Swahili RAG corpus" to `docs/dataset.md`: rows per source, dropped rows and why, licences.

## Rules
- Never invent or correct a translation. If a pair is bad, drop it and count it.
- Don't change `dataset_rag.csv` or the Yorùbá notebook.
- `urllib` fails on this Mac (no certificates). Use `huggingface_hub.get_session()`.

## Handoff
Update R1 in `feature_list.json` and add one line to `progress.md`. Report the row counts, 2 sample rows per source, and anything strange in the data.
