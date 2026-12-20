# Fine-tuning QA report, round 4 (model switch to Gemma 3 4B)

## Round 4

### Verdict: PASS WITH ISSUES (provisional, CI and Colab not yet run on Gemma 3)
- 0 Blockers, 0 Majors. Open Minor: QA-009 (author), QA-010, QA-011, plus new QA-013 and QA-014.
- Nothing that needs torch was run: Intel Mac, torch tests are NOT RUN locally and must be confirmed by the next CI run on `feat/fine-tuning`. Static review plus tokenizer-side facts only.

### Environment and commands (local)
```
uv run ruff check src/fine_tuning tests/fine_tuning       -> All checks passed!
uv run ruff format --check tests/fine_tuning               -> 8 files already formatted
uv run --group finetune pytest tests/fine_tuning -q -rs    -> 6 passed, 4 skipped in 5.49s
  SKIPPED test_lora.py (no torch), test_masking.py (no transformers), test_metrics.py (no torch), test_smoke.py (needs torch>=2.6, runs in CI)
```
Pins in `pyproject.toml`: transformers 5.27.1, peft 0.22.0, torch >= 2.6 (CI will print the versions). The 4B download needs `HF_TOKEN`; this Mac has none.

### Facts checked against sources (ungated mirror `unsloth/gemma-3-4b-it`, google/gemma-3-4b-it is gated, 401 here)
- config.json: architecture `Gemma3ForConditionalGeneration`; text_config: hidden_size 2560, intermediate_size 10240, 34 layers, 8 heads, 4 KV heads, head_dim 256, vocab_size 262,208; vision: SigLIP, 27 layers, hidden 1152. `vocab_size_per_layer_input` does not exist in Gemma 3 (Gemma 4 only). `tie_word_embeddings` is not written in the file (config default: tied); the code never resizes embeddings, so it does not matter.
- Parameter count recomputed by hand: per layer sum(in+out) = q 4,608 + k 3,584 + v 3,584 + o 4,608 + gate 12,800 + up 12,800 + down 12,800 = 54,784; x r 32 = 1,753,088 per layer; x 34 = **59,604,992** and 7 x 34 = **238** modules. Both match `lora.py` docstring, notebook cell and the developer's report.
- Chat template (mirror `tokenizer_config.json`): `{{ bos_token }}` then `<start_of_turn>user\n...<end_of_turn>\n`; generation prompt ends `<start_of_turn>model\n`; assistant is mapped to role `model`; a system message is folded into the first user turn. `eos_token` `<end_of_turn>`, `pad_token` `<pad>` (id 0), padding_side `left`; generation_config eos ids [1, 106]. This matches `features.py` (prompt ends at the model turn, target `yoruba + <end_of_turn>`, bos asserted, id 106 looked up by token, not hardcoded) and `evaluate.py` stop ids (eos + `<end_of_turn>`, left padding at generation, right padding in the collator).
- transformers v5.27.1 `modeling_gemma3.py`: no `token_type_ids` requirement when training (it only selects the image-block mask), so text-only training with labels works. Module names are `model.language_model.layers.N.*` and `model.vision_tower.*`, which the regex `.*language_model\..*\.(q|k|v|o|gate|up|down)_proj` separates (SigLIP also has q/k/v_proj, so bare names would have hit it). The projector has no nn.Linear.
- `Gemma3ForConditionalGeneration` is the class in config.json `architectures`, so an adapter saved from it attaches to the same full checkpoint that the app's model corresponds to. Loaded with `dtype=torch.bfloat16`.
- Hyperparameters unchanged (lr 2e-4, r 32, alpha 64 = scale 2, dropout 0.1). `train.py` now cites the Gemma 3 guide, which uses lr 2e-4, 3 epochs, alpha = r = 16, effective batch 4, constant schedule, max grad norm 0.3; the deviations (alpha 2r, batch 16, cosine, clip 1.0) are stated. Early stopping on validation loss and best-checkpoint reload remain. Acceptable, no unjustified 1e-3.
- Grep: no Gemma 4 logic left in `src/`, `notebooks/`, `.github/`, `docs/dataset.md`, `docs/commands.md`; no `hf_...` token strings in the repo. The notebook reads `HF_TOKEN` from Colab `userdata`. The workflow passes `secrets.HF_TOKEN`, fails if empty, then fetches `tokenizer_config.json` so a token without licence access fails early.
- Licence note: `licence_note()` states Gemma Terms of Use plus MAFAND CC BY-NC (non-commercial). Good.

### Test changes (only `tests/fine_tuning/`)
- New `gated.py`: `from_hub(load)` runs a Hub download; on `OSError` it skips locally and `pytest.fail`s when `CI` is set (GitHub Actions sets it). A token without Gemma licence access can no longer give a green run of skips. `test_smoke.py` already fails on a missing tokenizer.
- `test_masking.py`: `MODEL_ID = google/gemma-3-4b-it`, tokenizer through `from_hub`, prompt must end with `<start_of_turn>model\n`.
- `test_lora.py`: `tiny_gemma4` removed; uses `tiny_gemma3` from `test_smoke.py`. Per-layer test: all 7 projections on every layer. Clipping-wrapper test replaced by `test_no_adapter_in_vision_tower_or_projector` (and asserts the vision tower does have q_proj Linears, so the check is not vacuous). Real-config test is now `test_gemma3_regex_on_real_config_matches_expected_modules`: `google/gemma-3-4b-it` config on the meta device, 34 layers/2560/10240, 238 modules, 59,604,992 parameters, only language-model modules, vision q_proj exists but is not matched.
- Loss-drop test: 60 steps instead of 40 and looser bounds (total drop > 0.3 nats; mean of last 10 steps at least 0.3 below the mean of the first 10). The old bound (0.5 nats, strictly decreasing every 10 steps) was calibrated on Gemma 4 (12.48 to 11.53). Gemma 3 has vocab 262,208 so ln(V) = 12.48, the same regime (random labels, frozen embeddings), but the tied, scaled embedding changes the initial logits, so the curve is unmeasured. The bound is a guess with margin until the first CI run (see Colab/CI list).
- Not run with torch. Ruff clean.

### Per-ID status (open IDs)
| ID | Status |
|---|---|
| QA-001 to QA-008, QA-012 | Fixed earlier; no regression visible in a static read of the model-switch diff. Re-confirm on CI. |
| QA-009 REPO_URL | Not fixed (author only). Notebook cell 2 `https://github.com/Fasmanuel2002/TwinsForChange.git`; `git remote` is `Fasmanuel2002/Hack4Edu_2026`. The clone will fail in a fresh Colab. |
| QA-010 ratio rule drops correct pairs | Not fixed. `docs/dataset.md:95` still says "About 5 are correct"; round 2 counted about 10 to 12. |
| QA-011 "80 / 10 / 10" text | Not fixed. `notebooks/fine_tuning.ipynb` line 140 says 80/10/10 while the real split after cleaning is 6,283 / 876 / 876 (about 78/11/11). The same sentence in the notebook does state the counts, so Minor. |

### New findings
- **QA-013 Minor: alpha/dropout deviate from the cited guide, effect unmeasured.** `lora.py` lora_config: alpha 64 against the guide's 16 means a 4x larger LoRA update at the same lr 2e-4 (scale 2 vs 1). Disclosed in the docstring and guarded by early stopping, so no action required before Colab; if validation loss rises after the first checks, retry with alpha 32 (scale 1) before changing anything else.
- **QA-014 Minor: tokenizer padding side is mutated globally.** `evaluate.py:54` sets `tokenizer.padding_side = "left"`; the collator pads on the right by hand, so training is unaffected, but anything that later calls `tokenizer.pad` after evaluation will pad left. No current caller; note for maintainers. Same behaviour as before the switch (Gemma 3's own default is already left).

### Checklist (round 4)
| Section | Check | Status | Evidence |
|---|---|---|---|
| 1 | Loads `google/gemma-3-4b-it` with `Gemma3ForConditionalGeneration`, bf16, token from env/Colab secret | PASS (static) | `lora.py` MODEL_ID and loader; notebook cell 3 `userdata.get("HF_TOKEN")`; no token in repo |
| 1 | transformers 5.27.1 supports the class | PASS (source) | modeling_gemma3.py at v5.27.1 |
| 1 | Real load in bf16 on the A100 | NOT RUN | Colab |
| 2 | Dataset checks and split leakage | PASS (unchanged, model independent) | rounds 1 to 3; dataset unchanged this round |
| 3 | Chat template, prompt ends `<start_of_turn>model\n`, target ends `<end_of_turn>` id 106, no new tokens | PASS (template read on mirror, code read) | see facts above; test needs the gated tokenizer: NOT RUN locally |
| 3 | Max length 1024 vs longest pair | NOT RUN | token lengths differ on the Gemma 3 tokenizer from Gemma 4; `test_no_adapter...`/`test_no_row_is_truncated_or_dropped` will check in CI. The code says "longest pair is 880 tokens", measured with the Gemma 4 tokenizer, so confirm with Gemma 3 (the vocabularies differ). |
| 4 | Masking tests | NOT RUN (updated for Gemma 3) | `test_masking.py` |
| 5 | LoRA regex, 238 modules, 59,604,992 params, vision untouched | PASS (arithmetic, regex on names) / NOT RUN (torch) | hand count above; tests updated |
| 5 | Identity at init, base frozen, loss drops | NOT RUN | `test_lora.py` in CI |
| 6 | Hyperparameters cited and justified, early stopping | PASS | `train.py` docstring |
| 7 | Metrics code unchanged | PASS (earlier CI run) | round 3 |
| 8 | Notebook: secrets, Drive, A100 assert, adapter reload | PASS (static, `test_notebook.py`); REPO_URL FAIL (QA-009) | |
| 9 | CPU smoke test on tiny Gemma 3 | NOT RUN | CI |

### To verify on Colab / CI (new for Gemma 3)
- CI: first green run with a licensed `HF_TOKEN`. Expect all 21 tests passed, zero skips. Look at `test_lora.py::test_gradients_reach_adapters_and_loss_drops` first (my new loss bounds), the real-config test (238 / 59,604,992) and `test_smoke.py` building a tiny `Gemma3ForConditionalGeneration` with `SiglipVisionConfig` and `mm_tokens_per_image=4` (the tiny-config arguments are unverified).
- Colab: `check_lora` prints "238 modules in 34 layers; 59,604,992 trainable parameters"; bf16 load; A100 memory at batch 8 x 1024 tokens with the 262,208-token logits (8 x 1024 x 262,208 x 4 bytes in fp32 = 8.6 GB for logits alone, plus gradient checkpointing; fits in 80 GB, but watch peak memory on the longest batches); zero-shot baseline chrF++ on the Gemma 3 tokenizer; generation stops at `<end_of_turn>` without trailing text; reload gives the same output.
- Token lengths: `MAX_LENGTH = 1024` was justified by 880 tokens on the earlier tokenizer. If any row exceeds 1024 on Gemma 3, `tokenize_frame` drops it with a printed count (not silent), but the claim in `features.py` should be re-measured.

---

# Fine-tuning QA report, round 3 (CI evidence)

## Round 3

### Verdict: PASS WITH ISSUES (provisional, Colab run still pending)
- 0 Blockers, 0 Majors. Open Minor: QA-009 (author), QA-010, QA-011, plus new QA-012 below.
- Evidence: GitHub Actions run 50629240683 (Linux, Python 3.13, torch 2.16.0+cpu, transformers 5.27.1, peft 0.22.0, datasets 5.1.0, accelerate 1.16.0, sacrebleu 2.6.0). Lint OK; dataset rebuilt from sources (8,800 rows, same as local); `1 failed, 20 passed, 2 warnings in 42.41s`; no skips.
- The one failure was my test, not the pipeline: `test_lora.py::test_gradients_reach_adapters_and_loss_drops` required a 20% drop. Losses[::10] = 12.4768, 11.7946, 11.6700, 11.5275. 12.48 = ln(262144), so the tiny model starts at uniform guessing with frozen embeddings and random-token labels; the loss falls steadily (-0.95 nats), which proves gradients reach the adapters. The bar was miscalibrated (QA-012, Minor, fixed).

### Test change (only `tests/fine_tuning/test_lora.py`)
- Seeded `torch.manual_seed(0)` for the input ids.
- Replaced `losses[-1] < 0.8 * losses[0]` with: total drop > 0.5 nats, and the loss sampled every 10 steps is strictly decreasing. Observed CI drop is 0.95, so there is margin. The base-weights-unchanged and finite-loss assertions are kept.
- Not re-run with torch (Intel Mac). Local: ruff passes; `pytest tests/fine_tuning -q` gives 6 passed, 4 skipped (torch tests skipped locally). The new bound is derived from the CI numbers; it is confirmed only by the next CI run. The seed makes the ids differ from the CI run, so the margin (0.95 vs 0.5) is the safety net.

### Moved from NOT RUN to PASS (CI run, tiny random Gemma 4 model)
- 20 tests passed, including `test_smoke.py::test_pipeline_end_to_end`: format, tokenize, mask, LoRA wrap, train, evaluate, save, reload on real CSV rows.
- LoRA shapes from the modules (A r x in, B out x r, B zero at init), identity at init, per-layer coverage with KV-shared layers, only language-model modules adapted, clipping wrapper untouched, base weights frozen and unchanged after training, `test_padding_is_masked`, metric toy tests (identical gives 100, empty gives 0).
- transformers 5.27.1 builds the Gemma 4 classes, so the notebook install pin is workable.
- Lint and dataset build in a clean environment.

### Other CI observations
- 2 identical warnings: torch DataLoader `pin_memory` set with no accelerator (CPU only; harmless, goes away on the A100).
- HF Hub unauthenticated-request warning during dataset build (rate limits only).
- The log prints no LoRA module list or parameter counts (tests assert them silently), so the real E4B counts (258 modules, 69,763,072 parameters in `lora.py`) remain unverified.
- Torch version printed as 2.16.0+cpu; pinned in the uv lock, nothing to do.

### Still Colab-only (NOT RUN)
- Real E4B load in bfloat16, A100 assert, memory at the configured batch size and length, no OOM.
- `lora.py` E4B assertions: 42 layers, 258 adapted modules, 69,763,072 trainable parameters, 18 KV-shared layers; `test_e4b_regex_on_real_config`.
- Training curves and validation-based best checkpoint, resume from Drive, adapter reload equals original output, zero-shot baseline vs fine-tuned chrF++ and BLEU, 5 samples per category, notebook top to bottom, REPO_URL (QA-009).

### Per-ID status
QA-001 to QA-008 remain fixed (no regression seen in CI). QA-009, QA-010, QA-011 not fixed (Minor). QA-012 (test threshold) fixed above.

---

# Fine-tuning QA report, round 2 (re-test)

Date: 2026-12-20. Branch `feat/fine-tuning`, not pushed, CI never run. Round 1 is kept below, unchanged, for reference. Section 0 is the current state.

## 0. Round 2

### Verdict: PASS WITH ISSUES (provisional)
- 0 Blockers, 0 Majors, 3 Minor still open (QA-009 left to the author, new QA-010 and QA-011). QA-001 to QA-008 are fixed.
- Still provisional: everything that needs torch (LoRA, training, generation, smoke test, padding mask, metrics through `evaluate.py`) is **NOT RUN**. The Definition of Done is not met until the first green CI run (step 2) and the Colab run (step 4).

### Commands run (same scratch environment as round 1)
```
uv run ruff check src/fine_tuning tests/fine_tuning          -> All checks passed!
uv run --group finetune pytest tests/fine_tuning -q -rs       -> 6 passed, 4 skipped in 4.50s
   SKIPPED test_lora.py, test_metrics.py (torch missing), test_masking.py (transformers/datasets missing in the project env),
   test_smoke.py (needs torch>=2.6, runs in CI)
uv run python tests/fine_tuning/check_dataset.py              -> all blocking checks passed
scratch venv (transformers 5.27.1, no torch, no stub): pytest tests/fine_tuning/test_masking.py -> 3 passed, 1 skipped (padding test, needs torch)
```
I edited `tests/fine_tuning/test_masking.py`: removed the module-level torch skip (QA-002 is fixed); only `test_padding_is_masked` imports torch. The masking test now ran on the real tokenizer and real CSV with no stub.

### Per-ID status
| ID | Status | Evidence |
|---|---|---|
| QA-001 untoned Belebele in train | Fixed | `data.py:141-144` drops them after the split; `assert_no_leak` checks it (`:182`); check_dataset output: untoned group train 0, validation 90, test 90; "All (toned)" row in `evaluate.py`. Train is now 6,283 / 876 / 876. |
| QA-002 torch import at module level | Fixed | `features.py:21-29` imports torch under `TYPE_CHECKING` and inside `pad_batch`; masking tests pass without torch. `data.py` still needs `datasets` (through `build_dataset`), now stated in its docstring. |
| QA-003 A100 assert and memory | Fixed | Notebook cell 6; `test_notebook.py` passes. |
| QA-004 resume from Drive | Fixed | Notebook cell 16 `get_last_checkpoint`; test passes. Smoke mode uses `eval_steps=5`, and `save_steps` follows `eval_steps`, so checkpoints exist at 5 and 10. |
| QA-005 metric reporting | Fixed | `metric_signatures()` after the evaluations; `loss (diagnostic)` / `token_acc (diagnostic)` labels; chatty-baseline note in cell 18. The diacritic-insensitive extra was not added (optional). |
| QA-006 per-layer coverage | Fixed (static) | `lora.py:144-160` asserts layers 0..41, 7 or 5 projections, 18 shared layers equals `num_kv_shared_layers`, and the parameter count. Never executed (needs torch): NOT RUN. |
| QA-007 noisy rows | Fixed | 45 rows dropped before the split, rule in `data.py:37-76` and `docs/dataset.md`. See the judgement below. |
| QA-008 small test groups | Fixed (note only) | Notebook cell 18 states the group sizes and the noise. No bootstrap CIs (optional). |
| QA-009 repo housekeeping | Not fixed (author's task) | `REPO_URL` in notebook cell 2 is still `Fasmanuel2002/TwinsForChange`; local origin is `Hack4Edu_2026`. The reload cell now frees the first model (fixed). |

### Judgement of the drop rule (QA-007)
The rule is sound as a conservative, deterministic, documented step: it runs before the split (no leak risk), only MAFAND rows match, 45 of 8,800 rows (0.5%). The check_dataset split checks all still pass after it (0 sentences in two splits on exact, normalised and diacritic-stripped keys; deterministic).
But the ratio test is blunt. Reading all 41 dropped rows, the developer's "about 5 correct" undercounts: I count about 10 to 12 correct pairs that are dropped only because Yorùbá writes numbers in words (rows 5199, 5200, 5657, 6466, 6467), or a short English sentence has a longer natural translation (504, 2454, 2696, 5666 and similar). About 15 are real shifts (2857 to 2859, 4306/4307, 4808, 4810, 4672, 5063, 6198, 3467, 3638, 4042, 4910, 5059). Result: a small, known bias against number-in-words templates and very short sentences, in all splits equally, so scores stay comparable between baseline and fine-tuned. Acceptable. See QA-010.

### New findings
**QA-010 Minor: the ratio rule also drops correct number-in-words and short pairs**
- `data.py:37,65-76`. Evidence: the 41 rows listed above (run `drop_noisy_pairs` on `read_pairs(DATASET_PATH)`). The model sees no "Peak Attendance: N" / "Number Baptized: N" lines in train, and the test never measures them.
- Fix (optional): keep an allowlist of the correct rows (by English text, like `MISALIGNED_ENGLISH`) and drop only the real shifts, or say in `docs/dataset.md` that this class of row is excluded on purpose. Correct the "about 5 correct" count in `docs/dataset.md:95` (about 10 to 12).

**QA-011 Minor: notebook text says 80 / 10 / 10**
- Cell 9 says "80 / 10 / 10"; the real split is 6,283 / 876 / 876 (78 / 11 / 11) because 720 untoned rows leave train after the split. Say "about 80 / 10 / 10 before untoned rows are removed from train".

### Regression pass
No regression found: ruff clean, dataset checks unchanged apart from the intended changes, notebook cells 6, 14, 16, 19, 24 read end to end against `evaluate.py`, `train.py`, `lora.py` (arguments, names and imports agree). No secrets in the repo (grep for `hf_...` tokens found nothing). Tests I wrote were only changed in `test_masking.py` (above).

### To verify in CI and on Colab
Same list as round 1 section 6, plus: (a) the `check_layer_coverage` assertions pass on the real model (258 modules, 42 layers, 18 without k/v, 69,763,072 parameters); (b) the notebook clone works only after the branch is pushed and `REPO_URL` is correct (QA-009); (c) the smoke run (`SMOKE_TEST = True`) finishes with `best_model_checkpoint` set; (d) the untoned validation/test group has a sensible baseline versus fine-tuned score (the model was never trained on untoned targets, so its score on that group may drop; that is expected, not a bug).

---

# Round 1 (reference)


Date: 2026-12-20. Branch `feat/fine-tuning` (not pushed, CI never run). First test of this pipeline, so there are no earlier findings.

## 1. Verdict: PASS WITH ISSUES (provisional)

- 0 Blockers, 1 Major, 8 Minor.
- Everything that needs torch (LoRA, training, generation, the smoke test) is **NOT RUN**. The laptop is an Intel Mac and cannot install torch>=2.6. This verdict covers the dataset, split, prompt, masking, notebook text and a source-level review only. It is not a PASS for F4 to F8 until the first CI run is green and the Colab run is done.
- The Definition of Done is not met: step 2 (smoke test) has never run, and step 4 (Colab) is still to do.

## 2. Environment and commands

| item | value |
|---|---|
| Machine | Intel Mac (x86_64), Darwin 25.5.0 |
| Project env (`uv run`) | Python 3.13.2, pandas 3.1.0, sacrebleu 2.6.0, uv 0.10.9. No torch, transformers, peft or datasets installed here (by design). |
| Scratch venv (not in repo) | Python 3.12, transformers 5.27.1, peft 0.22.0 (`--no-deps`), sacrebleu 2.6.0, datasets, jinja2, no torch. Used to read the library source, load the real tokenizer and run the masking checks with a stub `torch` module. |
| Primary sources | `google/gemma-4-E4B-it` `config.json` and README (fetched); PyPI (transformers 5.27.1 and peft 0.22.0 exist); transformers 5.27.1 and PEFT 0.22.0 source in the scratch venv; GitHub tags for `actions/checkout` (v7.0.1) and `astral-sh/setup-uv` (v10.4.2). |
| Course notebook | `course_05_fine-tune_your_model` (labs 5.5 and 5.6) is **Keras/JAX**. The pipeline is PyTorch/PEFT throughout, with no mixing of the two APIs in `src/fine_tuning/`. |

E4B `config.json` (text_config): hidden_size 2560, intermediate_size 10240, num_hidden_layers 42, num_attention_heads 8, num_key_value_heads 2, head_dim 256 (global layers 512), vocab_size 262144, vocab_size_per_layer_input 262144, hidden_size_per_layer_input 256, num_kv_shared_layers 18, tie_word_embeddings true, dtype bfloat16, architecture `Gemma4ForConditionalGeneration`.

Commands run:
```
uv run ruff check src/fine_tuning tests/fine_tuning        -> All checks passed!
uv run --group finetune pytest tests/fine_tuning -q -rs     -> 2 failed, 4 passed, 4 skipped in 5.65s
   FAILED test_notebook.py::test_asserts_a100_gpu_and_prints_memory_before_model_load   (QA-003)
   FAILED test_notebook.py::test_training_can_resume_after_disconnect                    (QA-004)
   SKIPPED test_lora.py, test_masking.py, test_metrics.py (torch missing), test_smoke.py (needs torch>=2.6)
uv run python tests/fine_tuning/check_dataset.py            -> all blocking checks passed (output in section 4)
scratch venv, stub torch: pytest tests/fine_tuning/test_masking.py -> 3 passed, 1 skipped (real tokenizer, real CSV)
```
The two failures are intended: they report defects, they are not test bugs. I also ran `ruff format` on `tests/fine_tuning/`, which may have touched whitespace in `test_smoke.py`. Its content is unchanged.

Files I wrote: `tests/fine_tuning/check_dataset.py`, `test_dataset.py`, `test_masking.py`, `test_lora.py`, `test_metrics.py`, `test_notebook.py`. The last three torch-dependent ones have never run (written blind, expect to adjust after the first CI run).

## 3. Checklist

| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | Loads an E4B checkpoint | PASS | `lora.py:27` `google/gemma-4-E4B-it`; the -it chat template is used. |
| 1 | Loading class matches the model card | PASS | Model card README uses `AutoModelForMultimodalLM` plus `dtype`; `lora.py:41` does the same. |
| 1 | Pinned transformers supports Gemma 4 | PASS | transformers 5.27.1 source has `models/gemma4` (`Gemma4ForConditionalGeneration`, mapping at `modeling_auto.py:725`). |
| 1 | bf16 weights, no accidental fp32 or 4-bit | PASS (static) | `lora.py:36` `torch.bfloat16`; no quantization. Real dtype is a Colab check. |
| 2 | UTF-8, columns, no empty cells, no stray whitespace | PASS | 0 / 0 / 0 / 0 (8,800 rows). |
| 2 | Categories equal the documented set | PASS | 4 categories; Translation 6,549, Reading comprehension 1,388, Sciences and humanities 605, Mathematics 258. |
| 2 | Duplicates | PASS | 0 exact pair duplicates; 36 rows share English, 14 share Yorùbá (documented, grouped by the split). |
| 2 | Untranslated copies and no-diacritic rows | PASS with note | 0 where Yorùbá equals English; 30 rows have no diacritic at all (22 Belebele questions, 6 MAFAND, 2 other); 845 rows have no tone mark (QA-001). |
| 2 | Length-ratio outliers | WARN | 41 MAFAND rows with YO/EN character ratio outside 0.4 to 2.5; several are neighbouring rows swapped (QA-007). |
| 2 | NFC | PASS | 0 cells not NFC. The pipeline NFC-normalises training text (`data.py:49`) and model outputs (`evaluate.py:77`); references come from the same NFC frame. |
| 2 | Split: seed, stratified, no leakage | PASS | 7,040 / 880 / 880, deterministic across two runs. 0 English or Yorùbá sentences in more than one split under exact, normalised and diacritic-stripped keys; 0 held-out texts equal to a train text on either side. Only 10 test rows have a digit-masked twin in train (templated "Peak Attendance: N" lines). |
| 3 | 3 formatted examples per category | PASS | Printed in the scratch run: `<bos><|turn>user\nTranslate...\nCategory: X\nEnglish: ...<turn|>\n<|turn>model\n{yo}<turn|>`; prompt ids start `[2, 105, 2364, 107, ...]`. |
| 3 | Plain-text tags, no new tokens | PASS | `features.py:34`; no resize needed. |
| 3 | Chat template, no hardcoded turn markers | PASS | `apply_chat_template` is used; `<turn|>` is only asserted against the template output. |
| 3 | Target ends with end-of-turn | PASS | Last label id is 106 (`<turn|>`), checked on all printed examples and by `test_masking.py`. |
| 3 | Length distribution, no truncation | PASS | Max 880 tokens, 0 rows over 1024 (means: Translation 129, Reading comprehension 357, untoned questions 74, Sciences 107, Mathematics 220). Longest Yorùbá target 634 tokens. Rows are dropped, never cut, and none are dropped. |
| 3 | Pad token and padding side | PASS | pad id 0; the collator pads right; `translate()` sets left padding (`evaluate.py:46`). The tokenizer default is left. |
| 4 | Loss masking | PASS (stub torch) | Decoded unmasked labels equal `yoruba + "<turn|>"` on 5 samples covering all 5 groups, and prompt labels are all -100 (`test_masking.py`, run here with a stub torch). Padding masking (`pad_batch`) is NOT RUN, runs in CI. |
| 4 | Both directions | N/A | Only EN to YO is trained. |
| 5 | LoRA r=32, alpha 64, dropout 0.1, bias none, scale 2 stated | PASS (static) | `lora.py:57-77`. |
| 5 | Base weights frozen | NOT RUN | `check_lora` asserts it; runs in CI. |
| 5 | Wrapped modules, clipping, per-layer gaps | NOT RUN (static PASS) | Source review: `Gemma4ClippableLinear` is only used by the vision and audio towers (`modeling_gemma4.py:266-269, 416-417, 485-486, 693`); text q/k/v/o/gate/up/down are plain `nn.Linear` (`:1159-1176, :1059-1061`). The regex matches only `language_model`. KV-shared layers (24 to 41) have no k_proj or v_proj. See QA-006. |
| 5 | Shapes read from the module | PASS (static) | `lora.py:104-110`. |
| 5 | Trainable-parameter count | NOT RUN | My calculation from the real config: 258 modules, 69,763,072 trainable parameters (`test_lora.py::test_e4b_regex_on_real_config...`). |
| 5 | Identity at init | NOT RUN | `test_lora.py::test_identity_at_init`, runs in CI. |
| 6 | Hyperparameters | PASS (static) | lr 2e-4 cosine, warmup 5%, 3 epochs max, batch 8 x 2 = 16, wd 0.01, clip 1.0, seed 42; source cited (Google's Gemma 4 LoRA guide). 1e-3 is not used. |
| 6 | Early stopping and best checkpoint on validation | PASS (static) | `train.py:70-78`: eval and save every 100 steps, patience 3, `load_best_model_at_end` on `eval_loss`. Test data is never used for selection. |
| 6 | bf16 without GradScaler; checkpointing | PASS (static) | `activation_checkpointing=True` (the name is valid in transformers 5.27.1, `training_args.py:302`); the default is `use_reentrant=False` (`modeling_utils.py:3161`), so no `enable_input_require_grads` is needed; `warmup_steps=0.05` is read as a ratio (`training_args.py:2159`). |
| 6 | Memory estimate | NOT RUN | Weights about 16 GB in bf16. Worst batch (8 x 880 x 262,144 logits): about 4 GB in bf16, about 7 GB after the fp32 upcast, plus the gradient and softcap copies. Estimated peak is 30 to 45 GB, so there is no expected OOM. Confirm on Colab. |
| 7 | Corpus-level BLEU and chrF++ | PASS (static) | `evaluate.py:114-116`: `BLEU().corpus_score`, `CHRF(word_order=2)`. Signature not reported (QA-005). |
| 7 | Toy metrics | PASS (toy, run here) | Identical gives BLEU 100.0 and chrF 100.0; empty hypothesis gives 0.0 and 0.0 (run here with the same sacrebleu 2.6.0 calls). The test through `evaluate.corpus_scores` is NOT RUN (it imports torch). |
| 7 | Decoding | PASS (static) | eval(), no_grad, greedy, prompt stripped, `skip_special_tokens`, NFC, stop ids eos and 106, budget 4 x source tokens + 32. |
| 7 | Per category and per direction; baseline | PASS (static) | Per group plus "All"; baseline is the same model with `disable_adapter()`, same prompt and test set. |
| 7 | Token accuracy labelled as a diagnostic | FAIL (minor) | QA-005. |
| 8 | No local paths, no secrets | PASS | `test_notebook.py`; repo grep for `hf_...` and hardcoded keys found nothing. The model is not gated, so no token is needed. |
| 8 | Pinned installs | PASS | `%pip install transformers==5.27.1 peft==0.22.0 accelerate==1.16.0 sacrebleu==2.6.0 datasets==5.1.0`. |
| 8 | Asserts A100 and prints memory | FAIL | QA-003. |
| 8 | Drive checkpoints, resume | FAIL (minor) | Checkpoints and the adapter go to Drive, but training can never resume (QA-004). |
| 8 | Param count, curves, results table, 5 examples, reload check | PASS (static) | Cells 14, 17, 19, 21, 24. |
| 8 | Logic only in `src/` | PASS | `test_notebook.py::test_notebook_has_no_training_logic`. |
| 8 | Notebook runs on Colab | NOT RUN | The branch is not pushed. |
| 9 | CPU smoke test | NOT RUN (runs in CI) | `test_smoke.py` is written; it was read line by line against the transformers 5.27.1 source and no mistake was found. |
| 9 | `ruff` and `pytest` | PASS and see above | Ruff clean; pytest 2 failed (intended), 4 passed, 4 skipped. |

## 4. Dataset facts (output of `check_dataset.py`)

- 8,800 rows. Per source: mafand_train 6,549, belebele_question 900, afrimmlu_test 497, belebele_passage 488, afrimgsm_test 250, afrimmlu_validation 83, afrimmlu_dev 25, afrimgsm_train 8.
- Split by group (train / validation / test): Mathematics 206/26/26, Reading comprehension (passages) 390/49/49, Reading comprehension (untoned questions) 720/90/90, Sciences and humanities 485/60/60, Translation 5,239/655/655.
- Yorùbá cells with no tone mark, by source: belebele_question 832 of 900, mafand_train 11, afrimmlu_test 1, belebele_passage 1.
- Length ratio YO/EN quantiles: 1% 0.57, 5% 0.71, 50% 1.02, 95% 1.54, 99% 1.98. 41 rows are outside 0.4 to 2.5 (33 train, 4 validation, 4 test), all MAFAND.
- Worst-20 list for manual inspection: run `uv run python tests/fine_tuning/check_dataset.py`. Clear cases: rows 4306/4307 (EN "The year was 1935." paired with a long Rutherford sentence, and vice versa), 2857 to 2859 (football and athletics headlines swapped), 4808/4810.
- 230 English rows start with `---` (scraped bullet artefacts).

## 5. Findings

### Major

**QA-001 Major: 720 untoned Belebele questions are trained on and are indistinguishable from toned passages in the prompt**
- Location: `src/fine_tuning/data.py:59-63` (the group is used for reporting only), `features.py:34` (the prompt only has `Category: Reading comprehension`).
- What is wrong: 832 of 900 Belebele questions have no tone marks (22 have no diacritic at all), and 720 of them sit in train (10% of the training set). The prompt does not tell the model which style to write, so the model is taught to sometimes drop tones. For a tonal language this is the wrong behaviour and hurts the main goal. Reporting the group separately (the developer's choice) is sound for the scores, but it does not prevent the training effect.
- Evidence: `check_dataset.py` counts above. Example target in train: `Gẹgẹ bi oju ewe naa, ewo ni a ko le ṣe ayẹwo rẹ nitori aimọnu awọn awakọ?`
- Expected: untoned text is not mixed into the training targets without a marker, or it is not trained on at all.
- Suggested fix: train only on rows that carry tone marks (drop `belebele_question` from train, keep its validation and test rows as a separate, clearly labelled group), or add a style marker to the prompt for those rows. Also report "All" excluding the untoned group, because `All` now mixes two orthographies.

### Minor

**QA-002 Minor: `features.py` imports torch at module level, so the prompt and masking logic cannot be tested without torch**
- `features.py:16` (`import torch`, used only by `pad_batch`). `data.py:1` says "Pandas only (no torch)" but it imports `build_dataset`, which imports `datasets` (`build_dataset.py:21`).
- Fix: import torch inside `pad_batch`; fix the docstring. The masking test then runs on any machine. The local run needed a stub torch.

**QA-003 Minor: the notebook does not assert an A100 or print GPU memory**
- `notebooks/fine_tuning.ipynb` cell 6 only asserts `torch.cuda.is_available()` and prints the name; the word A100 appears only in the error message. Failing test: `test_notebook.py::test_asserts_a100_gpu_and_prints_memory_before_model_load`.
- Fix: `assert "A100" in torch.cuda.get_device_name(0)` and print `torch.cuda.get_device_properties(0).total_memory / 2**30`.

**QA-004 Minor: checkpoints are written to Drive but training never resumes from them**
- Notebook cell 16 calls `trainer.train()` without `resume_from_checkpoint`. A disconnect at step 900 restarts at step 0. Failing test: `test_notebook.py::test_training_can_resume_after_disconnect`.
- Fix: `from transformers.trainer_utils import get_last_checkpoint`, then `trainer.train(resume_from_checkpoint=get_last_checkpoint(CHECKPOINT_DIR))` when a checkpoint exists.

**QA-005 Minor: metric reporting gaps**
- `evaluate.py:109-117` and the notebook: the sacreBLEU signatures are not printed (they cannot be compared across papers without them). Token accuracy sits in the same results table as BLEU and chrF++ with no label saying it is a teacher-forced training diagnostic, not a translation-quality metric. No diacritic-insensitive extra score is reported (optional, useful because of QA-001).
- Fix: print `BLEU().get_signature()` and `CHRF(word_order=2).get_signature()` (after a first `corpus_score` call, otherwise sacreBLEU raises "Number of references unknown", which I hit); rename the column to `token_acc (diagnostic)`.
- Also: the baseline output is not cleaned, so a chatty zero-shot answer ("Here is the translation: ...") lowers the baseline score. This is honest, but say so beside the table, and look at the 5 baseline examples.

**QA-006 Minor: `check_lora` does not report per-layer coverage or the expected parameter count**
- `lora.py:92-122` only returns shapes grouped by projection. Layers 24 to 41 have no k_proj and v_proj (`modeling_gemma4.py:1165`), which is correct, but nothing prints or asserts it, and a regex change that silently drops a layer would pass.
- Expected from the real config: 258 modules and 69,763,072 trainable parameters (24 x 7 + 18 x 5 modules; the 7 global-attention layers use head_dim 512). `print_trainable_parameters()` in the notebook should show about 69.76M. `test_lora.py` asserts this.

**QA-007 Minor: dataset noise kept in all splits**
- 41 MAFAND rows have a length ratio outside 0.4 to 2.5, several are neighbouring rows shifted by one (rows 2857 to 2859, 4306/4307, 4808/4810). The translator also documents 4 known wrong-Yorùbá rows (AfriMMLU "China"/"India", two MAFAND headlines) that were kept. They add noise to references (4 of the 41 are in test). Splits are sentence-level, so sentences from the same MAFAND article land in both train and test (topic overlap, mild; only 10 test rows have a near-identical templated twin in train).
- Fix: drop the 41 outliers and the 4 known errors after manual inspection (that is under 0.6% of the data).

**QA-008 Minor: small test groups are noisy**
- Test sizes: Mathematics 26, Sciences 60, passages 49, untoned questions 90. chrF++ differences of a few points on these are within noise. Say so in the notebook, or report bootstrap confidence intervals. Mathematics train rows are also AfriMGSM translations with visible quality problems (for example `àwọn àwọn`, `75` for `.75`).

**QA-009 Minor: repo and CI housekeeping**
- The notebook clones `Fasmanuel2002/TwinsForChange`, but the local `origin` is `Hack4Edu_2026` (GitHub redirects the old name, HTTP 301, and the new URL returns 200). Update `git remote set-url` so you do not push to the redirect. The notebook only works after the branch is pushed.
- The reload check (cell 24) holds two full models on the GPU; free the first one (`del model; torch.cuda.empty_cache()`) if memory is tight.

## 6. To verify on Colab (and in CI)

In CI (first run, expect to need one fix round): `test_smoke.py` end to end; `test_lora.py` (identity at init, frozen base, 258 modules, 69,763,072 parameters, loss drops, base weights unchanged); `test_masking.py::test_padding_is_masked`; `test_metrics.py`. Check that the log does not say "skipped" for torch (the workflow already has an import check).

On the A100:
1. `torch.__version__` >= 2.6 and the A100 name and memory (QA-003).
2. The model loads as `Gemma4ForConditionalGeneration` in bfloat16 with `device_map="auto"` on one GPU; peak memory during training (`nvidia-smi`), expected under about 45 GB. If OOM, lower the batch size to 4 with accumulation 4.
3. `print_trainable_parameters()` shows about 69,763,072 (0.9% of the total) and the shape table shows A (32 x 2560) / B (2048 x 32) and so on, with k and v missing on layers 24 to 41.
4. First 20 training steps: loss finite and starting around 2 to 4, no "none of the inputs have requires_grad" warning, grad norm finite and below the clip. Look for a loss spike (the clipping-bypass symptom does not apply here because only text `nn.Linear` layers are adapted).
5. Validation loss every 100 steps decreases and early stopping or the best checkpoint is used; the train versus validation curves do not diverge sharply (overfitting on 7,040 pairs).
6. Time of the two evaluation passes (880 rows each, greedy, batch 16). Baseline chrF++ and BLEU should be low (Gemma 4 zero-shot on Yorùbá); fine-tuned should beat it per group. A fine-tuned score near 0 or identical to the baseline means the adapter is not applied.
7. Outputs for the 5 examples per group: no leftover `<turn|>`, no repeated loops, tone marks present.
8. Reload cell: the reloaded adapter gives identical output; `adapter_config.json` has the right `base_model_name_or_path`; `LICENSE_NOTE.txt` is saved on Drive.
9. Pandas 2.x on Colab versus 3.1 locally: `data.py` split and `prepare_splits` give the same 7,040 / 880 / 880 counts.

## 7. Notes on the brief and the author's decisions

- No error found in the developer brief. It already tells the developer to read LoRA shapes from the model and to use plain-text tags. The developer followed both.
- Google's write-up and my own brief suggest `all-linear` to keep the clipping wrapper. In transformers 5.27.1 the wrapper exists only in the vision and audio towers, so the developer's language-model-only regex avoids the problem; `all-linear` would add adapters to the unused towers and is not better here. PEFT 0.22.0's own gemma4 default is `.*language_model\..*\.(q_proj|v_proj)` (`peft/utils/constants.py:102`).
- Belebele untoned group: sound for reporting, not for training (QA-001).
- The Google-Translate extra (F1b) does not exist yet. When built, rerun `check_dataset.py` and the leak check, because those rows are machine-translated and would inflate scores if they reach validation or test.
- Not tested: `YO to EN` (not trained), 4-bit (not used).

## 8. Re-test status

Superseded by section 0 (round 2). Round 1 had no earlier IDs.
