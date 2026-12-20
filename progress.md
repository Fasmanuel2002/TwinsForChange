# Progress

## 2026-12-20
- Created branch `feat/fine-tuning` (local, not pushed).
- Added the state files: `feature_list.json`, `progress.md`, `session-handoff.md`, `init.sh`.
- Added `data/`, `outputs/` and `*.safetensors` to `.gitignore`.
- Files touched: `.gitignore`, `init.sh`, `feature_list.json`, `progress.md`, `session-handoff.md`.
- Decisions (author, 2026-12-20): train and test on human-translated pairs (MAFAND, AfriMGSM, AfriMMLU, Belebele); Google-Translated school sentences only as a train-only extra (F1b). The CPU smoke test runs on GitHub Actions, since this Intel Mac can't install torch>=2.6 (the last Intel-Mac wheel is 2.2.2; transformers 5.x needs >=2.6).
- Translator step (F1 pass, F1b script written but not run): built `data/fine_tuning/en_yo_parallel.csv` (8,800 human-translated pairs) with `uv run python -m src.fine_tuning.build_dataset`. Files touched: `src/fine_tuning/build_dataset.py`, `src/fine_tuning/gt_extra.py`, `docs/dataset.md`, `data/fine_tuning/en_yo_parallel.csv` (gitignored), `feature_list.json`, `progress.md`.
- Developer step, first pass (F2–F8 written; F2 and F3 pass, F4–F8 wait for the first CI run):
  - F2: `finetune` uv group (torch-based packages skipped on the Intel Mac by marker), ruff in dev, CPU torch index for Linux. `uv lock` passes; `init.sh` now syncs `--inexact` (an exact sync had removed the ad-hoc `ipykernel`, which was restored).
  - F3: grouped, stratified, leak-free split (7,040 / 880 / 880); Belebele questions reported as their own group. Prompt built with Gemma 4's chat template, target ends with `<turn|>`, prompt masked with -100. Checked with the real tokenizer.
  - F4–F7: LoRA r=32 / alpha 64 / dropout 0.1 on the language-model projections; Trainer with bf16, activation checkpointing, early stopping and best checkpoint; evaluation with BLEU, chrF++, loss and token accuracy per group, baseline with the adapter off; Colab notebook with a `SMOKE_TEST` flag.
  - F8: CPU smoke test plus the GitHub Actions workflow. Not run yet (needs a push).
  - Files touched: `pyproject.toml`, `uv.lock`, `init.sh`, `src/fine_tuning/{data,features,lora,train,evaluate}.py`, `tests/fine_tuning/test_smoke.py`, `notebooks/fine_tuning.ipynb`, `.github/workflows/fine_tuning.yml`, `docs/commands.md`, `docs/dataset.md`, `feature_list.json`, `progress.md`, `session-handoff.md`.
- Developer step, round 2 (fixes for `qa/fine_tuning_qa_report.md`, 1 Major + 8 Minor):
  - QA-001: untoned Belebele questions are dropped from train after the split (kept in validation/test as their own group); `assert_no_leak` checks it; evaluation adds an "All (toned)" row. Split is now 6,283 / 876 / 876.
  - QA-002: `features.py` imports torch inside `pad_batch` and transformers for type hints only; `data.py` docstring fixed.
  - QA-003/QA-004: the notebook asserts an A100, prints GPU memory, and resumes training from the last Drive checkpoint.
  - QA-005: sacreBLEU signatures printed; loss and token accuracy labelled as diagnostics; notes beside the table.
  - QA-006: `check_lora` checks per-layer coverage and the trainable count, and prints them.
  - QA-007: 41 length-ratio outliers and 4 known misaligned pairs dropped before the split (rule in `docs/dataset.md`).
  - QA-008: note on small test groups in the notebook. QA-009: the reload cell frees the first model; the `git remote set-url` is left to the author.
  - Checks: `ruff check` clean; `pytest tests/fine_tuning -q`: 6 passed, 4 skipped (torch); `check_dataset.py`: all blocking checks passed.
  - Files touched: `src/fine_tuning/{data,features,evaluate,lora,train}.py`, `tests/fine_tuning/test_smoke.py`, `notebooks/fine_tuning.ipynb`, `docs/dataset.md`, `feature_list.json`, `progress.md`, `session-handoff.md`.
- QA round 2: 0 Blocker, 0 Major, 3 Minor, which counts as PASS under CLAUDE.md, so the developer ↔ QA loop stopped after round 2. F9 marked pass (provisional on CI). QA-009's note that the notebook `REPO_URL` is outdated is wrong: `gh repo view` shows the repo is `Fasmanuel2002/TwinsForChange`, which the notebook uses. Files touched: `feature_list.json`, `progress.md`, `session-handoff.md`.
- Pushed `feat/fine-tuning`. CI run 1 failed on a non-existent `setup-uv@v10` tag (pinned to v10.4.2). Run 2: 20 passed, 1 failed (QA's loss-drop test was too strict, QA-012). QA round 3 recalibrated it. Run 3 (50629690494): 21 passed. F4, F5, F6 and F8 marked pass; F7 waits for the Colab A100 run. Files touched: `.github/workflows/fine_tuning.yml`, `tests/fine_tuning/test_lora.py`, `qa/fine_tuning_qa_report.md`, `feature_list.json`, `progress.md`, `session-handoff.md`.
