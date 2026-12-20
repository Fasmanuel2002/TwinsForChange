"""Load the English→Yorùbá pairs and split them into train / validation / test.

Needs pandas and `datasets` (through build_dataset), not torch, so the split can be
checked on any machine.

Cleaning before the split (QA round 1, see docs/dataset.md):
- Rows whose Yorùbá/English character ratio is outside 0.4 to 2.5 are dropped
  (41 MAFAND rows, mostly neighbouring sentences shifted by one).
- 4 rows whose Yorùbá belongs to a different English sentence are dropped.

Split rules:
- Rows that share a normalised English side or a normalised Yorùbá side form one
  group, and a whole group always lands in one split, so no sentence is repeated
  across splits.
- Groups are assigned per stratum with a fixed seed (stratified split).
- The stratum is the `group` column: the category, except that Belebele questions
  (mostly written without tone marks, see docs/dataset.md) form their own group,
  so they are reported separately and never mixed into the Reading comprehension
  score. They are dropped from train after the split (kept in validation and test),
  so the model is never taught to leave tone marks out.
- Google-Translate rows (optional train-only extra) are only ever added to train.
"""

import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from src.fine_tuning.build_dataset import OUT_PATH as DATASET_PATH

EXTRA_PATH = DATASET_PATH.with_name("en_yo_gt_train_extra.csv")
UNTONED_GROUP = "Reading comprehension (untoned questions)"
UNTONED_SOURCE = "belebele_question"
SPLITS = ("train", "validation", "test")
RATIO_RANGE = (0.4, 2.5)  # Yorùbá/English characters; the middle 98% is 0.57 to 1.98
# Yorùbá is the translation of a neighbouring row (checked by hand, docs/dataset.md).
MISALIGNED_ENGLISH = {
    "Officers Torture Brother Vadim Kutsenko in Chita, Russia",
    "U.S. Lawmakers Propose Resolution; Call on Russia to Release Brother Dennis Christensen",
    "About what percentage of survey respondents from China report having paid a bribe",
    "As of 2013, share of people in the India who think political parties are corrupt is",
}


def nfc(text: str) -> str:
    """Unicode NFC, so tone marks and under-dots are always composed the same way."""
    return unicodedata.normalize("NFC", text)


def text_key(text: str) -> str:
    """Key used to detect repeated sentences: NFC, lowercase, whitespace collapsed."""
    return re.sub(r"\s+", " ", nfc(text)).strip().lower()


def read_pairs(path: Path) -> pd.DataFrame:
    """Read a pairs CSV (english, yoruba, category, source) with NFC text."""
    frame = pd.read_csv(path, keep_default_na=False)
    for column in ["english", "yoruba"]:
        frame[column] = frame[column].map(nfc)
    return frame


def drop_noisy_pairs(frame: pd.DataFrame) -> pd.DataFrame:
    """Drop length-ratio outliers and the known misaligned pairs."""
    ratio = frame["yoruba"].str.len() / frame["english"].str.len()
    misaligned = frame["english"].map(
        lambda text: any(text.startswith(m) for m in MISALIGNED_ENGLISH)
    )
    keep = ratio.between(*RATIO_RANGE) & ~misaligned
    print(
        f"dropped {int((~ratio.between(*RATIO_RANGE)).sum())} length-ratio outliers "
        f"and {int(misaligned.sum())} misaligned pairs"
    )
    return frame[keep].reset_index(drop=True)


def load_pairs(path: Path = DATASET_PATH) -> pd.DataFrame:
    """Human-translated pairs (noisy ones dropped) plus the reporting `group` column."""
    frame = drop_noisy_pairs(read_pairs(path))
    untoned = frame["source"] == UNTONED_SOURCE
    frame["group"] = frame["category"].where(~untoned, UNTONED_GROUP)
    return frame


def sentence_groups(frame: pd.DataFrame) -> np.ndarray:
    """Group id per row: rows connected through a shared English or Yorùbá key."""
    parent = list(range(len(frame)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for column in ["english", "yoruba"]:
        first_row: dict[str, int] = {}
        for i, key in enumerate(frame[column].map(text_key)):
            if key in first_row:
                parent[root(i)] = root(first_row[key])
            else:
                first_row[key] = i
    return np.array([root(i) for i in range(len(frame))])


def split_pairs(
    frame: pd.DataFrame,
    seed: int = 42,
    validation_frac: float = 0.1,
    test_frac: float = 0.1,
) -> pd.DataFrame:
    """Add a `split` column: a grouped, stratified train/validation/test split."""
    frame = frame.reset_index(drop=True).assign(sentence_group=sentence_groups(frame))
    rng = np.random.default_rng(seed)
    split_of_group: dict[int, str] = {}
    # A sentence group belongs to the stratum of its first row.
    stratum_of_group = frame.groupby("sentence_group", sort=True)["group"].first()
    group_sizes = frame["sentence_group"].value_counts()
    for stratum in sorted(stratum_of_group.unique()):
        groups = rng.permutation(
            stratum_of_group.index[stratum_of_group == stratum].to_numpy()
        )
        n_rows = int(group_sizes.loc[groups].sum())
        targets = {
            "test": round(test_frac * n_rows),
            "validation": round(validation_frac * n_rows),
        }
        filled = {"test": 0, "validation": 0}
        for group in groups:
            split = next(
                (s for s in ["test", "validation"] if filled[s] < targets[s]), "train"
            )
            split_of_group[group] = split
            if split != "train":
                filled[split] += int(group_sizes.loc[group])
    frame["split"] = frame["sentence_group"].map(split_of_group)
    return frame.drop(columns="sentence_group")


def drop_untoned_from_train(frame: pd.DataFrame) -> pd.DataFrame:
    """Remove the untoned Belebele questions from train; validation and test keep them."""
    untoned_train = (frame["group"] == UNTONED_GROUP) & (frame["split"] == "train")
    return frame[~untoned_train].reset_index(drop=True)


def add_train_extra(frame: pd.DataFrame, path: Path = EXTRA_PATH) -> pd.DataFrame:
    """Append the machine-translated extra to train only, if the file exists.

    Extra rows whose English or Yorùbá key appears in validation or test are dropped.
    """
    if not path.exists():
        return frame
    extra = read_pairs(path)
    held_out = frame[frame["split"] != "train"]
    held_out_keys = set(held_out["english"].map(text_key)) | set(
        held_out["yoruba"].map(text_key)
    )
    leaks = extra["english"].map(text_key).isin(held_out_keys) | extra["yoruba"].map(
        text_key
    ).isin(held_out_keys)
    extra = extra[~leaks].assign(group=lambda f: f["category"], split="train")
    print(
        f"train-only extra: added {len(extra)} rows, dropped {int(leaks.sum())} that overlap val/test"
    )
    return pd.concat([frame, extra], ignore_index=True)


def assert_no_leak(frame: pd.DataFrame) -> None:
    """Fail if a normalised English or Yorùbá sentence sits in two splits, if
    machine-translated rows are outside train, or if untoned rows are in train."""
    for column in ["english", "yoruba"]:
        splits_per_key = frame.groupby(frame[column].map(text_key))["split"].nunique()
        repeated = splits_per_key[splits_per_key > 1]
        assert repeated.empty, (
            f"{len(repeated)} {column} sentences appear in more than one split"
        )
    machine = frame["source"] == "google_translate"
    assert (frame.loc[machine, "split"] == "train").all(), (
        "machine-translated rows outside train"
    )
    untoned = frame["group"] == UNTONED_GROUP
    assert (frame.loc[untoned, "split"] != "train").all(), "untoned rows in train"


def split_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Rows per group and split (for the notebook)."""
    table = pd.crosstab(
        frame["group"], frame["split"], margins=True, margins_name="All"
    )
    return table[[*SPLITS, "All"]]


def prepare_splits(seed: int = 42) -> pd.DataFrame:
    """Load, split, drop untoned train rows, add the optional train-only extra and
    check for leaks."""
    frame = add_train_extra(
        drop_untoned_from_train(split_pairs(load_pairs(), seed=seed))
    )
    assert_no_leak(frame)
    return frame
