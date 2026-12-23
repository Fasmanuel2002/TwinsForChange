

## Stack

### Frontend (`site/`)
- Angular 22 (the version in `site/package.json`), TypeScript in strict mode, standalone components, Signals for state, and plain CSS (custom properties, Grid, Flexbox).
- The project lives in `site/` and is created with the Angular CLI, with routing enabled. Prerender the static route (`/architecture`) with `@angular/ssr`; the chat runs in the browser. If SSR or prerendering is enabled, access `localStorage` only in the browser (`isPlatformBrowser` or `afterNextRender`).
- Build with `ng build --configuration production`. Unit tests with Vitest and jsdom (`ng test`). Formatting with Prettier.
- The app must work with no internet: no CDNs, remote fonts, analytics, or remote assets. Font files are bundled in `site/public/` and served by the app itself.
- No UI component libraries. `marked` is the only Markdown renderer, listed and justified in `docs/build-summary.md`, and its output is sanitized.
- Fonts: distinctive, self-hosted open-licence fonts (no generic Inter, Roboto, Arial or system stacks as the main face), chosen and checked so that Yorùbá tone marks render correctly (`ẹ́`, `ọ̀`, `ṣ`, `ń`), with a system fallback. List each font and its licence in `docs/build-summary.md`. Never strip or change tone marks in text.
- Interface language: English UI with bilingual Yorùbá + English content. Set `lang="en"` on `<html>` and `lang="yo"` on elements whose text is Yorùbá.

### Backend (`src/modules/app/`)
- Python 3.12 or 3.13, managed with uv (`pyproject.toml` + `uv.lock`). Never install with pip into the project environment.
- FastAPI (`fastapi[standard]`) served by Uvicorn through `main.py`. Configuration comes from environment variables loaded with `python-dotenv` (`.env`, never committed).
- In production the same FastAPI app serves the built Angular app (`site_dist/`), so the frontend and the API share one origin.
- Tests with pytest (`uv run pytest`).

### RAG (`src/modules/rag/`)
- Orchestration with LangChain (`langchain-openai`, `langchain-ollama`, `langchain-qdrant`, `langchain-community`, `langchain-text-splitters`).
- Vector database: Qdrant v1.19.1 (`qdrant-client`), collection `hack4edu_collection` (Yorùbá) or `hack4edu_swahili`, hybrid mode.
- Dense embeddings: `bge-m3` through Ollama (1024 dimensions, cosine distance).
- Sparse embeddings: `Qdrant/bm25` through FastEmbed (IDF modifier).
- Fusion: Reciprocal Rank Fusion, top 3 documents.
- Corpus: `dataset_rag.csv` (15,791 rows), built with pandas and Hugging Face `datasets` in `notebooks/creation_dataset_rag.ipynb` from AfriMGSM, GSM8K, AfriMMLU, Belebele and MAFAND.
- File loaders for uploads: PyMuPDF (PDF) and `python-docx` (Word).

### LLM
- Gemma, called through an OpenAI-compatible API with `ChatOpenAI`. The model and endpoint come only from `LLM_MODEL`, `LLM_BASE_URL` and `LLM_API_KEY`; never hardcode them.
- Local and offline mode: Gemma through Ollama (`http://localhost:11434/v1`).
- Production: Gemma on a RunPod serverless endpoint. Ollama on the VPS only serves `bge-m3`.

### Fine-tuning (`src/fine_tuning/`, Colab notebook)
- LoRA fine-tune of Gemma 3 4B (`google/gemma-3-4b-it`, the same model the app runs as `gemma3:4b`) for English-Yorùbá translation. The checkpoint is gated: accept the Gemma licence on Hugging Face and pass the token as `HF_TOKEN` (Colab secret, GitHub Actions secret).
- PyTorch, Hugging Face Transformers (a version that supports Gemma 3), PEFT, `datasets`, and sacreBLEU (BLEU and chrF++).
- Runs on Google Colab with an NVIDIA A100 80GB, in bfloat16. Checkpoints and the adapter are saved to Google Drive.
- Fine-tuning dependencies go in a separate uv dependency group (`finetune`), never in the main dependencies, so the production image does not include PyTorch. In Colab they are installed with pinned `pip install`.

### Infrastructure and deployment
- Docker Compose on one OVH VPS: Qdrant, Ollama (for `bge-m3`), the FastAPI app, and Caddy 2.
- Caddy gives HTTPS for `twinsforchange.com` and `www.twinsforchange.com`, with a 420-second response timeout for slow answers.
- Dockerfile: multi-stage. `node:22-slim` builds the Angular app, `python:3.13-slim` with uv 0.10.9 runs the backend.
- The `qdrant_data` volume holds the index and the uploaded files. Don't delete it.
- Only Caddy is exposed (ports 80 and 443). Qdrant, Ollama and the app listen on `127.0.0.1` only.
- The author deploys. Agents never deploy or change the VPS, Docker, Caddy, RunPod or DNS settings.
