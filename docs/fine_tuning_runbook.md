# Fine-tuning runbook: Gemma 3 4B, English → Yorùbá (LoRA)

How to run the fine-tuning on Google Colab once an A100 is available, what you get, and what comes after.
Written on 2026-12-20; at that point everything except the Colab run (feature F7) was done.

## Status

| What | Where | State |
|---|---|---|
| Code | GitHub `Fasmanuel2002/TwinsForChange`, branch `feat/fine-tuning` | Pushed |
| Tests (CI) | GitHub Actions, workflow `fine-tuning` | Green: 21 passed, 0 skipped (run 50637853736) |
| Dataset | Built by the notebook from the original sources | Nothing to upload |
| `HF_TOKEN` GitHub secret | Repository secrets | Set |
| `HF_TOKEN` Colab secret | Colab sidebar, key icon | Check before running |
| Fine-tuned adapter | Google Drive, after the run | Not created yet |

- Base model: `google/gemma-3-4b-it`, the same model the app runs as `gemma3:4b` in Ollama. It is gated on Hugging Face.
- LoRA: r 32, alpha 64, dropout 0.1, on the language model only. That is 238 modules and 59,604,992 trainable parameters.
- Data: 8,800 human-translated pairs (MAFAND, AfriMGSM, AfriMMLU, Belebele). The split is 6,283 / 876 / 876 after cleaning. See `docs/dataset.md`.

## Before you start

1. **Hugging Face access.** Open https://huggingface.co/google/gemma-3-4b-it while logged in. If you see "Agree and access repository", accept it.
2. **The token.** Use the value that starts with `hf_` (37 characters) from https://huggingface.co/settings/tokens, with Read permission.
   - Don't use the `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` Hugging Face shows next to a token. Those are storage (S3) credentials, and Hugging Face rejects them as a token (error 401).
3. **The Colab secret.** In Colab, open the key icon in the left sidebar, add `HF_TOKEN` with the `hf_` value, and turn on notebook access.

## Run it

1. Open the notebook from GitHub:
   https://colab.research.google.com/github/Fasmanuel2002/TwinsForChange/blob/feat/fine-tuning/notebooks/fine_tuning.ipynb
2. Choose Runtime → Change runtime type → **A100 GPU**. The notebook stops on any other GPU (see Troubleshooting).
3. **Smoke run first.** In the settings cell near the top, set `SMOKE_TEST = True`, then Runtime → Run all.
   - It uses a tiny subset and 10 steps, so it finishes in minutes.
   - It checks the GPU, the token, the dataset build, training, evaluation, saving and reloading.
   - Allow Google Drive access when asked.
4. **Real run.** If the smoke run finishes without errors, set `SMOKE_TEST = False` and Run all again.
5. **If Colab disconnects,** open the notebook again and Run all. Training resumes from the last checkpoint on Drive.

The notebook does the setup itself: it mounts Drive, clones the branch, installs pinned libraries, logs in to Hugging Face and builds the dataset.

## What you get (Google Drive)

The real run writes to `MyDrive/twins_for_change/fine_tuning/run/` (the smoke run writes to `.../smoke/`):

| File | What it is |
|---|---|
| `adapter/` | The fine-tuned LoRA adapter (about 120–240 MB), with `LICENSE_NOTE.txt` |
| `checkpoints/` | Training checkpoints, used to resume |
| `results.csv` | BLEU and chrF++ for the base model and the fine-tuned model, per category |
| `loss_history.csv` | Training and validation loss |
| `test_predictions.csv` | Test-set translations |

The notebook also shows the trainable-parameter count, the loss curves, the results table and 5 example translations per category.

- **What to look at:** the "All (toned)" row in the results table is the headline score; the fine-tuned chrF++ should be higher than the base model's.
- **What Drive doesn't hold:** the base model (about 8 GB). It is downloaded from Hugging Face whenever it's needed, and the adapter is loaded on top of it.

**Licence:** the adapter is **non-commercial**. The base model falls under the Gemma Terms of Use, and 74% of the data (MAFAND) is CC BY-NC 4.0.

## After the run: using the model in the app

The adapter has to be combined with Google's original `google/gemma-3-4b-it` weights. Don't apply it to the quantized `gemma3:4b` already in Ollama, because the weights wouldn't line up exactly.

- **Ollama:**
  1. Merge the adapter into the base model with PEFT's `merge_and_unload()`.
  2. Convert the merged model to GGUF with llama.cpp, and optionally quantize it to `Q4_K_M`.
  3. Run `ollama create gemma3-yoruba -f Modelfile`, then set `LLM_MODEL` in `.env`.
- **vLLM (for example on RunPod):** no merge needed. Serve the base model with `--enable-lora --lora-modules yoruba=<adapter folder>` and set `LLM_MODEL=yoruba`. Check that the vLLM version you use supports LoRA on Gemma 3.

The notebook doesn't merge or export yet. Add that step after the first run, once the scores show the fine-tune is worth using.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Expected an A100` | The runtime isn't an A100. Wait for one, or see the note below. |
| `401` or `GatedRepoError` | The Colab `HF_TOKEN` is wrong (often the AWS key ID instead of the `hf_` token), or the licence wasn't accepted. |
| Out of memory | Colab's A100 may be the 40 GB model, but the settings were planned for 80 GB. Lower the per-device batch size and raise gradient accumulation to keep the effective batch at 16. |
| Disconnected mid-run | Run all again. Training resumes from `checkpoints/` on Drive. |

**If no A100 is available:** the notebook only accepts an A100 on purpose. An L4 (24 GB) might fit a 4B model in bf16 with a smaller batch, but that is untested, and you would have to edit the GPU check (`assert "A100" in ...`). Waiting for an A100 is the tested path.

## Open items

- F7: the Colab run itself (Definition of Done step 4).
- F1b: the optional Google Translate extra for training. It needs a Cloud Translation API key; the script is `src/fine_tuning/gt_extra.py`.
- Minor QA findings QA-010, QA-013 and QA-014 are in `session-handoff.md`.
- A merge-and-export step for Ollama or vLLM, after the first run.
