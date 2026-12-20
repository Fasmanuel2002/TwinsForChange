"""Gemma 3 4B loading, LoRA adapters on the language model, saving and reloading.

`google/gemma-3-4b-it` is multimodal: a SigLIP vision tower, a projector
(`multi_modal_projector`, a bare weight matrix, no nn.Linear) and the Gemma 3
language model. It is loaded with `Gemma3ForConditionalGeneration`, the class named
in the checkpoint's config.json and the one that `AutoModelForCausalLM` and
`AutoModelForImageTextToText` both resolve to for `gemma3` in transformers 5.27.1.
The text-only `Gemma3ForCausalLM` would name the modules differently, so an adapter
trained on it would not attach to the full model.

LoRA targets the seven projections of the text decoder only, through a regex on
`language_model`: the SigLIP tower also has q/k/v_proj, so bare names would adapt it
too, and PEFT 0.22.0 has no default targets for `gemma3` (only for `gemma3_text`).
Google's Gemma 3 QLoRA guide uses the same q/k/v/o/gate/up/down set (`all-linear`).
The checkpoint is gated: the Hugging Face token comes from the `HF_TOKEN` environment
variable or a prior `huggingface_hub.login`, never from the code.
"""

import re
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import (
    AutoTokenizer,
    Gemma3ForConditionalGeneration,
    PreTrainedModel,
    PreTrainedTokenizerBase,
)

MODEL_ID = "google/gemma-3-4b-it"
LORA_TARGETS = (
    r".*language_model\..*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"
)
PROJECTIONS = {
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
}
LAYER = re.compile(r"\.language_model\.layers\.(\d+)\.")


def load_tokenizer(model_id: str = MODEL_ID) -> PreTrainedTokenizerBase:
    """The Gemma 3 tokenizer (it carries the chat template)."""
    return AutoTokenizer.from_pretrained(model_id)


def load_base_model(
    model_id: str = MODEL_ID,
    dtype: torch.dtype = torch.bfloat16,
    device_map: str | None = "auto",
) -> PreTrainedModel:
    """Gemma 3 4B (vision tower + language model) in bfloat16."""
    return Gemma3ForConditionalGeneration.from_pretrained(
        model_id, dtype=dtype, device_map=device_map
    )


def lora_config(
    r: int = 32, lora_alpha: int = 64, lora_dropout: float = 0.1
) -> LoraConfig:
    """LoRA on the language-model projections.

    alpha = 2r is the common LoRA scaling; Google's Gemma 3 guide uses alpha = r = 16,
    so the update here is larger, and early stopping on validation loss guards it.
    lora_dropout=0.1 is the QLoRA paper's value for models up to 13B parameters.
    """
    return LoraConfig(
        r=r,
        lora_alpha=lora_alpha,
        lora_dropout=lora_dropout,
        target_modules=LORA_TARGETS,
        bias="none",
        task_type="CAUSAL_LM",
    )


def add_lora(model: PreTrainedModel, config: LoraConfig) -> PeftModel:
    """Wrap the model with LoRA; PEFT freezes every base weight W0."""
    peft_model = get_peft_model(model, config)
    check_lora(peft_model, config.r)
    return peft_model


def check_lora(model: PeftModel, r: int) -> pd.DataFrame:
    """Assert that only A/B are trainable, adapters sit only in the language model
    (not the vision tower or the projector), A is (r × in), B is (out × r), every
    decoder layer has all 7 projections adapted and the trainable count is
    r × (in + out) summed over the adapted modules.

    Prints the coverage (for gemma-3-4b-it: 238 modules on 34 layers, 59,604,992
    parameters) and returns one row per distinct (projection, A shape, B shape),
    with the count.
    """
    trainable = [name for name, p in model.named_parameters() if p.requires_grad]
    assert trainable, "no trainable parameters"
    assert all(".lora_A." in n or ".lora_B." in n for n in trainable), (
        "a base weight is trainable"
    )

    rows = []
    per_layer: dict[int, set[str]] = {}
    for name, module in model.named_modules():
        if not hasattr(module, "lora_A") or "default" not in module.lora_A:
            continue
        assert ".language_model." in name, f"LoRA outside the language model: {name}"
        base = module.get_base_layer()
        a, b = module.lora_A["default"].weight, module.lora_B["default"].weight
        assert tuple(a.shape) == (r, base.in_features), (
            f"{name}: A shape {tuple(a.shape)}"
        )
        assert tuple(b.shape) == (base.out_features, r), (
            f"{name}: B shape {tuple(b.shape)}"
        )
        projection = name.rsplit(".", 1)[-1]
        per_layer.setdefault(int(LAYER.search(name).group(1)), set()).add(projection)
        rows.append(
            {
                "projection": projection,
                "A": tuple(a.shape),
                "B": tuple(b.shape),
                "parameters": a.numel() + b.numel(),
            }
        )
    assert rows, "no LoRA layers found"
    check_layer_coverage(model, per_layer)
    expected = sum(row["parameters"] for row in rows)
    assert model.get_nb_trainable_parameters()[0] == expected, (
        "trainable count is not r × (in + out) over the adapted modules"
    )
    print(
        f"LoRA on {len(rows)} modules in {len(per_layer)} layers; "
        f"{expected:,} trainable parameters"
    )
    table = pd.DataFrame(rows).drop(columns="parameters").astype(str)
    return table.value_counts().rename("layers").reset_index()


def check_layer_coverage(model: PeftModel, per_layer: dict[int, set[str]]) -> None:
    """Every decoder layer is adapted, with all 7 projections."""
    n_layers = model.get_base_model().config.get_text_config().num_hidden_layers
    assert set(per_layer) == set(range(n_layers)), (
        f"adapted layers {sorted(per_layer)} != 0..{n_layers - 1}"
    )
    bad = {i: p for i, p in per_layer.items() if p != PROJECTIONS}
    assert not bad, f"unexpected projections per layer: {bad}"


def save_adapter(
    model: PeftModel, tokenizer: PreTrainedTokenizerBase, out_dir: Path
) -> None:
    """Save the adapter, the tokenizer and a licence note next to them."""
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)
    (out_dir / "LICENSE_NOTE.txt").write_text(licence_note(), encoding="utf-8")


def licence_note() -> str:
    """Base model terms, library versions and the non-commercial terms of the data."""
    versions = ", ".join(f"{p} {version(p)}" for p in ["torch", "transformers", "peft"])
    return (
        f"LoRA adapter for {MODEL_ID} (English -> Yoruba translation).\n"
        f"Libraries: {versions}.\n\n"
        "NON-COMMERCIAL USE ONLY. The training data includes MAFAND-MT (CC BY-NC 4.0, "
        "74% of the rows), so this adapter must not be used commercially.\n"
        "Base model: Gemma 3, provided under and subject to the Gemma Terms of Use "
        "(https://ai.google.dev/gemma/terms) and the Gemma Prohibited Use Policy "
        "(https://ai.google.dev/gemma/prohibited_use_policy); they apply to this "
        "adapter and to anything built with it.\n"
        "Other data sources: AfriMGSM and AfriMMLU (Apache-2.0), Belebele "
        "(CC BY-SA 4.0). Details: docs/dataset.md in the repository.\n"
    )


def reload_adapter(base_model: PreTrainedModel, adapter_dir: Path) -> PeftModel:
    """Attach a saved adapter to a freshly loaded base model (inference mode)."""
    return PeftModel.from_pretrained(base_model, adapter_dir)
