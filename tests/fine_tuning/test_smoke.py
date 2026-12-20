"""CPU smoke test of the whole fine-tuning pipeline on a tiny random Gemma 4 model.

Uses the real Gemma 4 tokenizer and chat template (google/gemma-4-E4B-it), the
real Gemma 4 config and model classes with tiny sizes, and 32 rows of the real
dataset: format → tokenize → mask → LoRA → a few train steps → eval → save → reload.

Needs torch>=2.6, so it is skipped on the Intel Mac and runs in GitHub Actions
(.github/workflows/fine_tuning.yml), after the dataset has been built.
"""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("torch") is None, reason="needs torch>=2.6 (runs in CI)"
)

PER_CATEGORY = {"train": 4, "validation": 2, "test": 2}  # 4 categories -> 32 rows


def tiny_gemma4():
    """Random Gemma 4 with a 4-layer language model (2 KV-shared layers) and a
    1-layer vision tower that uses Gemma4ClippableLinear."""
    import torch
    from transformers import (
        Gemma4Config,
        Gemma4ForConditionalGeneration,
        Gemma4TextConfig,
        Gemma4VisionConfig,
    )

    torch.manual_seed(0)
    text = Gemma4TextConfig(
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=4,
        num_attention_heads=2,
        num_key_value_heads=1,
        head_dim=16,
        global_head_dim=32,
        hidden_size_per_layer_input=8,
        num_kv_shared_layers=2,
        layer_types=["sliding_attention", "full_attention"] * 2,
        sliding_window=32,
        final_logit_softcapping=30.0,
    )
    vision = Gemma4VisionConfig(
        hidden_size=32,
        intermediate_size=64,
        num_hidden_layers=1,
        num_attention_heads=2,
        num_key_value_heads=2,
        head_dim=16,
        use_clipped_linears=True,
    )
    config = Gemma4Config(text_config=text, vision_config=vision, audio_config=None)
    return Gemma4ForConditionalGeneration(config)


def small_splits() -> pd.DataFrame:
    """The real split, then the shortest rows per split and category (32 rows)."""
    from src.fine_tuning.data import prepare_splits

    frame = prepare_splits()
    frame = frame.loc[frame["english"].str.len().sort_values(kind="stable").index]
    parts = [
        frame[frame["split"] == split].groupby("category").head(n)
        for split, n in PER_CATEGORY.items()
    ]
    return pd.concat(parts)


def test_pipeline_end_to_end(tmp_path: Path) -> None:
    import torch

    from src.fine_tuning.evaluate import (
        compare,
        evaluate_model,
        example_translations,
        metric_signatures,
        translate,
    )
    from src.fine_tuning.features import (
        END_OF_TURN,
        IGNORE_INDEX,
        make_collator,
        tokenize_frame,
    )
    from src.fine_tuning.lora import (
        add_lora,
        check_lora,
        load_base_model,
        load_tokenizer,
        lora_config,
        reload_adapter,
        save_adapter,
    )
    from src.fine_tuning.train import best_step, loss_history, make_trainer

    tokenizer = load_tokenizer()
    rows = small_splits()
    assert len(rows) == 32
    train, validation, test = (rows[rows["split"] == s] for s in PER_CATEGORY)

    # format, tokenize, mask: labels are exactly the Yorùbá tokens + <turn|>
    train_examples = tokenize_frame(tokenizer, train)
    validation_examples = tokenize_frame(tokenizer, validation)
    for example, yoruba in zip(train_examples, train["yoruba"], strict=True):
        target = [t for t in example["labels"] if t != IGNORE_INDEX]
        prompt_len = len(example["labels"]) - len(target)
        assert example["labels"][:prompt_len] == [IGNORE_INDEX] * prompt_len
        assert example["input_ids"][prompt_len:] == target
        assert (
            target
            == tokenizer(yoruba + END_OF_TURN, add_special_tokens=False)["input_ids"]
        )
        assert "Category: " in tokenizer.decode(example["input_ids"][:prompt_len])

    # LoRA on a saved tiny base model, so the reload starts from the same weights
    tiny_gemma4().save_pretrained(tmp_path / "base")
    model = add_lora(
        load_base_model(str(tmp_path / "base"), dtype=torch.float32, device_map=None),
        lora_config(),
    )
    shapes = check_lora(model, r=32)
    assert set(shapes["projection"]) == {
        "q_proj",
        "k_proj",
        "v_proj",
        "o_proj",
        "gate_proj",
        "up_proj",
        "down_proj",
    }
    assert any(type(m).__name__ == "Gemma4ClippableLinear" for m in model.modules())
    frozen = model.get_base_model().lm_head.weight.detach().clone()

    # a few training steps with evaluation, checkpointing and best-model reload
    collator = make_collator(tokenizer)
    trainer = make_trainer(
        model,
        tokenizer,
        train_examples,
        validation_examples,
        collator,
        tmp_path / "checkpoints",
        batch_size=2,
        grad_accum=1,
        eval_steps=2,
        max_steps=4,
        bf16=False,
        logging_steps=1,
    )
    trainer.train()
    history = loss_history(trainer)
    assert set(history["split"]) == {"train", "validation"}
    assert best_step(trainer) in {2, 4}
    assert torch.equal(model.get_base_model().lm_head.weight, frozen), (
        "base weights changed"
    )
    assert any(
        p.abs().sum() > 0 for n, p in model.named_parameters() if ".lora_B." in n
    ), "LoRA B stayed zero"

    # evaluation: fine-tuned vs baseline (adapter off), per group
    table, predictions = evaluate_model(
        model, tokenizer, test, collator, batch_size=4, max_new_tokens=8
    )
    with model.disable_adapter():
        base_table, base_predictions = evaluate_model(
            model, tokenizer, test, collator, batch_size=4, max_new_tokens=8
        )
    assert set(table.index) == set(test["group"]) | {"All", "All (toned)"}
    assert table[["BLEU", "chrF++", "loss", "token_accuracy"]].notna().all().all()
    assert len(compare(base_table, table)) == len(table)
    assert (
        len(example_translations(test, base_predictions, predictions, per_group=1))
        == len(table) - 2
    )
    assert metric_signatures()["chrF++"].startswith("nrefs:1|")

    # save, reload on a fresh base model, same greedy output
    adapter_dir = tmp_path / "adapter"
    save_adapter(model, tokenizer, adapter_dir)
    assert (adapter_dir / "adapter_model.safetensors").exists()
    assert "NON-COMMERCIAL" in (adapter_dir / "LICENSE_NOTE.txt").read_text()
    expected = translate(model, tokenizer, test, batch_size=4, max_new_tokens=8)
    reloaded = reload_adapter(
        load_base_model(str(tmp_path / "base"), dtype=torch.float32, device_map=None),
        adapter_dir,
    )
    assert (
        translate(reloaded, tokenizer, test, batch_size=4, max_new_tokens=8) == expected
    )
