"""LoRA checks on a tiny random Gemma 4 and on the real E4B config (meta device).

Needs torch, transformers and peft (runs in CI; skipped on the Intel Mac).
"""

import math
import re

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("peft")
pytest.importorskip("transformers")

from peft import get_peft_model

from src.fine_tuning.lora import LORA_TARGETS, lora_config

PROJECTIONS = {
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
}
LAYER = re.compile(r"language_model\.layers\.(\d+)\.\w+\.(\w+)$")


def tiny_gemma4():
    """Random Gemma 4: 4 text layers (last 2 share KV) and a clippable vision tower."""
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
    return Gemma4ForConditionalGeneration(config).eval()


def adapted_modules(model):
    return {
        n: m
        for n, m in model.named_modules()
        if hasattr(m, "lora_A") and "default" in m.lora_A
    }


def test_config_is_explicit() -> None:
    cfg = lora_config()
    assert cfg.r == 32 and cfg.bias == "none"
    assert cfg.lora_alpha / cfg.r == 2 and 0 <= cfg.lora_dropout < 1


def test_identity_at_init() -> None:
    model = tiny_gemma4()
    ids = torch.randint(5, 1000, (2, 12))
    with torch.no_grad():
        base = model(input_ids=ids).logits
    peft_model = get_peft_model(model, lora_config()).eval()
    with torch.no_grad():
        wrapped = peft_model(input_ids=ids).logits
    assert (base - wrapped).abs().max().item() < 1e-5


def test_only_adapters_trainable_and_count_matches_formula() -> None:
    peft_model = get_peft_model(tiny_gemma4(), lora_config())
    trainable = {n: p for n, p in peft_model.named_parameters() if p.requires_grad}
    assert trainable and all(".lora_A." in n or ".lora_B." in n for n in trainable)
    assert not [
        n
        for n, p in peft_model.named_parameters()
        if p.requires_grad is False and "lora_" in n
    ]
    r = 32
    expected = sum(
        r * (m.get_base_layer().in_features + m.get_base_layer().out_features)
        for m in adapted_modules(peft_model).values()
    )
    assert sum(p.numel() for p in trainable.values()) == expected
    assert peft_model.get_nb_trainable_parameters()[0] == expected
    for m in adapted_modules(peft_model).values():
        base = m.get_base_layer()
        assert tuple(m.lora_A["default"].weight.shape) == (r, base.in_features)
        assert tuple(m.lora_B["default"].weight.shape) == (base.out_features, r)
        assert not m.lora_B["default"].weight.abs().any()  # B starts at zero


def test_every_layer_gets_the_intended_modules_only_in_language_model() -> None:
    peft_model = get_peft_model(tiny_gemma4(), lora_config())
    names = list(adapted_modules(peft_model))
    assert all(".language_model." in n for n in names)
    assert not [n for n in names if "vision" in n or "audio" in n]
    per_layer: dict[int, set[str]] = {}
    for n in names:
        layer, proj = LAYER.search(n).groups()
        per_layer.setdefault(int(layer), set()).add(proj)
    assert set(per_layer) == {0, 1, 2, 3}
    for layer, projs in per_layer.items():
        shared = (
            layer >= 2
        )  # num_kv_shared_layers=2 in the tiny config: no k_proj / v_proj
        assert projs == (PROJECTIONS - {"k_proj", "v_proj"} if shared else PROJECTIONS)


def test_clipping_wrapper_is_untouched() -> None:
    peft_model = get_peft_model(tiny_gemma4(), lora_config())
    clippable = [
        m for m in peft_model.modules() if type(m).__name__ == "Gemma4ClippableLinear"
    ]
    assert clippable
    assert all(type(m.linear) is torch.nn.Linear for m in clippable)


def test_gradients_reach_adapters_and_loss_drops() -> None:
    peft_model = get_peft_model(tiny_gemma4(), lora_config()).train()
    base_before = {
        n: p.detach().clone()
        for n, p in peft_model.named_parameters()
        if not p.requires_grad
    }
    torch.manual_seed(0)
    ids = torch.randint(5, 1000, (4, 16))
    optimizer = torch.optim.AdamW(
        [p for p in peft_model.parameters() if p.requires_grad], lr=5e-3
    )
    losses = []
    for _ in range(40):
        loss = peft_model(input_ids=ids, labels=ids).loss
        loss.backward()
        optimizer.step()
        optimizer.zero_grad()
        losses.append(loss.item())
    assert all(math.isfinite(x) for x in losses), "non-finite loss"
    # CI: 12.48 -> 11.53 in 40 steps (ln(262144)=12.48, frozen embeddings): a drop >0.5 nats, falling every 10 steps
    assert losses[0] - losses[-1] > 0.5, losses[::10]
    assert all(a > b for a, b in zip(losses[::10], losses[10::10])), losses[::10]
    for n, p in peft_model.named_parameters():
        if n in base_before:
            assert torch.equal(p, base_before[n]), f"base weight changed: {n}"


def test_e4b_regex_on_real_config_matches_expected_modules() -> None:
    """E4B (config.json: 42 layers, hidden 2560, intermediate 10240, 18 KV-shared layers):
    k_proj/v_proj exist only on layers 0-23, so 24*7 + 18*5 = 258 adapted modules and
    32 * sum(in + out) = 69,763,072 trainable parameters (global layers use head_dim 512)."""
    from transformers import AutoConfig, Gemma4ForConditionalGeneration

    try:
        config = AutoConfig.from_pretrained("google/gemma-4-E4B-it")
    except OSError as error:
        pytest.skip(f"config not available: {error}")
    assert (config.text_config.hidden_size, config.text_config.intermediate_size) == (
        2560,
        10240,
    )
    with torch.device("meta"):
        model = Gemma4ForConditionalGeneration(config)
    matched = {
        n: m
        for n, m in model.named_modules()
        if isinstance(m, torch.nn.Linear) and re.fullmatch(LORA_TARGETS, n)
    }
    assert len(matched) == 258
    assert (
        sum(32 * (m.in_features + m.out_features) for m in matched.values())
        == 69_763_072
    )
    assert not [n for n in matched if "vision" in n or "audio" in n]
