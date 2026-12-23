"""QA checks: uploads, collection isolation, RAG_LANGUAGES, router, startup and section order."""

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

from src.modules.app.src import upload_files
from src.modules.rag.languages import LANGUAGES, SWAHILI, YORUBA, languages_to_load
from src.modules.rag.prompts import router_prompt
from src.modules.rag.prompts.rag_prompt import ensure_heading_first
from tests.rag.conftest import FakeSparse

BOTH = "yoruba,swahili"
EN = "### Explanation in English\nIt is 4.\n**Answer:** 4"


def ask(client, **body):
    return client.post("/ask/rag", json={"question": "2 + 2?", **body})


def answer(language) -> str:
    return f"### {language.heading}\n4.\n\n---\n\n{EN}"


@pytest.fixture
def uploads(monkeypatch, qdrant):
    """Uploads go to the same in-memory Qdrant, with fake embeddings."""
    models = (qdrant, DeterministicFakeEmbedding(size=8), FakeSparse())
    monkeypatch.setattr(upload_files, "_models", lambda: models)


@pytest.fixture
def searched(monkeypatch, qdrant) -> list[str]:
    """Names of the collections that were searched."""
    names: list[str] = []
    real = qdrant.query_points

    def spy(*args, **kwargs):
        names.append(kwargs.get("collection_name") or args[0])
        return real(*args, **kwargs)

    monkeypatch.setattr(qdrant, "query_points", spy)
    return names


@pytest.mark.parametrize("language", LANGUAGES.values(), ids=LANGUAGES)
def test_uploads_come_first_and_only_the_language_collection_is_searched(
        start_api, model, uploads, searched, language):
    client = start_api(BOTH)
    upload = client.post("/upload/file", params={"session_id": "s1"},
                         files={"file": ("notes.txt", b"The teacher wrote this long note about adding two numbers together.")})
    assert upload.status_code == 200
    model.replies = [f"{EN}\n\n---\n\n### {language.heading}\n4."]

    result = ask(client, language=language.key, session_id="s1").json()

    assert result["answer"] == answer(language)
    assert result["sources"][0] == {"source_dataset": "user_upload", "search_context": "notes.txt",
                                    "pedagogical_answer": "The teacher wrote this long note about adding two numbers together."}
    assert [s["source_dataset"] for s in result["sources"][1:]] == [f"{language.key}_lessons"] * 3
    assert set(searched) == {language.collection, "user_s1"}
    prompt = model.prompts[0]
    assert prompt.index("[Source: user_upload]") < prompt.index(f"[Source: {language.key}_lessons]")


@pytest.mark.parametrize("language", LANGUAGES.values(), ids=LANGUAGES)
def test_router_on_and_school_question_searches_the_language(
        start_api, model, monkeypatch, searched, language):
    monkeypatch.setenv("ROUTER_ENABLED", "1")
    monkeypatch.setattr(router_prompt, "classifier_llm", model.runnable)
    model.replies = ['{"needs_rag": true}', answer(language)]
    assert ask(start_api(BOTH), language=language.key).json()["answer"] == answer(language)
    assert searched == [language.collection]


def test_not_loaded_language_searches_nothing(start_api, model, searched):
    assert ask(start_api("yoruba"), language="swahili", session_id="s1").status_code == 503
    assert searched == [] and model.prompts == []


@pytest.mark.parametrize("value", ["Swahili", "", None, "swa"])
def test_bad_language_values_are_422(start_api, value):
    assert ask(start_api(BOTH), language=value).status_code == 422


@pytest.mark.parametrize("value, expected", [
    (" SWAHILI ", [SWAHILI]), ("swahili,yoruba", [SWAHILI, YORUBA]), (" , ,", [YORUBA]),
    ("swahili,swahili", [SWAHILI, SWAHILI])])
def test_rag_languages_values(monkeypatch, value, expected):
    monkeypatch.setenv("RAG_LANGUAGES", value)
    assert languages_to_load() == expected


@pytest.mark.parametrize("value", ["french", "yoruba;swahili", "yoruba swahili"])
def test_rag_languages_bad_values_stop_the_start(start_api, value):
    with pytest.raises(ValueError, match="RAG_LANGUAGES"):
        start_api(value)


def test_repeated_name_loads_once(start_api, qdrant, model):
    client = start_api("swahili,swahili")
    assert qdrant.count("hack4edu_swahili").count == 4
    model.replies = [answer(SWAHILI)]
    assert ask(client, language="swahili").status_code == 200


def test_only_swahili(start_api, qdrant):
    client = start_api("swahili", corpora=("swahili",))
    assert [c.name for c in qdrant.get_collections().collections] == ["hack4edu_swahili"]
    assert ask(client).status_code == 503  # no `language` means Yorùbá


def test_missing_swahili_csv_stops_the_start_only_when_asked(start_api):
    with pytest.raises(FileNotFoundError, match="dataset_rag_swahili.csv"):
        start_api(BOTH, corpora=("yoruba",))


@pytest.mark.parametrize("language", LANGUAGES.values(), ids=LANGUAGES)
@pytest.mark.parametrize("english, local", [
    ("### 🇬🇧 Explanation in English", "### 🇳🇬 {}"),
    ("### Explanation in English", "###  {}:"),
    ("### Explanation in English", "### {} "),
])
def test_english_first_is_reordered(language, english, local):
    local = local.format(language.heading)
    text = f"Sure!\n{english}\nE\n\n---\n\n{local}\nL\n"
    assert ensure_heading_first(text, language.heading) == f"{local}\nL\n\n---\n\n{english}\nE"


@pytest.mark.parametrize("text", [
    EN, "### Maelezo kwa Kiswahili\n4.", "4", "",
    "### Explanation in English\nE",
])
def test_missing_section_is_left_alone(text):
    assert ensure_heading_first(text, SWAHILI.heading) == text
