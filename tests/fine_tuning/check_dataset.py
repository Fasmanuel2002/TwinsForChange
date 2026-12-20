"""QA checks on data/fine_tuning/en_yo_parallel.csv and its train/validation/test split.

Run: uv run python tests/fine_tuning/check_dataset.py
Prints a count for every check. Exit code 1 if a blocking check fails.
Only needs pandas (no torch).
"""

import math
import sys
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.fine_tuning.data import prepare_splits, text_key

CSV = ROOT / "data/fine_tuning/en_yo_parallel.csv"
COLUMNS = ["english", "yoruba", "category", "source"]
CATEGORIES = {
    "Translation",
    "Reading comprehension",
    "Sciences and humanities",
    "Mathematics",
}
TONES = set("àáèéìíòóùúńǹÀÁÈÉÌÍÒÓÙÚŃǸ")  # tone marks; under-dots alone are not tones
DIACRITICS = TONES | set("ẹọṣẸỌṢ")


def strip_marks(text: str) -> str:
    """Lowercase text with every combining mark removed (diacritic-insensitive key)."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def main() -> int:
    failures: list[str] = []

    def check(name: str, count: int, blocking: bool = True) -> None:
        status = "ok" if count == 0 else ("FAIL" if blocking else "WARN")
        print(f"[{status}] {name}: {count}")
        if count and blocking:
            failures.append(name)

    raw = CSV.read_bytes()
    raw.decode("utf-8")  # raises if not UTF-8
    print(f"[ok] UTF-8 decodes; {len(raw)} bytes")
    df = pd.read_csv(CSV, keep_default_na=False)
    print(f"rows: {len(df)}; columns: {list(df.columns)}")
    check("missing columns", len(set(COLUMNS) - set(df.columns)))
    check(
        "empty/blank cells",
        int((df[COLUMNS].apply(lambda s: s.str.strip() == "")).sum().sum()),
    )
    check(
        "cells with leading/trailing whitespace",
        int(sum((df[c] != df[c].str.strip()).sum() for c in COLUMNS)),
    )
    check(
        "categories outside the documented set", len(set(df["category"]) - CATEGORIES)
    )
    print("rows per category:", df["category"].value_counts().to_dict())
    print("rows per source:", df["source"].value_counts().to_dict())

    en, yo = df["english"], df["yoruba"]
    check("exact duplicate pairs", int(df.duplicated(["english", "yoruba"]).sum()))
    check(
        "rows sharing English with another row",
        int(en.duplicated(keep=False).sum()),
        False,
    )
    check(
        "rows sharing Yoruba with another row",
        int(yo.duplicated(keep=False).sum()),
        False,
    )
    check("Yoruba == English", int((en == yo).sum()))
    check(
        "Yoruba == English after lowercase",
        int((en.str.lower() == yo.str.lower()).sum()),
        False,
    )
    no_marks = ~yo.map(lambda s: any(c in DIACRITICS for c in s))
    check("Yoruba with no diacritic at all", int(no_marks.sum()), False)
    print("  by source:", df[no_marks]["source"].value_counts().to_dict())
    no_tone = ~yo.map(lambda s: any(c in TONES for c in s))
    print(
        "Yoruba with no tone mark, by source:",
        df[no_tone]["source"].value_counts().to_dict(),
    )
    check(
        "cells not in NFC",
        int(
            sum(
                (df[c] != df[c].map(lambda s: unicodedata.normalize("NFC", s))).sum()
                for c in ["english", "yoruba"]
            )
        ),
    )
    nfd_yo = yo.map(lambda s: unicodedata.normalize("NFD", s))
    print(
        "Yoruba cells containing combining marks after NFD:",
        int(nfd_yo.map(lambda s: any(unicodedata.combining(c) for c in s)).sum()),
    )
    check(
        "Yoruba==English ignoring diacritics (stripped marks)",
        int((en.map(strip_marks) == yo.map(strip_marks)).sum()),
        False,
    )

    ratio = (yo.str.len() / en.str.len()).rename("ratio")
    print(
        "length ratio YO/EN quantiles:",
        ratio.quantile([0.01, 0.05, 0.5, 0.95, 0.99]).round(2).to_dict(),
    )
    deviation = ratio.map(math.log).abs()
    worst = (
        df.assign(ratio=ratio, dev=deviation)
        .sort_values("dev", ascending=False)
        .head(20)
    )
    print("WORST 20 length-ratio rows (inspect manually):")
    for i, r in worst.iterrows():
        print(
            f"  row {i} ratio {r.ratio:.2f} [{r.source}] EN={r.english[:70]!r} YO={r.yoruba[:70]!r}"
        )

    split = prepare_splits(seed=42)
    split_again = prepare_splits(seed=42)
    check(
        "split not deterministic", int(not split["split"].equals(split_again["split"]))
    )
    print("split sizes:", split["split"].value_counts().to_dict())
    print(pd.crosstab(split["group"], split["split"], margins=True).to_string())
    print(pd.crosstab(split["category"], split["split"]).to_string())
    for col in ["english", "yoruba"]:
        for name, fn in [
            ("exact", lambda s: s),
            ("normalised", text_key),
            ("diacritics-stripped", strip_marks),
        ]:
            n = split.groupby(split[col].map(fn))["split"].nunique()
            check(f"{col} sentences in >1 split ({name})", int((n > 1).sum()))
    # cross-column leak: a test English equal to a train Yoruba (copied text)
    tr = split[split["split"] == "train"]
    ho = split[split["split"] != "train"]
    keys = set(tr["english"].map(text_key)) | set(tr["yoruba"].map(text_key))
    cross = ho["english"].map(text_key).isin(keys) | ho["yoruba"].map(text_key).isin(
        keys
    )
    check(
        "held-out rows whose English or Yoruba text equals a train text (either side)",
        int(cross.sum()),
    )
    print()
    print("FAILED:" if failures else "all blocking checks passed", failures or "")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
