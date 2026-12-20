"""Evaluation on the held-out test set, per group and overall.

- Generation metrics: corpus-level BLEU and chrF++ (sacreBLEU, `CHRF(word_order=2)`)
  on greedy translations, NFC-normalised like the references.
- Teacher-forced metrics: mean cross-entropy and next-token accuracy on the Yorùbá
  target tokens only (the masked labels, including the end-of-turn token). These are
  training diagnostics, not translation-quality scores, and are labelled so.
- "All" mixes two orthographies (the untoned Belebele questions), so "All (toned)"
  is reported too and is the headline score.

The baseline is the same model with the adapter switched off
(`with model.disable_adapter(): ...`), i.e. the original Gemma 4 E4B, on the same
rows and the same prompt.
"""

from collections.abc import Callable

import pandas as pd
import torch
import torch.nn.functional as F
from peft import PeftModel
from sacrebleu.metrics import BLEU, CHRF
from transformers import PreTrainedTokenizerBase

from src.fine_tuning.data import UNTONED_GROUP, nfc
from src.fine_tuning.features import (
    END_OF_TURN,
    IGNORE_INDEX,
    Example,
    prompt_text,
    tokenize_frame,
)

METRICS = ["BLEU", "chrF++", "loss", "token_accuracy"]
DIAGNOSTIC = {"loss": "loss (diagnostic)", "token_accuracy": "token_acc (diagnostic)"}
BLEU_METRIC = BLEU()
CHRF_METRIC = CHRF(word_order=2)


def translate(
    model: PeftModel,
    tokenizer: PreTrainedTokenizerBase,
    frame: pd.DataFrame,
    batch_size: int = 16,
    max_new_tokens: int = 1024,
) -> list[str]:
    """Greedy English→Yorùbá translations, in the row order of `frame`.

    Rows are batched by source length; each batch may generate up to
    4 × (longest English source in tokens) + 32 new tokens, capped at `max_new_tokens`
    (Yorùbá takes about 2.5 times as many tokens as English with this tokenizer).
    """
    model.eval()
    tokenizer.padding_side = "left"
    stop_ids = [tokenizer.eos_token_id, tokenizer.convert_tokens_to_ids(END_OF_TURN)]
    source_lengths = [
        len(ids)
        for ids in tokenizer(list(frame["english"]), add_special_tokens=False)[
            "input_ids"
        ]
    ]
    order = sorted(range(len(frame)), key=source_lengths.__getitem__)
    outputs = [""] * len(frame)
    for start in range(0, len(order), batch_size):
        indices = order[start : start + batch_size]
        rows = frame.iloc[indices]
        prompts = [
            prompt_text(tokenizer, r.english, r.category)
            for r in rows.itertuples(index=False)
        ]
        batch = tokenizer(
            prompts, add_special_tokens=False, padding=True, return_tensors="pt"
        ).to(model.device)
        budget = min(max_new_tokens, 4 * max(source_lengths[i] for i in indices) + 32)
        with torch.no_grad():
            generated = model.generate(
                input_ids=batch["input_ids"],
                attention_mask=batch["attention_mask"],
                max_new_tokens=budget,
                do_sample=False,
                eos_token_id=stop_ids,
                pad_token_id=tokenizer.pad_token_id,
            )
        texts = tokenizer.batch_decode(
            generated[:, batch["input_ids"].shape[1] :], skip_special_tokens=True
        )
        for i, text in zip(indices, texts, strict=True):
            outputs[i] = nfc(text.strip())
    return outputs


def teacher_forced_metrics(
    model: PeftModel, examples: list[Example], collator: Callable, batch_size: int = 8
) -> dict[str, float]:
    """Mean loss and next-token accuracy over the Yorùbá (unmasked) tokens."""
    model.eval()
    loss_sum, correct, total = 0.0, 0, 0
    for start in range(0, len(examples), batch_size):
        batch = {
            k: v.to(model.device)
            for k, v in collator(examples[start : start + batch_size]).items()
        }
        with torch.no_grad():
            logits = model(
                input_ids=batch["input_ids"], attention_mask=batch["attention_mask"]
            ).logits
        labels = batch["labels"][:, 1:]
        mask = labels != IGNORE_INDEX
        target_logits = logits[:, :-1][mask].float()
        loss_sum += F.cross_entropy(target_logits, labels[mask], reduction="sum").item()
        correct += (target_logits.argmax(-1) == labels[mask]).sum().item()
        total += int(mask.sum())
    return {"loss": loss_sum / total, "token_accuracy": correct / total}


def corpus_scores(hypotheses: list[str], references: list[str]) -> dict[str, float]:
    """Corpus-level BLEU (13a tokenizer) and chrF++ (char order 6, word order 2),
    sacreBLEU defaults otherwise."""
    return {
        "BLEU": BLEU_METRIC.corpus_score(hypotheses, [references]).score,
        "chrF++": CHRF_METRIC.corpus_score(hypotheses, [references]).score,
    }


def metric_signatures() -> dict[str, str]:
    """sacreBLEU signatures, so the scores can be compared with other papers.
    Only valid after `corpus_scores` has run (sacreBLEU needs the reference count)."""
    return {
        "BLEU": str(BLEU_METRIC.get_signature()),
        "chrF++": str(CHRF_METRIC.get_signature()),
    }


def evaluate_model(
    model: PeftModel,
    tokenizer: PreTrainedTokenizerBase,
    test: pd.DataFrame,
    collator: Callable,
    batch_size: int = 16,
    max_new_tokens: int = 1024,
) -> tuple[pd.DataFrame, pd.Series]:
    """All metrics per group, for all rows and for all toned rows (without the untoned
    Belebele questions); also returns the translations."""
    predictions = pd.Series(
        translate(model, tokenizer, test, batch_size, max_new_tokens), index=test.index
    )
    rows = []
    toned = test[test["group"] != UNTONED_GROUP]
    for group, part in [*test.groupby("group"), ("All", test), ("All (toned)", toned)]:
        rows.append(
            {
                "group": group,
                "rows": len(part),
                **corpus_scores(
                    predictions[part.index].tolist(), part["yoruba"].tolist()
                ),
                **teacher_forced_metrics(
                    model, tokenize_frame(tokenizer, part), collator, batch_size
                ),
            }
        )
    return pd.DataFrame(rows).set_index("group"), predictions


def compare(baseline: pd.DataFrame, finetuned: pd.DataFrame) -> pd.DataFrame:
    """Baseline vs fine-tuned per group, with the difference for each metric.
    Loss and token accuracy are labelled as teacher-forced diagnostics."""
    columns = {("rows", ""): baseline["rows"]}
    for metric in METRICS:
        label = DIAGNOSTIC.get(metric, metric)
        columns[(label, "baseline")] = baseline[metric]
        columns[(label, "fine-tuned")] = finetuned[metric]
        columns[(label, "change")] = finetuned[metric] - baseline[metric]
    return pd.DataFrame(columns).round(3)


def example_translations(
    test: pd.DataFrame,
    baseline: pd.Series,
    finetuned: pd.Series,
    per_group: int = 5,
    seed: int = 42,
) -> pd.DataFrame:
    """`per_group` random test rows per group: source, reference and both outputs."""
    shuffled = test.sample(frac=1, random_state=seed)
    sample = (
        shuffled.groupby("group").head(per_group).sort_values("group", kind="stable")
    )
    return pd.DataFrame(
        {
            "group": sample["group"],
            "english": sample["english"],
            "reference": sample["yoruba"],
            "baseline": baseline[sample.index],
            "fine-tuned": finetuned[sample.index],
        }
    ).reset_index(drop=True)
