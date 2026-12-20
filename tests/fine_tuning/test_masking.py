"""Loss masking with the real Gemma 4 tokenizer: labels are -100 everywhere except the
Yorùbá target and its end-of-turn token.

Needs transformers, datasets and the tokenizer files from the Hugging Face Hub, but
not torch (only `test_padding_is_masked` does).
"""

import pytest

pytest.importorskip("transformers")
pytest.importorskip("datasets")

from src.fine_tuning.data import prepare_splits
from src.fine_tuning.features import (
    END_OF_TURN,
    IGNORE_INDEX,
    MAX_LENGTH,
    pad_batch,
    prompt_text,
    tokenize_pair,
)

MODEL_ID = "google/gemma-4-E4B-it"


@pytest.fixture(scope="module")
def tokenizer():
    from transformers import AutoTokenizer

    try:
        return AutoTokenizer.from_pretrained(MODEL_ID)
    except OSError as error:
        pytest.skip(f"tokenizer not available: {error}")


@pytest.fixture(scope="module")
def train_rows():
    from src.fine_tuning.build_dataset import OUT_PATH

    if not OUT_PATH.exists():
        pytest.skip("dataset not built")
    frame = prepare_splits()
    return frame[frame["split"] == "train"]


def five_samples(train_rows):
    """5 rows covering every reporting group (the 5th is a second Translation row)."""
    firsts = train_rows.groupby("group").head(1)
    return list(firsts.itertuples()) + [
        train_rows[train_rows["group"] == "Translation"]
        .iloc[1:2]
        .itertuples()
        .__next__()
    ]


def test_only_target_and_end_token_are_unmasked(tokenizer, train_rows) -> None:
    for row in five_samples(train_rows):
        ex = tokenize_pair(tokenizer, row.english, row.category, row.yoruba)
        kept = [t for t in ex["labels"] if t != IGNORE_INDEX]
        assert tokenizer.decode(kept) == row.yoruba + END_OF_TURN
        n_prompt = len(ex["labels"]) - len(kept)
        assert ex["labels"][:n_prompt] == [IGNORE_INDEX] * n_prompt
        assert ex["input_ids"][n_prompt:] == kept
        prompt = tokenizer.decode(ex["input_ids"][:n_prompt])
        assert row.english in prompt and f"Category: {row.category}" in prompt
        assert row.yoruba not in prompt
        assert kept[-1] == tokenizer.convert_tokens_to_ids(END_OF_TURN)


def test_prompt_comes_from_chat_template_and_ends_at_model_turn(tokenizer) -> None:
    text = prompt_text(tokenizer, "Hello", "Mathematics")
    assert text.startswith("<bos>") and text.endswith("<|turn>model\n")


def test_no_row_is_truncated_or_dropped(tokenizer, train_rows) -> None:
    longest = max(
        len(tokenize_pair(tokenizer, r.english, r.category, r.yoruba)["input_ids"])
        for r in train_rows.itertuples()
    )
    assert longest <= MAX_LENGTH


def test_padding_is_masked(tokenizer, train_rows) -> None:
    torch = pytest.importorskip("torch")
    if not hasattr(torch, "zeros"):
        pytest.skip("torch stub")
    rows = list(train_rows.head(3).itertuples())
    batch = pad_batch(
        [tokenize_pair(tokenizer, r.english, r.category, r.yoruba) for r in rows],
        tokenizer.pad_token_id,
    )
    pad = batch["attention_mask"] == 0
    assert pad.any()
    assert (batch["labels"][pad] == IGNORE_INDEX).all()
    assert (batch["input_ids"][pad] == tokenizer.pad_token_id).all()
