# RAG

Finds the 3 most relevant verified lessons and makes Gemma answer from them, in English and Yorùbá or Swahili.

## Files
- `build_rag_runtime.py`: start here, it connects everything
- `languages.py`: CSV, collection, prompt and heading of each language
- `loaders/`: puts a language's CSV into Qdrant
- `storage/`: Qdrant connection and embedding models
- `retriever/`: the top-3 search
- `prompts/rag_prompt.py`: Yorùbá tutor prompt, model settings and the answer chain
- `prompts/rag_prompt_swahili.py`: Swahili tutor prompt, same rules and examples
- `prompts/router_prompt.py`: optional router, off by default

## Rules
- `RAG_LANGUAGES` says which languages load at startup, for example `yoruba,swahili`. Default: `yoruba`. Always keep `yoruba` in it: the website doesn't send `language`, so without it the website gets a 503.
- Changed a rule in one tutor prompt? Change it in the other too.
- Changed the dataset? Delete the Qdrant collection so it is indexed again.
- The website reads the section headings of the answer. Don't rename them only here.
- A new language needs its own tutor and router examples, checked by a speaker, and its name in `ask_models.py`.

## Check
- `uv run pytest tests/rag -q` (no model or server needed)
- `uv run ruff check src/modules/rag/languages.py tests/rag`
- For real answers, start the backend and ask a question at `/docs`.
