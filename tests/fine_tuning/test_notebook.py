"""Static checks on notebooks/fine_tuning.ipynb (no torch, no GPU)."""

import json
import re
from pathlib import Path

import pytest

NOTEBOOK = Path(__file__).resolve().parents[2] / "notebooks/fine_tuning.ipynb"


@pytest.fixture(scope="module")
def code() -> str:
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    return "\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "code")


def test_no_local_paths_or_secrets(code: str) -> None:
    assert "/Users/" not in code and "C:\\" not in code
    assert not re.search(
        r"hf_[A-Za-z0-9]{20,}|api[_-]?key\s*=\s*['\"]", code, re.IGNORECASE
    )


def test_installs_are_pinned(code: str) -> None:
    installs = [line for line in code.splitlines() if line.startswith("%pip install")]
    assert installs
    for line in installs:
        for pkg in line.split()[3:]:
            assert "==" in pkg, f"unpinned: {pkg}"


def test_asserts_a100_gpu_and_prints_memory_before_model_load(code: str) -> None:
    before_model = code.split("load_base_model")[0]
    asserts_a100 = re.search(
        r"assert[^\n]*(get_device_name[^\n]*A100|A100[^\n]*get_device_name)",
        before_model,
    )
    assert asserts_a100, "the notebook never asserts that the GPU is an A100"
    assert "total_memory" in before_model or "mem_get_info" in before_model


def test_notebook_has_no_training_logic(code: str) -> None:
    for banned in ["TrainingArguments(", "LoraConfig(", "BLEU(", "CHRF(", "def "]:
        assert banned not in code, f"logic in notebook: {banned}"


def test_training_can_resume_after_disconnect(code: str) -> None:
    assert "resume_from_checkpoint" in code or "get_last_checkpoint" in code
