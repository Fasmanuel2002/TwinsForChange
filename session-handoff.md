# Session handoff

## Next step
1. **Author:** push `feat/fine-tuning` so `.github/workflows/fine_tuning.yml` runs the CPU smoke test (F8) and the torch tests (`test_lora.py`, `test_metrics.py`, the padding test in `test_masking.py`). These were written without being run, so expect a fix pass on the first CI run. No `HF_TOKEN` is needed (`google/gemma-4-E4B-it` is not gated). Then mark F4–F8 from the CI result.
2. **Author:** run the notebook on a Colab A100, with `SMOKE_TEST = True` first and then `False` (Definition of Done step 4). The notebook clones `feat/fine-tuning` from `https://github.com/Fasmanuel2002/TwinsForChange.git`, so step 1 comes first.
3. **Open Minor findings (QA round 2):**
   - QA-009: author only. `git remote set-url origin https://github.com/Fasmanuel2002/TwinsForChange.git`; the notebook URL is already correct.
   - QA-010: `docs/dataset.md:95` says about 5 correct pairs are dropped by the length-ratio rule; QA counts 10–12 (number-in-words rows and short sentences). Fix the number, or relax the rule.
   - QA-011: notebook cell 9 says the split is 80/10/10; it is really 6,283 / 876 / 876.

## Notes
- Nothing that uses torch has run yet. This Intel Mac can't install torch>=2.6. New in round 2 and not yet run: `check_lora`'s per-layer coverage and parameter-count asserts, the "All (toned)" row, `metric_signatures()`, and the resume call in the notebook.
- Hyperparameters: lr 2e-4, cosine schedule, 5% warmup, effective batch 16, at most 3 epochs (about 1,180 steps on 6,283 training pairs), early stopping (patience 3 evaluations, 100 steps apart), best checkpoint by validation loss. Source: Google's Gemma 4 LoRA guide. LoRA: r 32, alpha 64 (Google's range for r=32), dropout 0.1 (QLoRA paper, models up to 13B).
- Belebele questions (untoned) are not trained on; they stay in validation and test as "Reading comprehension (untoned questions)". "All (toned)" is the headline score. 45 noisy pairs are dropped before the split. See `docs/dataset.md`.
- Not done from QA round 1 (optional suggestions): no diacritic-insensitive extra score, no bootstrap confidence intervals (QA-005, QA-008); the notebook carries a note on small-group noise instead.
- F1b (Google Translate extra) is still waiting for an API key. If `en_yo_gt_train_extra.csv` is placed in the Drive folder, the notebook adds it to train only.
