# Swahili RAG: spec

Same pattern as the Yorùbá RAG. Yorùbá must keep working exactly as before.

## Data (R1)
- Notebook: `notebooks/creation_dataset_rag_swahili.ipynb`, a mirror of `creation_dataset_rag.ipynb`.
- Output: `dataset_rag_swahili.csv` in the repository root, with the same 4 columns.
- `language` is `swa` (or `eng` for GSM8K). `search_context` is `Swahili | English`.
- Labels are the same as in Yorùbá, with `Swahili` in place of `Yorùbá`, for example `[Reading Passage (Swahili)]`.

| Source | Config | Rows |
|---|---|---|
| AfriMGSM | `swa` | 258 |
| AfriMMLU | `swa` | 608 |
| Belebele | `swh_Latn` | 900 |
| MAFAND-MT | `en-swa` | 6,552 |
| GSM8K | `main`, English | 7,473 |

MAFAND has about 30,000 Swahili pairs. Take 6,552 (seed 42), as many as in Yorùbá: news doesn't bury the school lessons, and indexing takes as long as for Yorùbá. First drop repeated pairs, untranslated pairs, and pairs whose Swahili/English length ratio is outside 0.4 to 2.5.

## Pipeline (R2)
- One settings object per language in `src/modules/rag/languages.py`: name, CSV, collection, prompt, section heading.
- Collection: `hack4edu_swahili`. Yorùbá stays in `hack4edu_collection`.
- `RAG_LANGUAGES` (environment, comma-separated) says which languages load at startup. Default: `yoruba`.
- `POST /ask/rag` accepts an optional `language`: `yoruba` (default) or `swahili`. A language that is not loaded returns a clear error, not a crash.
- Answer sections: `### Maelezo kwa Kiswahili` first, then `### Explanation in English`.
- The Yorùbá prompt text must not change, not even one character.

## Not in this session
The website, Docker, and any real run with Qdrant and Gemma (R4, author).
