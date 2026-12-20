"""Build the English→Yorùbá parallel dataset for LoRA fine-tuning.

Every pair is human-translated and downloaded from its original source:
MAFAND-MT (news), AfriMGSM (maths), AfriMMLU (sciences and humanities) and
Belebele (reading comprehension). No machine translation is used here.

Output: data/fine_tuning/en_yo_parallel.csv with the columns
english, yoruba, category, source (UTF-8, Unicode NFC).

Run from the repository root:
    uv run python -m src.fine_tuning.build_dataset
"""

import io
import re
import unicodedata
from collections import Counter
from pathlib import Path

import pandas as pd
from datasets import load_dataset
from huggingface_hub import get_session

ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = ROOT / "data" / "fine_tuning" / "en_yo_parallel.csv"
COLUMNS = ["english", "yoruba", "category", "source"]
MAFAND_URL = (
    "https://raw.githubusercontent.com/masakhane-io/lafand-mt/main/"
    "data/json_files/en-yor/train.json"
)

Row = dict[str, str]


def clean(text: str | None) -> str:
    """NFC-normalise, strip and collapse whitespace. Tone marks are kept as-is."""
    if text is None:
        return ""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def pair(english: str | None, yoruba: str | None, category: str, source: str) -> Row:
    """Make one output row."""
    return {"english": english, "yoruba": yoruba, "category": category, "source": source}


def load_mafand() -> list[Row]:
    """MAFAND-MT en-yor train split (news sentences)."""
    response = get_session().get(MAFAND_URL)
    response.raise_for_status()
    frame = pd.read_json(io.StringIO(response.text), lines=True)
    return [
        pair(t["en"], t["yor"], "Translation", "mafand_train") for t in frame["translation"]
    ]


def load_afrimgsm() -> list[Row]:
    """AfriMGSM questions; English and Yorùbá align by index within each split."""
    eng = load_dataset("masakhane/afrimgsm", "eng")
    yor = load_dataset("masakhane/afrimgsm", "yor")
    rows = []
    for split in ["train", "test"]:
        assert len(eng[split]) == len(yor[split]), f"afrimgsm {split}: length mismatch"
        for e, y in zip(eng[split], yor[split], strict=True):
            assert e["answer_number"] == y["answer_number"], f"afrimgsm {split}: misaligned"
            rows.append(pair(e["question"], y["question"], "Mathematics", f"afrimgsm_{split}"))
    return rows


def load_afrimmlu() -> list[Row]:
    """AfriMMLU questions; aligned by index, checked by subject and answer letter."""
    eng = load_dataset("masakhane/afrimmlu", "eng")
    yor = load_dataset("masakhane/afrimmlu", "yor")
    rows = []
    for split in ["dev", "validation", "test"]:
        assert len(eng[split]) == len(yor[split]), f"afrimmlu {split}: length mismatch"
        for e, y in zip(eng[split], yor[split], strict=True):
            assert (e["subject"], e["answer"]) == (y["subject"], y["answer"]), (
                f"afrimmlu {split}: misaligned"
            )
            rows.append(
                pair(e["question"], y["question"], "Sciences and humanities", f"afrimmlu_{split}")
            )
    return rows


def load_belebele(dropped: Counter) -> list[Row]:
    """Belebele questions, plus each FLORES passage once.

    The two languages are stored in different orders, so rows are joined on
    (link, question_number). Several questions share one passage, so passages
    are kept once per link.
    """
    eng = load_dataset("facebook/belebele", "eng_Latn")["test"]
    yor = load_dataset("facebook/belebele", "yor_Latn")["test"]
    eng_by_key = {(r["link"], r["question_number"]): r for r in eng}
    rows, seen_links = [], set()
    for y in yor:
        e = eng_by_key.get((y["link"], y["question_number"]))
        if e is None:
            dropped["belebele: no English row for (link, question_number)"] += 1
            continue
        category = "Reading comprehension"
        rows.append(pair(e["question"], y["question"], category, "belebele_question"))
        if y["link"] not in seen_links:
            seen_links.add(y["link"])
            rows.append(pair(e["flores_passage"], y["flores_passage"], category, "belebele_passage"))
    return rows


def finalize(rows: list[Row], dropped: Counter) -> pd.DataFrame:
    """Clean every cell, then drop empty, untranslated and duplicate pairs."""
    frame = pd.DataFrame(rows, columns=COLUMNS)
    for column in ["english", "yoruba"]:
        frame[column] = frame[column].map(clean)

    empty = (frame["english"] == "") | (frame["yoruba"] == "")
    dropped["empty english or yoruba"] += int(empty.sum())
    frame = frame[~empty]

    untranslated = frame["english"] == frame["yoruba"]
    dropped["yoruba == english (untranslated)"] += int(untranslated.sum())
    frame = frame[~untranslated]

    duplicate = frame.duplicated(subset=["english", "yoruba"])
    dropped["exact duplicate pair"] += int(duplicate.sum())
    return frame[~duplicate].reset_index(drop=True)


def self_check(frame: pd.DataFrame) -> None:
    """Asserts the output must satisfy before it is written."""
    assert list(frame.columns) == COLUMNS
    assert (frame[COLUMNS] != "").all().all(), "empty cell"
    for column in ["english", "yoruba"]:
        assert frame[column].map(lambda t: unicodedata.is_normalized("NFC", t)).all()
    assert not frame.duplicated(subset=["english", "yoruba"]).any()
    assert (frame["english"] != frame["yoruba"]).all()


def report(frame: pd.DataFrame, dropped: Counter) -> None:
    """Print the numbers that docs/dataset.md is based on."""
    print(f"rows: {len(frame)}")
    print(frame["category"].value_counts().to_string(), "\n")
    print(frame["source"].value_counts().to_string(), "\n")
    print("dropped:", dict(dropped))
    for column in ["english", "yoruba"]:
        print(f"rows whose {column} side repeats: {int(frame.duplicated(column, keep=False).sum())}")
    lengths = frame.assign(en_chars=frame["english"].str.len(), yo_chars=frame["yoruba"].str.len())
    print(lengths.groupby("source")[["en_chars", "yo_chars"]].describe().round(0).to_string())


def main() -> None:
    """Download every source, build the CSV and print a summary."""
    dropped: Counter = Counter()
    rows = load_mafand() + load_afrimgsm() + load_afrimmlu() + load_belebele(dropped)
    frame = finalize(rows, dropped)
    self_check(frame)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUT_PATH, index=False, encoding="utf-8")
    report(frame, dropped)
    print(f"wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
