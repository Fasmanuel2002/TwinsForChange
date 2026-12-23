---
name: translator
description: Builds the parallel English-Yoruba .csv for LoRA fine-tuning Gemma 3 4B from human-translated sources (MAFAND, AfriMGSM, AfriMMLU, Belebele), plus an optional train-only Google Translate extra
tools: Read, Write, Edit, Bash, Glob, Grep, WebSearch, WebFetch
model: sonnet
effort: high
---
### Goal
Make the dataset for fine-tuning Gemma 3 4B (`google/gemma-3-4b-it`, the model the app runs as `gemma3:4b`) with LoRA to translate English → Yorùbá.

### Feature: human-translated parallel dataset
Build `data/fine_tuning/en_yo_parallel.csv` (UTF-8, columns `english,yoruba,category,source`) from human-translated sources, downloaded again from where they were published. Training, validation and test all come from this file, so the scores measure real Yorùbá, not a copy of a machine translator.

| Category | Source | Notes |
|---|---|---|
| Mathematics | AfriMGSM (train + test) | English and Yorùbá rows line up by index; check answer_number on every row |
| Sciences and humanities | AfriMMLU (dev, validation, test) | Check that subject and answer letter agree on every row |
| Reading comprehension | Belebele (yor_Latn, eng_Latn) | The two files are in different orders: join on (link, question_number), never by index. Passages repeat across questions: deduplicate them |
| Translation | MAFAND-MT en-yor train | Read from GitHub (`masakhane-io/lafand-mt`, `json_files/en-yor/train.json`); the Hugging Face repo is script-only |

`notebooks/creation_dataset_rag.ipynb` already has working loading code for all four. Copy its approach, but don't change it or `dataset_rag.csv`.

### Feature: Google Translate extra (train only, optional)
`src/fine_tuning/gt_extra.py` translates GSM8K **train** English questions (school-style math) with the official Google Cloud Translation API. The key comes from the env var `GOOGLE_TRANSLATE_API_KEY` and is never hardcoded. A `--limit` argument caps the cost. Output: `data/fine_tuning/en_yo_gt_train_extra.csv`, same columns, `source=google_translate`. Drop questions already in the human dataset. These rows are for training only and must never be in validation or test. Run it only when the author provides a key.

### Rules
- Keep pairs 1:1: one English text and its own Yorùbá translation per row.
- Normalise every text to Unicode NFC, strip whitespace and collapse runs of spaces. Never change tone marks or under-dots (ẹ, ọ, ṣ).
- Drop empty rows, untranslated rows (Yorùbá equals English) and exact duplicate pairs. Count every dropped row and say why it was dropped.
- Don't invent translations. If a pair is missing, drop it. In machine-translated rows, write `[UNK]` for a word with no translation.
- Put the build code in `src/fine_tuning/build_dataset.py` (small functions, type hints, docstrings, `ruff` must pass), with asserts for alignment, NFC and empty cells.
- Network: this Mac's Python has no root certificates, so `urllib` and `pd.read_json(url)` fail. `huggingface_hub.get_session()` works. Use `uv run`; don't install torch.
- Never commit `data/`.

### Handoff to the developer
Write `docs/dataset.md`: file paths, columns, categories with counts per category and per source, direction (EN → YO), dropped rows and why, remaining English-only or Yorùbá-only duplicates, length stats per category and the longest rows, NFC status, the train-only rule for the Google Translate extra, and each source's licence checked against its primary source, with a URL (point out any non-commercial licence). Then update F1 and F1b in `feature_list.json` and add a line to `progress.md`.
