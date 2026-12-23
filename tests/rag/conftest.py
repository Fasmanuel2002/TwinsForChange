"""Runs the API without any model or server: fake model, fake embeddings, Qdrant in memory."""

import os

# Before any project import, so neither .env nor the shell can point to a real endpoint.
os.environ.update(
    PYTHON_DOTENV_DISABLED="1",
    LLM_MODEL="fake",
    LLM_BASE_URL="http://127.0.0.1:9/v1",
    LLM_API_KEY="fake",
    OLLAMA_BASE_URL="http://127.0.0.1:9",
    QDRANT_CLIENT_URL="http://127.0.0.1:9",
    ROUTER_ENABLED="0",
    RAG_LANGUAGES="",
)

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langchain_qdrant.sparse_embeddings import SparseEmbeddings, SparseVector
from qdrant_client import QdrantClient

from src.modules.app.main import app
from src.modules.rag import build_rag_runtime as runtime
from src.modules.rag.prompts import rag_prompt


class FakeSparse(SparseEmbeddings):
    """One dimension per letter, so the tests don't download BM25."""

    def embed_query(self, text: str) -> SparseVector:
        letters = sorted(set(text.lower()))
        return SparseVector(indices=[ord(c) for c in letters], values=[1.0] * len(letters))

    def embed_documents(self, texts: list[str]) -> list[SparseVector]:
        return [self.embed_query(text) for text in texts]


class FakeModel:
    """Gives the replies in order and keeps every prompt it received."""

    def __init__(self) -> None:
        self.replies: list[str] = []
        self.prompts: list[str] = []
        self.runnable = RunnableLambda(self._answer)

    def _answer(self, prompt) -> AIMessage:
        messages = prompt if isinstance(prompt, list) else prompt.to_messages()
        self.prompts.append("\n".join(message.content for message in messages))
        return AIMessage(self.replies.pop(0))


@pytest.fixture
def model(monkeypatch) -> FakeModel:
    fake = FakeModel()
    monkeypatch.setattr(rag_prompt, "llm", fake.runnable)
    return fake


@pytest.fixture
def qdrant(monkeypatch) -> QdrantClient:
    client = QdrantClient(":memory:")
    monkeypatch.setattr(runtime, "get_qdrant_client", lambda: client)
    return client


@pytest.fixture
def start_api(monkeypatch, tmp_path, model, qdrant):
    """Starts the API with 4 lessons for each language in `corpora`."""
    monkeypatch.setattr(runtime, "get_embedding_model", lambda: DeterministicFakeEmbedding(size=8))
    monkeypatch.setattr(runtime, "get_sparse_model", FakeSparse)
    monkeypatch.setattr(runtime, "REPO_PATH", tmp_path)
    clients = []

    def start(rag_languages: str = "", corpora: tuple[str, ...] = ("yoruba", "swahili")) -> TestClient:
        files = {"yoruba": "dataset_rag.csv", "swahili": "dataset_rag_swahili.csv"}
        for key in corpora:
            pd.DataFrame({
                "language": key,
                "source_dataset": f"{key}_lessons",
                "search_context": [f"{key} question {i}" for i in range(4)],
                "pedagogical_answer": [f"{key} answer {i}" for i in range(4)],
            }).to_csv(tmp_path / files[key], index=False)
        monkeypatch.setenv("RAG_LANGUAGES", rag_languages)
        client = TestClient(app)
        client.__enter__()  # runs the startup, where the RAG is built
        clients.append(client)
        return client

    yield start
    for client in clients:
        client.__exit__(None, None, None)
