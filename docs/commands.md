
## Commands

* Python 3.12 or 3.13, managed with `uv` (`pyproject.toml` + `uv.lock`; uv only, never pip). Deps: fastapi[standard], langchain (openai, ollama, qdrant, community, text-splitters), qdrant-client, fastembed, pandas, datasets, pymupdf, python-docx, python-dotenv. Dev: pytest.
* Node 22.22.3+ or 24.15+, npm. Frontend deps in `site/package.json`: Angular 22, @angular/ssr, marked, Vitest + jsdom, Prettier.
* Install: `uv sync` at the repo root, then `cd site && npm install`.
* Environment: `.env` at the repo root (never committed). Required: `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY` (local: `gemma3:4b`, `http://localhost:11434/v1`, `ollama`). Optional: `OLLAMA_BASE_URL`, `QDRANT_CLIENT_URL` (default `http://127.0.0.1:6333`), `HOST`, `PORT`, `ROUTER_ENABLED=1`, `ROUTER_LOG_QUESTIONS=1`, `BILINGUAL_ALWAYS=1`.
* Models (one-time, needs internet): `ollama pull gemma3:4b` and `ollama pull bge-m3`. The BM25 model (`Qdrant/bm25`) downloads through FastEmbed on the first start.
* Qdrant: `docker run -d --name qdrant -p 6333:6333 -v qdrant_storage:/qdrant/storage qdrant/qdrant:v1.19.1`. Restart later with `docker start qdrant`.
* Backend: `uv run uvicorn src.modules.app.main:app --host 0.0.0.0 --port 8000` → http://localhost:8000/docs. The first start embeds all 15,791 rows of `dataset_rag.csv` into `hack4edu_collection`, which takes a while on CPU; later starts only connect. `uv run python main.py` also works but listens on `PORT` (default 8502).
* Endpoints: `POST /ask/rag` and `POST /ask/plain` with `{"question": "..."}`; `/health/health` only shows that the API process is up.
* Backend tests: `uv run pytest` (`pythonpath = ["."]`). There are no Python tests yet; put them in `tests/`.
* Frontend dev: `cd site && npx ng serve` → http://localhost:4200. API URL and mock mode are set in `site/src/environments/environment*.ts` (`apiBaseUrl`, `useMock`).
* Frontend build: `cd site && npx ng build --configuration production` → `site/dist/site/browser` (`/architecture` prerendered, other routes fall back to `index.csr.html`).
* Serve the build like production: `cd site && npm run serve:dist` → http://localhost:4300 (SPA fallback, brotli/gzip, no internet).
* Frontend tests: `cd site && npx ng test --watch=false` (Vitest + jsdom).
* Demo data and quiz bank: `python3 site/scripts/generate-demo-data.py` regenerates `starters.ts`, `demo-data.ts` and `quiz-bank.ts` in `site/src/app/core/`, copying Yorùbá from `CLAUDE.md` and `dataset_rag.csv` so tone marks are never retyped.
* Corpus: `notebooks/creation_dataset_rag.ipynb` rebuilds `dataset_rag.csv` (AfriMGSM, GSM8K, AfriMMLU, Belebele, MAFAND → 15,791 rows). After changing the corpus, delete the Qdrant collection so the next backend start re-indexes it.
* Fine-tuning: code in `src/fine_tuning/` (`data.py` split, `features.py` prompt/mask, `lora.py`, `train.py`, `evaluate.py`), run from `notebooks/fine_tuning.ipynb` on a Colab A100 80GB (pinned `%pip install` in the notebook; `SMOKE_TEST = True` for a quick run). Local setup: `./init.sh` (`uv sync --group finetune --inexact`; on an Intel Mac the torch-based packages are skipped). Dataset: `uv run python -m src.fine_tuning.build_dataset`. Lint: `uv run ruff check src/fine_tuning tests/fine_tuning`. Tests: `uv run --group finetune pytest tests/fine_tuning -q` (the CPU smoke test skips without torch).
* Fine-tuning CI: `.github/workflows/fine_tuning.yml` runs lint, the dataset build and the CPU smoke test on every push to `feat/fine-tuning` (Linux, CPU torch from the PyTorch index set in `pyproject.toml`).
* Production (VPS, author only): `docker compose up -d --build` runs Qdrant, Ollama (`bge-m3` only, pulled by `ollama-init`), the FastAPI app (which serves the Angular build) and Caddy (HTTPS for `twinsforchange.com`). Logs: `docker compose logs -f hack_edu_app`. The LLM runs on the RunPod endpoint set in `.env`.