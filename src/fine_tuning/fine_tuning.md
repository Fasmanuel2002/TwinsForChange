# Fine-tuning

Trains Gemma 3 4B with LoRA to translate from English. One adapter per language: Yorùbá and Swahili. The app doesn't use them yet.

## Files, in order
1. `languages.py`: settings of each language
2. `build_dataset.py`: downloads the sentence pairs
3. `data.py`: cleans and splits them
4. `features.py`: prompt and loss masking
5. `lora.py`: loads Gemma and adds LoRA
6. `train.py`: training
7. `evaluate.py`: chrF++ and BLEU against the original model

## Rules
- Never put the same sentence in train and test.
- Each language saves to its own Drive folder.
- Training runs only on Colab: `docs/fine_tuning_runbook.md`.
- Adapters are non-commercial (MAFAND licence).

## Check
- `uv run --group finetune pytest tests/fine_tuning -q`
- `uv run ruff check src/fine_tuning tests/fine_tuning`
- Tests that need torch run only on GitHub Actions.

## Done when
1. `check_dataset.py` passes, and `docs/dataset.md` lists the sources and licences.
2. The smoke test runs the whole pipeline on a tiny model.
3. QA gives PASS.
4. The author runs the notebook from top to bottom on a new Colab A100.
