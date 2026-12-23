# Notebooks and data

Build the tutor's data and run the training.

## Files
- `creation_dataset_rag.ipynb`: builds `dataset_rag.csv`, the verified lessons the RAG searches
- `creation_dataset_rag_swahili.ipynb`: the same for Swahili, builds `dataset_rag_swahili.csv`
- `fine_tuning.ipynb`: Yorùbá training on Colab
- `fine_tuning_swahili.ipynb`: Swahili training on Colab

## Rules
- `dataset_rag.csv` is for the tutor and `data/fine_tuning/` is for training. Don't mix them.
- Keep logic in `src/fine_tuning/`. The training notebooks only call it.
- Opening a CSV in an editor can change it by accident. Check it before you use it.

## Check
`uv run python tests/fine_tuning/check_dataset.py yoruba` (or `swahili`)
