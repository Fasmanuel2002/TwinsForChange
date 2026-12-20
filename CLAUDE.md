# Twins for Change: LoRA fine-tuning session (Hack4Edu 2026)

## Goal
Fine-tune Gemma 3 4B (`google/gemma-3-4b-it`, the model the app runs as `gemma3:4b` in Ollama) with LoRA so it translates English → Yorùbá better than the base model, measured with chrF++ and BLEU on a held-out test set. Training runs on Google Colab with an NVIDIA A100 80GB.

## Agents (sequential)
CLAUDE.md → translator → developer → qa-engineer → developer (fix) → qa-engineer …
- translator: finds and builds the parallel English–Yorùbá dataset (`.claude/agents/translator.md`).
- developer: builds `src/fine_tuning/` and the Colab notebook (`.claude/agents/developer.md`).
- qa-engineer: tests and writes a report, never edits code (`.claude/agents/qa-engineer.md`).
- The developer ↔ QA loop stops when QA gives PASS (no Blocker or Major), or after 3 rounds. Then write the open findings in `session-handoff.md` and stop.

## Scope
- Write only in: `src/fine_tuning/`, `notebooks/fine_tuning.ipynb`, `data/fine_tuning/`, `tests/fine_tuning/`, `qa/`, `docs/`, and the state files below.
- Do not touch: `site/`, `src/modules/`, `dataset_rag.csv`, `Dockerfile`, `docker-compose.yml`, `Caddyfile`, `.env`.
- Work on one feature at a time: the first `not-started` one in `feature_list.json`.

## Project structure
├── src/modules/app/      FastAPI backend and REST API (do not touch)
├── src/modules/rag/      RAG pipeline (do not touch)
├── src/fine_tuning/      LoRA fine-tuning code (this session)
├── site/                 Angular frontend (do not touch)
├── notebooks/            Dataset creation and the fine-tuning Colab notebook
├── data/fine_tuning/     Translation dataset (not committed)
├── tests/fine_tuning/    Tests written by QA
├── qa/                   QA reports
└── docs/                 Source of truth, stack, commands

## Docs (read on demand)
- `docs/source_of_truth.md`: corpus, RAG, API and frontend spec
- `docs/backend_stack.md`: backend and fine-tuning stack
- `docs/commands.md`: every command in the repository

## State
- `feature_list.json`: every feature with status `pass` | `fail` | `not-started`, evidence and `testedAt`. Never delete a feature; mark a blocked one `fail` with the reason.
- `progress.md`: one entry per session (date, what changed, files touched).
- `session-handoff.md`: the exact next step for the next session.

## Verification
- Setup: `./init.sh` (runs `uv sync --group finetune` and checks the dataset exists)
- Tests: `uv run --group finetune pytest tests/fine_tuning -q`
- Lint: `uv run ruff check src/fine_tuning tests/fine_tuning`
- Definition of Done:
  1. The dataset passes `tests/fine_tuning/check_dataset.py`, and its sources and licences are listed in `docs/dataset.md`.
  2. The CPU smoke test runs the whole pipeline on a tiny model.
  3. The QA verdict is PASS.
  4. The notebook runs top to bottom in a fresh Colab runtime (checked by the author on the A100).

## Session lifecycle
- Start: read this file → `feature_list.json` → `progress.md` → `session-handoff.md` → run `./init.sh`.
- During: after each finished feature, run the checks and update `feature_list.json` and `progress.md`, so nothing is lost if the session stops at any moment.
- End: run verification → update `feature_list.json` → add an entry to `progress.md` → write the next step in `session-handoff.md`. Never end with failing tests unless they are recorded as `fail`.

## Rules
- Code a person can read: small functions, type hints, docstrings, clear names. `ruff` must pass.
- Never commit data, checkpoints, adapters or `.env` (`data/`, `outputs/` and `*.safetensors` go in `.gitignore`).
- Git: commit on the branch `feat/fine-tuning` after a QA PASS. Ask before pushing, make section commits.