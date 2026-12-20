"""LoRA checks on a tiny random Gemma 3 and on the real gemma-3-4b-it config (meta device).

Needs torch, transformers and peft (runs in CI; skipped on the Intel Mac).
"""

import math
import re

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("peft")
pytest.importorskip("transformers")

from gated import from_hub
from peft import get_peft_model
from test_smoke import tiny_gemma3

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
    model = tiny_gemma3()
    ids = torch.randint(5, 1000, (2, 12))
    with torch.no_grad():
        base = model(input_ids=ids).logits
    peft_model = get_peft_model(model, lora_config()).eval()
    with torch.no_grad():
        wrapped = peft_model(input_ids=ids).logits
    assert (base - wrapped).abs().max().item() < 1e-5


def test_only_adapters_trainable_and_count_matches_formula() -> None:
    peft_model = get_peft_model(tiny_gemma3(), lora_config())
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


def test_every_layer_gets_all_seven_projections_only_in_language_model() -> None:
    peft_model = get_peft_model(tiny_gemma3(), lora_config())
    names = list(adapted_modules(peft_model))
    assert names and all(".language_model." in n for n in names)
    per_layer: dict[int, set[str]] = {}
    for n in names:
        layer, proj = LAYER.search(n).groups()
        per_layer.setdefault(int(layer), set()).add(proj)
    assert per_layer == {0: PROJECTIONS, 1: PROJECTIONS}  # tiny model: 2 layers


def test_no_adapter_in_vision_tower_or_projector() -> None:
    peft_model = get_peft_model(tiny_gemma3(), lora_config())
    assert not [
        n
        for n in adapted_modules(peft_model)
        if "vision_tower" in n or "multi_modal_projector" in n
    ]
    # the SigLIP tower has q/k/v_proj Linears, so the regex (not the names) keeps it clean
    vision = [
        n
        for n, m in peft_model.named_modules()
        if "vision_tower" in n and n.endswith("q_proj")
    ]
    assert vision


def test_gradients_reach_adapters_and_loss_drops() -> None:
    peft_model = get_peft_model(tiny_gemma3(), lora_config()).train()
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
    for _ in range(60):
        loss = peft_model(input_ids=ids, labels=ids).loss
        loss.backward()
        optimizer.step()
        optimizer.zero_grad()
        losses.append(loss.item())
    assert all(math.isfinite(x) for x in losses), "non-finite loss"
    # Gemma 4 CI run: 12.48 -> 11.53 in 40 steps. Gemma 3 has the same shape (random
    # labels, frozen embeddings, vocabulary 262,208 so ln(V)=12.48) but is not yet
    # measured: loose bounds with 60 steps until the first CI run gives the real curve.
    assert losses[0] - losses[-1] > 0.3, losses[::10]
    assert sum(losses[-10:]) < sum(losses[:10]) - 3.0, losses[::10]
    for n, p in peft_model.named_parameters():
        if n in base_before:
            assert torch.equal(p, base_before[n]), f"base weight changed: {n}"


def test_gemma3_regex_on_real_config_matches_expected_modules() -> None:
    """gemma-3-4b-it (config.json: 34 layers, hidden 2560, intermediate 10240, 8 heads,
    4 KV heads, head_dim 256, vocab 262,208): per layer q 2560->2048, k/v 2560->1024,
    o 2048->2560, gate/up 2560->10240, down 10240->2560, so sum(in + out) = 54,784;
    7 * 34 = 238 modules and 32 * 54,784 * 34 = 59,604,992 trainable parameters.
    The SigLIP tower (27 layers) also has q/k/v/out Linears but must not match."""
    from transformers import AutoConfig, Gemma3ForConditionalGeneration

    config = from_hub(lambda: AutoConfig.from_pretrained("google/gemma-3-4b-it"))
    text = config.text_config
    assert (text.hidden_size, text.intermediate_size, text.num_hidden_layers) == (
        2560,
        10240,
        34,
    )
    with torch.device("meta"):
        model = Gemma3ForConditionalGeneration(config)
    linears = {n: m for n, m in model.named_modules() if isinstance(m, torch.nn.Linear)}
    matched = {n: m for n, m in linears.items() if re.fullmatch(LORA_TARGETS, n)}
    assert len(matched) == 238
    assert (
        sum(32 * (m.in_features + m.out_features) for m in matched.values())
        == 59_604_992
    )
    assert all(".language_model." in n for n in matched)
    assert [n for n in linears if "vision_tower" in n and n.endswith("q_proj")]
