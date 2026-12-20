"""Prompt formatting, tokenisation and loss masking.

Each pair becomes one chat turn built with the tokenizer's own (Gemma 3) chat template:

    <bos><start_of_turn>user
    Translate the following text from English to Yorùbá.
    Category: Mathematics
    English: ...<end_of_turn>
    <start_of_turn>model
    {Yorùbá}<end_of_turn>

Gemma 3 has no system role (its template folds a system message into the first user
turn), so the instruction is written in the user turn.

The category is plain text in the prompt (no new tokens, no embedding resize).
Labels are -100 on the prompt and on padding, so the loss only counts the
Yorùbá tokens and the end-of-turn token.

torch and transformers are imported lazily / for type hints only, so the prompt and
masking logic can be tested on a machine without torch.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    import torch
    from transformers import PreTrainedTokenizerBase

IGNORE_INDEX = -100
END_OF_TURN = "<end_of_turn>"  # Gemma 3 end-of-turn token (id 106)
MAX_LENGTH = 1024  # longest pair in the dataset is 880 tokens
INSTRUCTION = "Translate the following text from English to Yorùbá."

Example = dict[str, list[int]]


def user_message(english: str, category: str) -> str:
    """The user turn: instruction, plain-text category tag and the English source."""
    return f"{INSTRUCTION}\nCategory: {category}\nEnglish: {english}"


def prompt_text(tokenizer: PreTrainedTokenizerBase, english: str, category: str) -> str:
    """Chat-template prompt that ends where the model's answer starts."""
    messages = [{"role": "user", "content": user_message(english, category)}]
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )


def target_text(
    tokenizer: PreTrainedTokenizerBase, english: str, category: str, yoruba: str
) -> str:
    """The model turn as the chat template writes it: Yorùbá + end-of-turn token."""
    messages = [
        {"role": "user", "content": user_message(english, category)},
        {"role": "assistant", "content": yoruba},
    ]
    full = tokenizer.apply_chat_template(messages, tokenize=False)
    prompt = prompt_text(tokenizer, english, category)
    assert full.startswith(prompt), (
        "chat template: prompt is not a prefix of the full turn"
    )
    target = full[len(prompt) :].rstrip("\n")
    assert target == yoruba + END_OF_TURN, f"unexpected model turn: {target[-40:]!r}"
    return target


def tokenize_pair(
    tokenizer: PreTrainedTokenizerBase, english: str, category: str, yoruba: str
) -> Example:
    """Token ids with labels masked (-100) on the prompt."""
    prompt_ids = tokenizer(
        prompt_text(tokenizer, english, category), add_special_tokens=False
    )["input_ids"]
    target_ids = tokenizer(
        target_text(tokenizer, english, category, yoruba), add_special_tokens=False
    )["input_ids"]
    assert prompt_ids[0] == tokenizer.bos_token_id, "prompt must start with <bos>"
    assert target_ids[-1] == tokenizer.convert_tokens_to_ids(END_OF_TURN), (
        "target must end with <end_of_turn>"
    )
    return {
        "input_ids": prompt_ids + target_ids,
        "attention_mask": [1] * (len(prompt_ids) + len(target_ids)),
        "labels": [IGNORE_INDEX] * len(prompt_ids) + target_ids,
    }


def tokenize_frame(
    tokenizer: PreTrainedTokenizerBase,
    frame: pd.DataFrame,
    max_length: int = MAX_LENGTH,
) -> list[Example]:
    """Tokenise every row; rows longer than `max_length` are dropped (and counted)."""
    examples = [
        tokenize_pair(tokenizer, row.english, row.category, row.yoruba)
        for row in frame.itertuples(index=False)
    ]
    kept = [e for e in examples if len(e["input_ids"]) <= max_length]
    if len(kept) < len(examples):
        print(
            f"dropped {len(examples) - len(kept)} rows longer than {max_length} tokens"
        )
    return kept


def pad_batch(batch: list[Example], pad_token_id: int) -> dict[str, torch.Tensor]:
    """Right-pad a batch: pad id for inputs, 0 for attention, -100 for labels."""
    import torch

    width = max(len(e["input_ids"]) for e in batch)
    fill = {"input_ids": pad_token_id, "attention_mask": 0, "labels": IGNORE_INDEX}
    return {
        key: torch.tensor([e[key] + [value] * (width - len(e[key])) for e in batch])
        for key, value in fill.items()
    }


def make_collator(tokenizer: PreTrainedTokenizerBase) -> partial:
    """Data collator for the Trainer and the evaluation loop."""
    return partial(pad_batch, pad_token_id=tokenizer.pad_token_id)
