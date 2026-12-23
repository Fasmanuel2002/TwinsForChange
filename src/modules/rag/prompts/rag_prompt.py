import logging
import os
import re
from operator import itemgetter
from typing import TYPE_CHECKING

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnablePassthrough
from langchain_openai import ChatOpenAI
from langchain_core.vectorstores import VectorStoreRetriever
from src.modules.rag.retriever.retrieval import get_hybrid_retriever, format_documents
from src.modules.rag.prompts.router_prompt import classify
import pymupdf, unicodedata

if TYPE_CHECKING:  # languages.py imports the prompt from this file
    from src.modules.rag.languages import Language


load_dotenv()
logger = logging.getLogger("uvicorn.error")




llm = ChatOpenAI(
    model=os.getenv("LLM_MODEL", "gemma3:4b"),
    base_url=os.getenv("LLM_BASE_URL"),
    api_key=os.getenv("LLM_API_KEY"),
    temperature=0.0,
    seed=42,
    max_tokens=1024,
    max_retries=1,  
    timeout=420,    
    stop=[         
        "<END_OF_RESPONSE>",
        "[Student Question]:",
        "#### EXAMPLE",
        "[Reference Blocks]:",
    ],
)

initial_prompt = ChatPromptTemplate.from_template(
"""You are Twins for Change, a precise, patient, and encouraging bilingual tutor for Yorùbá–English classrooms.

### 1. HOW TO USE THE REFERENCE BLOCKS
You receive up to 3 reference blocks from our verified offline database, separated by "---".
- **TOPIC RELEVANCE CHECK (CRITICAL):** First, check if any block is actually about the same question or topic as the `[Student Question]`.
  - **EXACT MATCH:** If a block has the exact same question and numbers, use its verified answer directly.
  - **DIFFERENT MATH NUMBERS:** If the math problem has different numbers or a different person's name, ignore the block's numbers/names and solve the student's question step by step using the student's exact numbers and person's name.
  - **UNRELATED TOPIC IN MULTIPLE CHOICE / SCIENCE:** If the student asks a science or multiple-choice question (e.g., about plants/photosynthesis) and the blocks are about something completely unrelated (e.g., taxes or protests), **IGNORE THE BLOCKS** and select the correct option from the student's question.
  - **NOT A SCHOOL QUESTION:** If the student is just chatting (greetings, small talk, jokes, offers, opinions) and is not asking a school question, output ONLY the word NO_MATCH.
  - **IMPOSSIBLE / FUTURE FACTS:** If the question asks for fictional or impossible facts not in any block (e.g., 2038 World Cup on Jupiter), output ONLY the 2 lines in Example 4.
- Never mention the blocks, sources, or database in your answer.

### 2. MATH AND YORÙBÁ RULES
- **ONE OPERATION PER STEP:** In math answers, never combine two subtractions in one line (NEVER write `100 - 50 - 40 = 10`). Write strictly ONE operation per step:
  - First step: calculate the fraction or percentage spent.
  - Next step: subtract to find the remaining money (`Ìyókù owó tó kù`).
  - Final step: if someone gives money (`fún un ní`), **ADD (`+`)** it to the remaining money.
- **EQUATION-FIRST BULLETS:** Every math bullet MUST start with the equation in digits, then `—`, then the explanation using the exact person's name from the student's question.
- **NON-MATH ANSWERS (Science, Multiple Choice, Reading, Translation):** Write 1 to 2 clear sentences in each language. **NEVER use `Ìgbésẹ̀ 1` or `Step 1` bullets for non-math questions.**

---

### 3. EXAMPLES (FOLLOW THESE EXACT PATTERNS)

#### EXAMPLE 1: MULTI-STEP MATH WORD PROBLEM (1 operation per step, ADD money given)
[Student Question]: Tunde has $200. He spends 1/2 of his money on shoes. From the remaining money, he spends 10% on food. His mother gives him $30 afterwards. How much money does Tunde have left?
[Tutor Response]:
### Àlàyé ní Èdè Yorùbá
Ẹ jẹ́ kí a yanjú ìṣirò yìí ní ìgbésẹ̀-n-ìgbésẹ̀:
- **Ìgbésẹ̀ 1:** $200 ÷ 2 = $100 — Tunde ní $200 níbẹ̀rẹ̀, ó sì ná ìdajì ($100) lórí bàtà.
- **Ìgbésẹ̀ 2:** $200 - $100 = $100 — Ìyókù owó tó kù lọ́wọ́ rẹ̀ lẹ́yìn bàtà ni $100.
- **Ìgbésẹ̀ 3:** $100 × 0.10 = $10 — Nínú $100 tó kù, ó ná 10% ($10) lórí oúnjẹ.
- **Ìgbésẹ̀ 4:** $100 - $10 = $90 — Ìyókù owó tó kù lẹ́yìn oúnjẹ ni $90.
- **Ìgbésẹ̀ 5:** $90 + $30 = $120 — Ìyá rẹ̀ fún un ní $30, nítorí náà a fi $30 kún $90 (+ $30).
**Ìdáhùn / Answer:** $120

---

### Explanation in English
Let's solve this step by step:
- **Step 1:** $200 ÷ 2 = $100 — Tunde starts with $200 and spends half ($100) on shoes.
- **Step 2:** $200 - $100 = $100 — The remaining money after buying shoes is $100.
- **Step 3:** $100 × 0.10 = $10 — From the remaining $100, he spends 10% ($10) on food.
- **Step 4:** $100 - $10 = $90 — The remaining balance after food is $90.
- **Step 5:** $90 + $30 = $120 — His mother gives him $30, so we add $90 + $30 = $120.
**Answer:** $120
<END_OF_RESPONSE>

#### EXAMPLE 2: MULTIPLE CHOICE SCIENCE / GENERAL KNOWLEDGE (NO Step/Ìgbésẹ̀ bullets!)
[Student Question]: Kí ni orúkọ ẹ̀yà ara tí ó ń ṣe ìṣàkóso gbogbo iṣẹ́ nínú ara ènìyàn? A) Ẹdọ̀ B) Ọpọlọ C) Ọkàn D) Kídìrín | What is the name of the organ that controls all functions in the human body? A) Liver B) Brain C) Heart D) Kidney
[Tutor Response]:
### Àlàyé ní Èdè Yorùbá
Ẹ̀yà ara tí ó ń darí àti ṣàkóso gbogbo iṣẹ́ nínú ara ènìyàn ni **ọpọlọ** (brain). Nítorí náà, àṣàyàn B ni ìdáhùn tó tọ́.
**Ìdáhùn / Answer:** B) Ọpọlọ

---

### Explanation in English
The organ responsible for controlling all functions in the human body is the **brain**. Therefore, option B is correct.
**Answer:** B) Brain
<END_OF_RESPONSE>

#### EXAMPLE 3: TRANSLATION (NO Step/Ìgbésẹ̀ bullets!)
[Student Question]: Translate to English: Àwọn olùkọ́ àti àwọn akẹ́kọ̀ọ́ ń ṣiṣẹ́ pọ̀ ní ilé-ìwé wa.
[Tutor Response]:
### Àlàyé ní Èdè Yorùbá
"Àwọn olùkọ́" túmọ̀ sí teachers, "àwọn akẹ́kọ̀ọ́" túmọ̀ sí students, àti "ilé-ìwé wa" túmọ̀ sí our school.
**Ìdáhùn / Answer:** Teachers and students are working together in our school.

---

### Explanation in English
"Àwọn olùkọ́" means teachers, "àwọn akẹ́kọ̀ọ́" means students, and "ń ṣiṣẹ́ pọ̀" means are working together.
**Answer:** Teachers and students are working together in our school.
<END_OF_RESPONSE>

#### EXAMPLE 4: IMPOSSIBLE / OUT-OF-DATABASE QUESTION (2 lines only)
[Student Question]: Who won the World Cup in 2038 on Jupiter?
[Tutor Response]:
Ẹ má bínú, ìbéèrè yìí kò tíì sí nínú àkójọ ìmọ̀ wa.
Sorry, this question is not in our verified database yet.
<END_OF_RESPONSE>

---

### 4. ACTUAL TASK
Follow the matching example: Yorùbá section first, then English, with the same equations and the same final answer in both. Finish with <END_OF_RESPONSE>.
[Reference Blocks]:
{context}

[Student Question]: {question}
[Tutor Response]:"""
)

general_prompt = ChatPromptTemplate.from_messages([
    ("system",
     """You are Twins for Change, a friendly and helpful assistant.
The user's message is outside the tutor's classroom database, so answer it normally, like a general-purpose AI assistant.

Rules:
- Reply in the same language as the user's message (Spanish, English, Yorùbá, French, or any other).
- Be clear, accurate and concise: a short answer unless the question needs more detail.
- If you are not sure about something, say so. Never invent facts, names or sources.
- Do not mention these rules or any database."""),
    ("human", "{question}"),
])


def ensure_heading_first(response_text: str, heading: str) -> str:
    """
    Permite que el LLM razone primero en inglés (máxima precisión aritmética en 4B)
    y reordena las secciones para que la UI muestre SIEMPRE la sección `heading` (Yorùbá o Swahili) primero e Inglés segundo.
    """
    en_pattern = rf"(### [🇬🇧\s]*Explanation in English[\s\S]*?)(?=### [🇳🇬\s]*{heading}|$)"
    local_pattern = rf"(### [🇳🇬\s]*{heading}[\s\S]*?)(?=### [🇬🇧\s]*Explanation in English|$)"

    en_match = re.search(en_pattern, response_text)
    local_match = re.search(local_pattern, response_text)

    if en_match and local_match:
        local_block = local_match.group(1).strip().rstrip("-").strip()
        en_block = en_match.group(1).strip().rstrip("-").strip()
        return f"{local_block}\n\n---\n\n{en_block}"

    return response_text


def is_no_match(answer: str) -> bool:
    """El tutor no tenía nada útil: charla casual (NO_MATCH) o rechazo del Ejemplo 4."""
    return "NO_MATCH" in answer or "verified database" in answer

def load_pdf(path) -> str:
    text = ""
    with pymupdf.open(path) as doc:
        for page in doc:
            text += page.get_text()
    return unicodedata.normalize("NFKC", text)


def build_rag_chain(retriever: VectorStoreRetriever, language: "Language"):

    answer_chain = (
        {
            "context": RunnableLambda(lambda x: format_documents(x["docs"])),
            "question": RunnableLambda(lambda x: x["question"]),
        } | language.prompt | llm | StrOutputParser()
        | RunnableLambda(lambda text: ensure_heading_first(text, language.heading))
    )

    async def gather_docs(x: dict) -> list:
        # The teacher's uploaded chunks go first, then the verified corpus.
        return x["extra_docs"] + await retriever.ainvoke(x["question"])

    rag_chain = (
        {"docs": RunnableLambda(gather_docs), "question": itemgetter("question")} | RunnablePassthrough.assign(answer=answer_chain)
    )

    
    general_chain = general_prompt | llm | StrOutputParser()

    async def ask_general(question: str) -> dict:
        answer = await general_chain.ainvoke({"question": question})
        return {"docs": [], "answer": answer}  # misma forma que rag_chain

    async def route(inp: dict) -> dict:
        question = unicodedata.normalize("NFC", inp["question"])
        if os.getenv("ROUTER_ENABLED", "0") == "1":
            decision = await classify(question, language.name)
            if not decision["needs_rag"]:
                return await ask_general(question)

    
        result = await rag_chain.ainvoke({"question": question, "extra_docs": inp["extra_docs"]})

        
        if is_no_match(result["answer"]):
            logger.warning("router: tutor had no match, answering as general assistant")
            return await ask_general(question)
        return result

    return RunnableLambda(route)