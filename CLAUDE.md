# Twins for Change (Hack4Edu 2026)

A tutor for Yorùbá and Swahili classrooms. Gemma 3 4B answers from verified lessons.

Website → Backend API → RAG → Qdrant finds 3 lessons → Gemma writes the answer

## Read the guide before you work on a module
| Working on | Guide |
|---|---|
| Website | `site/site.md` |
| Backend API | `src/modules/app/app.md` |
| RAG | `src/modules/rag/rag.md` |
| Fine-tuning | `src/fine_tuning/fine_tuning.md` |
| Notebooks, `dataset_rag*.csv` | `notebooks/notebooks.md` |

Each guide has the files, rules and checks of its module. Keep guides short, and fix them if your change makes them wrong.

More detail, only when you need it:
- `docs/source_of_truths.md`: corpus and RAG facts
- `docs/backend_stack.md`: stack, Docker and server
- `docs/commands.md`: every command
- `docs/dataset.md`: sources, licences and splits

## State files
- `feature_list.json`: every feature, `pass` | `fail` | `not-started`, with evidence and `testedAt`. Never delete one. If it is blocked, mark it `fail` with the reason.
- `progress.md`: what changed in each session, files touched and check results.
- `session-handoff.md`: the exact next step.

## Session
- Start: read the three state files. For fine-tuning, also run `./init.sh`.
- Work on one feature at a time: the first `not-started` one of the current work.
- After each feature: run the checks and update `feature_list.json` and `progress.md`.
- End: run the checks and update the three state files. A hook asks for the `progress.md` entry if you forget it. Never leave a failing test that isn't recorded as `fail`.

## Agent workflows
One agent at a time: data → developer → QA → developer (fix) → QA …
Stop when QA gives PASS (no Blocker or Major), or after 3 rounds. Open findings go in `session-handoff.md`.

| | Swahili RAG | Fine-tuning |
|---|---|---|
| Goal | `docs/rag_swahili.md` | LoRA adapters that translate English → Yorùbá and English → Swahili better than base Gemma (chrF++ and BLEU on a held-out test set) |
| Briefs in `.claude/agents/` | `rag-data-engineer`, `rag-developer`, `rag-qa-engineer` | `ft-translator`, `ft-developer`, `ft-qa-engineer` |
| Write only in | `src/modules/rag/`, `src/modules/app/`, `tests/rag/`, the Swahili RAG notebook and CSV | `src/fine_tuning/`, `tests/fine_tuning/`, `data/fine_tuning/`, the training notebooks |

Both can also write in `qa/`, `docs/`, their module guides and the state files.

## Rules
- Don't touch `site/`, `dataset_rag.csv`, `Dockerfile`, `docker-compose.yml`, `Caddyfile` or `.env` unless the author asks.
- Code a person can read: small functions, type hints, docstrings, clear names. `ruff` must pass.
- Never commit `data/`, checkpoints, adapters or `.env`.
- Git: one branch per type of work (`feat/rag-swahili`, `feat/fine-tuning`), section commits after a QA PASS. Ask before pushing.
