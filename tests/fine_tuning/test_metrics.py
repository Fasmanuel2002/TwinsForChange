"""sacreBLEU / chrF++ sanity checks on toy inputs, through the project's own function."""

import pytest

pytest.importorskip("torch")  # evaluate.py imports torch and peft at module level
pytest.importorskip("peft")

from src.fine_tuning.evaluate import corpus_scores

SENTENCES = ["Ẹ káàárọ̀, báwo ni?", "Mo fẹ́ràn ìwé kíkà púpọ̀."]


def test_identical_hypothesis_scores_100() -> None:
    scores = corpus_scores(SENTENCES, SENTENCES)
    assert scores["BLEU"] == pytest.approx(100)
    assert scores["chrF++"] == pytest.approx(100)


def test_empty_hypothesis_scores_0() -> None:
    scores = corpus_scores(["", ""], SENTENCES)
    assert scores["BLEU"] == 0
    assert scores["chrF++"] == 0


def test_corpus_level_not_mean_of_sentences() -> None:
    from sacrebleu.metrics import BLEU

    hyps = ["a b c d e f", "x y"]
    refs = ["a b c d e f", "p q r s t u v w"]
    corpus = corpus_scores(hyps, refs)["BLEU"]
    sentence_mean = (
        sum(BLEU().sentence_score(h, [r]).score for h, r in zip(hyps, refs)) / 2
    )
    assert corpus != pytest.approx(sentence_mean)
