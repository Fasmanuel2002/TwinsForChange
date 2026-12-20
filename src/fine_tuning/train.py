"""Training with the Hugging Face Trainer: bf16, activation (gradient) checkpointing,
early stopping on validation loss, best checkpoint kept and reloaded at the end.

Hyperparameters (dataset: ~6,300 training pairs):
- learning rate 2e-4 and at most 3 epochs: Google's Gemma 3 QLoRA guide
  ("Fine-Tune Gemma using Hugging Face Transformers and QLoRA", Gemma 3 version:
  github.com/google/generative-ai-docs, commit a9eff8c576,
  site/en/gemma/docs/core/huggingface_text_finetune_qlora.ipynb) trains gemma-3-4b
  with LoRA at 2e-4 for 3 epochs on 10,000 examples, a dataset of the same size.
- That guide uses effective batch 4, a constant schedule, 3% warmup and max grad
  norm 0.3. Here: effective batch 16 (8 x 2 accumulation, fits easily on an A100 80GB
  in bf16 and gives smoother steps), cosine schedule, 5% warmup, weight decay 0.01,
  max grad norm 1.0 (the Trainer default).
- 3 epochs is only an upper bound (~1,180 optimizer steps): the validation loss is
  checked every 100 steps, training stops after 3 checks without improvement, and the
  checkpoint with the lowest validation loss is restored.
"""

from collections.abc import Callable
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from peft import PeftModel
from transformers import (
    EarlyStoppingCallback,
    PreTrainedTokenizerBase,
    Trainer,
    TrainingArguments,
)

from src.fine_tuning.features import Example


def make_trainer(
    model: PeftModel,
    tokenizer: PreTrainedTokenizerBase,
    train_examples: list[Example],
    validation_examples: list[Example],
    collator: Callable,
    output_dir: Path,
    *,
    learning_rate: float = 2e-4,
    epochs: float = 3,
    batch_size: int = 8,
    grad_accum: int = 2,
    eval_steps: int = 100,
    patience: int = 3,
    max_steps: int = -1,
    bf16: bool = True,
    logging_steps: int = 10,
    seed: int = 42,
) -> Trainer:
    """Trainer that evaluates and checkpoints every `eval_steps`, stops early and
    restores the best checkpoint (lowest validation loss) at the end."""
    args = TrainingArguments(
        output_dir=str(output_dir),
        learning_rate=learning_rate,
        lr_scheduler_type="cosine",
        warmup_steps=0.05,  # a float below 1 is a ratio of the total steps
        weight_decay=0.01,
        max_grad_norm=1.0,
        num_train_epochs=epochs,
        max_steps=max_steps,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        gradient_accumulation_steps=grad_accum,
        bf16=bf16,
        activation_checkpointing=True,  # transformers 5 name for gradient checkpointing
        eval_strategy="steps",
        eval_steps=eval_steps,
        save_strategy="steps",
        save_steps=eval_steps,
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        prediction_loss_only=True,  # token accuracy is computed in evaluate.py
        logging_steps=logging_steps,
        remove_unused_columns=False,
        report_to="none",
        seed=seed,
    )
    return Trainer(
        model=model,
        args=args,
        train_dataset=train_examples,
        eval_dataset=validation_examples,
        data_collator=collator,
        processing_class=tokenizer,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=patience)],
    )


def loss_history(trainer: Trainer) -> pd.DataFrame:
    """Training and validation loss per optimizer step, from the Trainer log."""
    rows = [
        {"step": log["step"], "split": split, "loss": log[key]}
        for log in trainer.state.log_history
        for key, split in [("loss", "train"), ("eval_loss", "validation")]
        if key in log
    ]
    return pd.DataFrame(rows)


def plot_loss_curves(history: pd.DataFrame, best_step: int | None = None) -> plt.Figure:
    """Line plot of training and validation loss, with the restored checkpoint marked."""
    figure, axis = plt.subplots(figsize=(8, 4))
    for split, part in history.groupby("split"):
        axis.plot(
            part["step"],
            part["loss"],
            marker="o" if split == "validation" else None,
            label=split,
        )
    if best_step is not None:
        axis.axvline(
            best_step,
            color="grey",
            linestyle="--",
            label=f"best checkpoint (step {best_step})",
        )
    axis.set_xlabel("optimizer step")
    axis.set_ylabel("loss (Yorùbá tokens)")
    axis.legend()
    return figure


def best_step(trainer: Trainer) -> int | None:
    """Step of the checkpoint restored by `load_best_model_at_end`."""
    checkpoint = trainer.state.best_model_checkpoint
    return int(checkpoint.rsplit("-", 1)[-1]) if checkpoint else None
