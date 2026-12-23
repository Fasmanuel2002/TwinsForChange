# Backend API

FastAPI server. Receives a question from the website, runs the RAG, and returns the answer with its sources.

## Files
- `main.py`: start here, it creates the app and loads the RAG once, one chain per language
- `src/ask_rag.py`: `POST /ask/rag` (tutor, optional `language`: `yoruba` or `swahili`) and `POST /ask/plain` (same model without RAG)
- `src/upload_files.py`: `POST /upload/file` (PDF, DOCX or TXT)
- `src/health.py`: `GET /health/health`
- `src/models/`: request and response shapes

## Rules
- An unknown `language` returns 422, and one that isn't in `RAG_LANGUAGES` returns 503.
- Changed a response shape? Update `site/src/app/core/api.service.ts` too.
- Keep uploads in their own `user_<session_id>` collection, never with the verified lessons.
- The health check only says the API is running, not that Qdrant or the model work.

## Check
`uv run pytest tests/rag -q` tests `/ask/rag`. For the rest, start the backend and try the endpoints at `/docs`.
