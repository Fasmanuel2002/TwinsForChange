"""The languages of the tutor: each one has its own corpus, collection and prompt."""

import os
from dataclasses import dataclass

from langchain_core.prompts import ChatPromptTemplate

from src.modules.rag.prompts.rag_prompt import initial_prompt
from src.modules.rag.prompts.rag_prompt_swahili import swahili_prompt


@dataclass(frozen=True)
class Language:
    """What differs between languages in the RAG."""

    key: str  # value of `language` in the API and in RAG_LANGUAGES
    name: str  # as written in the prompts
    csv: str  # corpus file in the repository root
    collection: str
    prompt: ChatPromptTemplate
    heading: str  # answer section shown first, as written in the prompt


YORUBA = Language(
    key="yoruba",
    name="Yorùbá",
    csv="dataset_rag.csv",
    collection="hack4edu_collection",
    prompt=initial_prompt,
    heading="Àlàyé ní Èdè Yorùbá",
)
SWAHILI = Language(
    key="swahili",
    name="Swahili",
    csv="dataset_rag_swahili.csv",
    collection="hack4edu_swahili",
    prompt=swahili_prompt,
    heading="Maelezo kwa Kiswahili",
)
LANGUAGES = {language.key: language for language in (YORUBA, SWAHILI)}


def languages_to_load() -> list[Language]:
    """The languages in RAG_LANGUAGES (comma-separated), only Yorùbá if it is empty."""
    names = os.getenv("RAG_LANGUAGES", "").lower().split(",")
    keys = [name.strip() for name in names if name.strip()] or [YORUBA.key]
    unknown = [key for key in keys if key not in LANGUAGES]
    if unknown:
        raise ValueError(f"RAG_LANGUAGES: unknown {unknown}, use {list(LANGUAGES)}")
    return [LANGUAGES[key] for key in keys]
