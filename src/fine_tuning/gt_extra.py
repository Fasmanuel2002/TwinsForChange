"""Train-only extra: GSM8K maths questions machine-translated English→Yorùbá.

TRAIN-ONLY: these rows come from Google Translate, not from a human. They may
only be added to the training split. They must never enter validation or test,
or the scores would measure how well the model copies Google Translate.

Takes the English questions of GSM8K (openai/gsm8k, main, train), drops any
whose cleaned English already appears in en_yo_parallel.csv, translates them
with the Google Cloud Translation API v2 and writes
data/fine_tuning/en_yo_gt_train_extra.csv (english, yoruba, category, source).

Needs the env var GOOGLE_TRANSLATE_API_KEY. The API is paid per character, so
--limit caps how many questions are sent. Run from the repository root:
    GOOGLE_TRANSLATE_API_KEY=... uv run python -m src.fine_tuning.gt_extra --limit 500
"""

import argparse
import html
import os
import sys

import pandas as pd
from datasets import load_dataset
from huggingface_hub import get_session

from src.fine_tuning.build_dataset import COLUMNS, OUT_PATH, clean

EXTRA_PATH = OUT_PATH.with_name("en_yo_gt_train_extra.csv")
API_URL = "https://translation.googleapis.com/language/translate/v2"
BATCH_SIZE = 100  # the v2 endpoint accepts at most 128 segments per request


def english_questions(limit: int) -> list[str]:
    """First `limit` GSM8K train questions not already in the human dataset."""
    known = set(pd.read_csv(OUT_PATH, keep_default_na=False)["english"])
    questions = [clean(q) for q in load_dataset("openai/gsm8k", "main")["train"]["question"]]
    return [q for q in dict.fromkeys(questions) if q and q not in known][:limit]


def translate(texts: list[str], api_key: str) -> list[str]:
    """Translate English texts to Yorùbá with the Cloud Translation API v2."""
    session, out = get_session(), []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        response = session.post(
            API_URL,
            params={"key": api_key},
            json={"q": batch, "source": "en", "target": "yo", "format": "text"},
            timeout=60,
        )
        response.raise_for_status()
        translations = response.json()["data"]["translations"]
        assert len(translations) == len(batch), "API returned a different number of rows"
        out += [clean(html.unescape(t["translatedText"])) for t in translations]
    return out


def main() -> None:
    """Parse arguments, translate and write the train-only CSV."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=500, help="max questions to translate")
    args = parser.parse_args()

    api_key = os.environ.get("GOOGLE_TRANSLATE_API_KEY")
    if not api_key:
        sys.exit("GOOGLE_TRANSLATE_API_KEY is not set. Export your Cloud Translation API key first.")
    if not OUT_PATH.exists():
        sys.exit(f"{OUT_PATH} is missing. Run python -m src.fine_tuning.build_dataset first.")

    english = english_questions(args.limit)
    frame = pd.DataFrame({"english": english, "yoruba": translate(english, api_key)})
    frame = frame[(frame["yoruba"] != "") & (frame["yoruba"] != frame["english"])]
    frame = frame.assign(category="Mathematics", source="google_translate")[COLUMNS]
    frame.to_csv(EXTRA_PATH, index=False, encoding="utf-8")
    print(f"wrote {len(frame)} train-only rows to {EXTRA_PATH}")


if __name__ == "__main__":
    main()
