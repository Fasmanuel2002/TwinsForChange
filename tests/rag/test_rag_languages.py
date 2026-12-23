"""The tutor in Yorùbá and Swahili, through POST /ask/rag."""

import hashlib
import json
import re

import pytest

from src.modules.rag.languages import LANGUAGES, SWAHILI, YORUBA, languages_to_load
from src.modules.rag.prompts import router_prompt

# Taken from the code before Swahili was added.
YORUBA_TUTOR_SHA256 = "031d4cd08d5c48d05059bb80a4570a6a4d5d621f1f25244172e4710c7818addb"
YORUBA_ROUTER_SHA256 = "bb44aa398cccf1b497831183d4f70beea53a4040dc9820cea830b39e6078c8e2"

ENGLISH = "### Explanation in English\nIt is 4.\n**Answer:** 4"


def prompt_text(language) -> str:
    return language.prompt.messages[0].prompt.template


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def ask(client, **body):
    return client.post("/ask/rag", json={"question": "2 + 2?", **body})


def both_sections(language) -> str:
    """An answer in the wrong order, English first."""
    return f"{ENGLISH}\n\n---\n\n### {language.heading}\n4."


def test_yoruba_tutor_prompt_is_unchanged():
    assert sha256(prompt_text(YORUBA)) == YORUBA_TUTOR_SHA256


@pytest.mark.parametrize("language", LANGUAGES.values(), ids=LANGUAGES)
def test_prompt_example_has_five_correct_equations(language):
    text = prompt_text(language)
    section = text[text.index(f"### {language.heading}"):text.index("### Explanation in English")]
    equations = re.findall(r"\$(\d+) ([÷×+-]) \$?([\d.]+) = \$(\d+) —", section)
    operations = {"÷": lambda a, b: a / b, "×": lambda a, b: a * b, "+": lambda a, b: a + b, "-": lambda a, b: a - b}
    assert len(equations) == 5
    for a, sign, b, result in equations:
        assert operations[sign](float(a), float(b)) == pytest.approx(float(result))


def test_swahili_prompt_has_no_yoruba_left():
    assert not re.search(r"yor[uù]b|[ẹọṣ]|\u0300|\u0301", prompt_text(SWAHILI), re.IGNORECASE)


def test_languages_to_load(monkeypatch):
    monkeypatch.delenv("RAG_LANGUAGES")
    assert languages_to_load() == [YORUBA]
    monkeypatch.setenv("RAG_LANGUAGES", " Yoruba, swahili ")
    assert languages_to_load() == [YORUBA, SWAHILI]
    monkeypatch.setenv("RAG_LANGUAGES", "yoruba,french")
    with pytest.raises(ValueError, match="french"):
        languages_to_load()


def test_default_settings_load_only_yoruba(start_api, model, qdrant):
    client = start_api(corpora=("yoruba",))  # no Swahili CSV, as in the Docker image today
    assert [c.name for c in qdrant.get_collections().collections] == ["hack4edu_collection"]
    model.replies = [both_sections(YORUBA)]
    assert ask(client).status_code == 200


@pytest.mark.parametrize("body, language", [
    ({}, YORUBA), ({"language": "yoruba"}, YORUBA), ({"language": "swahili"}, SWAHILI)])
def test_each_language_uses_its_own_chain_and_lessons(start_api, model, qdrant, body, language):
    client = start_api("yoruba,swahili")
    assert qdrant.count("hack4edu_collection").count == qdrant.count("hack4edu_swahili").count == 4
    model.replies = [both_sections(language)]

    result = ask(client, **body).json()

    assert [s["source_dataset"] for s in result["sources"]] == [f"{language.key}_lessons"] * 3
    context = "\n---\n".join(
        f"[Source: {s['source_dataset']}]\n[Question]: {s['search_context']}\n{s['pedagogical_answer']}"
        for s in result["sources"])
    assert model.prompts == [prompt_text(language).format(context=context, question="2 + 2?")]
    assert result["answer"] == f"### {language.heading}\n4.\n\n---\n\n{ENGLISH}"


def test_unknown_language_is_rejected(start_api):
    response = ask(start_api(), language="french")
    assert response.status_code == 422
    assert "'yoruba' or 'swahili'" in response.json()["detail"][0]["msg"]


def test_language_not_loaded_gives_a_clear_error(start_api, model):
    response = ask(start_api("yoruba"), language="swahili")
    assert response.status_code == 503
    assert response.json()["detail"] == "The language 'swahili' is not loaded on this server. Loaded: yoruba"
    assert model.prompts == []


@pytest.mark.parametrize("language", LANGUAGES.values(), ids=LANGUAGES)
@pytest.mark.parametrize("refusal", ["NO_MATCH", "example 4"])
def test_no_match_falls_back_to_the_general_assistant(start_api, model, language, refusal):
    if refusal == "example 4":
        refusal = re.search(r"on Jupiter\?\n\[Tutor Response\]:\n(.*\n.*)\n", prompt_text(language)).group(1)
    model.replies = [refusal, "Hello!"]
    result = ask(start_api("yoruba,swahili"), language=language.key).json()
    assert result == {"answer": "Hello!", "sources": []}


@pytest.mark.parametrize("language", LANGUAGES.values(), ids=LANGUAGES)
def test_router_uses_the_language_of_the_request(start_api, model, monkeypatch, language):
    monkeypatch.setenv("ROUTER_ENABLED", "1")
    monkeypatch.setattr(router_prompt, "classifier_llm", model.runnable)
    model.replies = ['{"needs_rag": false}', "Hello!"]

    result = ask(start_api("yoruba,swahili"), language=language.key).json()

    assert result == {"answer": "Hello!", "sources": []}
    assert f"a bilingual {language.name}–English classroom tutor" in model.prompts[0]
    assert ("Yorùbá" in model.prompts[0]) == (language is YORUBA)


def test_yoruba_router_prompt_is_unchanged(start_api, model, monkeypatch):
    sent = []
    monkeypatch.setenv("ROUTER_ENABLED", "1")

    class Classifier:
        async def ainvoke(self, messages):
            sent.extend(messages)
            return messages[2]  # an example answer: {"needs_rag": true}

    monkeypatch.setattr(router_prompt, "classifier_llm", Classifier())
    model.replies = ["4"]
    assert len(ask(start_api()).json()["sources"]) == 3

    system, *few_shot, _question = sent
    few_shot = [[type(message).__name__, message.content] for message in few_shot]
    assert sha256(json.dumps([system.content, few_shot])) == YORUBA_ROUTER_SHA256
