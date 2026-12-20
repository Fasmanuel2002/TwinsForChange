# Session handoff

## Next step
The full Colab procedure is in `docs/fine_tuning_runbook.md`. On 2026-12-20 no A100 was available, so the run is waiting.

1. Done: `HF_TOKEN` is set in GitHub and CI is green on Gemma 3 4B (run 50637853736, 21 passed, 0 skipped). F3–F6 and F8 pass.
2. **Author:** run the notebook on a Colab A100, `SMOKE_TEST = True` first, then `False` (F7, Definition of Done step 4).
3. **Open Minor findings (QA round 4):** QA-010 (`docs/dataset.md:95` says about 5 correct pairs are dropped, QA counts 10–12), QA-013 (alpha 64 vs 16 in Google's Gemma 3 guide; documented, early stopping guards it), QA-014 (`evaluate.py:54` sets `tokenizer.padding_side = "left"` on the shared tokenizer; training is unaffected today).

## Notes
- Nothing that uses torch has run for Gemma 3 yet. Google's gated tokenizer has not been downloaded on this Mac (no token); masking and lengths were checked with the ungated `unsloth/gemma-3-4b-it` mirror, whose chat template is byte-identical to Google's.
- Loading class: `Gemma3ForConditionalGeneration` (vision tower ~0.4B parameters stays loaded but frozen and unadapted; about 0.8 GB in bf16). The text-only `Gemma3ForCausalLM` was not used because its module names differ, so an adapter trained on it would not attach to the full model.
- Hyperparameters: lr 2e-4, cosine, 5% warmup, effective batch 16, at most 3 epochs (~1,180 steps on 6,283 pairs), early stopping (patience 3 evaluations, 100 steps apart), best checkpoint by validation loss. Source: Google's Gemma 3 QLoRA guide (generative-ai-docs commit a9eff8c576: 2e-4, 3 epochs, 10,000 examples). LoRA r 32, alpha 64 (the guide uses alpha = r = 16; kept alpha = 2r, guarded by early stopping), dropout 0.1.
- Open Minor findings from QA round 2: QA-009 (author-only remote URL) and QA-010 (`docs/dataset.md` says about 5 correct pairs are dropped by the ratio rule; QA counts 10–12). QA-011 (split wording in the notebook) is fixed.
- Belebele questions (untoned) are not trained on; "All (toned)" is the headline score. See `docs/dataset.md`.
- F1b (Google Translate extra) still waits for an API key.
