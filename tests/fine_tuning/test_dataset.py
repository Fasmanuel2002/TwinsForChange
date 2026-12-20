"""Runs the dataset QA script (check_dataset.py) under pytest. Needs only pandas."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("check_dataset.py")
CSV = Path(__file__).resolve().parents[2] / "data/fine_tuning/en_yo_parallel.csv"


@pytest.mark.skipif(not CSV.exists(), reason="dataset not built (build_dataset)")
def test_dataset_blocking_checks_pass(capsys: pytest.CaptureFixture[str]) -> None:
    spec = importlib.util.spec_from_file_location("check_dataset", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main() == 0, capsys.readouterr().out[-2000:]
