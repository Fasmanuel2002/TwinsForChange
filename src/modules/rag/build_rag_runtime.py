from pathlib import Path
import pandas as pd
from langchain_core.runnables import Runnable
from src.modules.rag.languages import languages_to_load
from src.modules.rag.storage.qdrant_manager import (get_qdrant_client, get_embedding_model, get_sparse_model, probe_vector_size, ensure_collection)
from src.modules.rag.loaders.robust_text_loader import add_documents_vector_store
from src.modules.rag.retriever.retrieval import get_hybrid_retriever
from src.modules.rag.prompts.rag_prompt import build_rag_chain

REPO_PATH = Path(__file__).resolve().parents[3]


def build_rag_runtime() -> dict[str, Runnable]:
    "One RAG chain per language in RAG_LANGUAGES, by language key"
    languages = languages_to_load()
    qdrant_client = get_qdrant_client()
    embedding_model = get_embedding_model()
    sparse_embeddings = get_sparse_model()
    vector_size = probe_vector_size(embedding_model)

    chains = {}
    for language in languages:
        ensure_collection(qdrant_client, language.collection, vector_size)
        df_african = pd.read_csv(REPO_PATH / language.csv)
        vector_store = add_documents_vector_store(
            df_african, qdrant_client, language.collection, embedding_model, sparse_embeddings)
        chains[language.key] = build_rag_chain(get_hybrid_retriever(vector_store), language)
    return chains
