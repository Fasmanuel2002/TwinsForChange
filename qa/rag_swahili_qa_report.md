# Swahili RAG QA report (round 1, 2026-12-23)

**Verdict: PASS** (0 Blocker, 0 Major, 5 Minor). No earlier report existed.

PASS means the code and data match `docs/rag_swahili.md` with fake models. It does not certify the Swahili text or the answers of the real model.

## What was run

| Command or check | Result |
|---|---|
| `.venv/bin/python -m pytest tests/rag -q` | 48 passed (18 developer, 30 new in `tests/rag/test_qa_rag.py`) |
| `.venv/bin/ruff check src/modules/rag/languages.py tests/rag` | All checks passed |
| Both CSVs with `pd.read_csv(path)`, as the app loads them | 15,791 rows and 4 columns each, rows per source match the spec, 0 missing or blank cells, same result with `keep_default_na=False`, 0 repeated rows. Swahili: 0 non-NFC cells, no Yorùbá text |
| Swahili CSV against the original datasets (every row, not only 5 per source) | AfriMGSM 258/258, AfriMMLU 608/608, Belebele 900/900, MAFAND 6,552/6,552, GSM8K 7,473/7,473 match. MAFAND has 0 untranslated and 0 pairs outside the length ratio |
| Notebook code cells run again in a scratch folder | CSV byte-identical to the committed one; drops 445 / 341 / 201 as in `docs/dataset.md` |
| `dataset_rag.csv` | same md5 as `HEAD` (`070e1a52...`) |
| Yorùbá against `git show HEAD:` | tutor prompt, general prompt, router prompt and examples, model settings, CSV path and collection are identical; new and old section reordering agree on 200,000 generated texts |
| Tutor prompts line by line (92 lines each) | every difference is the language name or Swahili text; rules are the same |
| Maths in the examples, both prompts, Swahili and English sections | 10/10 equations right in each |
| Chain and API | each language searches only its collection; uploads go first, then 3 lessons of that language; router on and off; no-match fallback; not loaded gives 503 and searches nothing; bad values give 422; bad `RAG_LANGUAGES` stops the start; default start works without the Swahili CSV |

## Findings

### Blocker
None.

### Major
None.

### Minor
- **QA-S01** `src/modules/rag/prompts/rag_prompt.py:158-159`: an English-first answer is not reordered if the Swahili heading is written as `### 🇹🇿 Maelezo ...`, `### 🇰🇪 Maelezo ...`, `## Maelezo ...`, `### **Maelezo ...**` or `### Maelezo Kwa Kiswahili`. The flag class is only `[🇳🇬\s]`. The student still gets both sections, English first. Probe: `ensure_heading_first("### Explanation in English\nE\n\n### 🇹🇿 Maelezo kwa Kiswahili\nS", "Maelezo kwa Kiswahili")` returns the input unchanged. The prompt's examples have no flags or other styles, so how often Gemma does this is unknown (R4).
- **QA-S02** `src/modules/rag/prompts/router_prompt.py:57` and `rag_prompt.py:145`: the Swahili path still shows Yorùbá references. The Swahili router examples keep "Cuéntame sobre el Imperio de Oyó", and the shared fallback prompt names Yorùbá but not Swahili ("or any other" covers it).
- **QA-S03** `src/modules/rag/rag.md:16`, `docs/commands.md`: with `RAG_LANGUAGES=swahili` alone, a request without `language` returns 503 (`test_only_swahili`), and the website sends no `language`. No doc warns about it. `yoruba,swahili` works.
- **QA-S04** `docs/source_of_truths.md:27`, `docs/backend_stack.md:22`: they name only `hack4edu_collection` and say nothing about Swahili, `language` or `RAG_LANGUAGES`.
- **QA-S05** `src/modules/app/src/models/ask_models.py:8`: `/ask/plain` shares the request model, so it now rejects an unknown `language` with 422, although it never uses the field.

## Already there for Yorùbá before this work (not in the verdict)
- With uploads, the model gets up to 6 blocks, but the prompt says "up to 3".
- Section reordering needs the exact heading, and drops any text before the first heading when it reorders.
- The no-match check looks for `NO_MATCH` or "verified database". If the model writes only the first line of Example 4, there is no fallback.
- A collection is indexed again only if the row count differs, not if the text changed.
- `dataset_rag.csv` has 708 cells that are not NFC.
- `docs/commands.md` lists `BILINGUAL_ALWAYS`; only `prompts/language_mode.py` reads it, and nothing imports that file.

## Known source noise (documented, not corrected)
- 4 sampled MAFAND rows share their Swahili text with a different English sentence.
- One AfriMGSM train solution writes `32 + 42 + 74` for `32 + 42 = 74`.

## To verify by the author

### A Swahili speaker checks
In `src/modules/rag/prompts/rag_prompt_swahili.py`:
1. The terms in the maths rules: `Pesa zilizosalia`, `alimpa`, `Hatua ya`, and the label `Jibu`.
2. The heading `Maelezo kwa Kiswahili`.
3. Example 1: "Hebu tutatue hesabu hii hatua kwa hatua" and the five step sentences.
4. Example 2: the question "Jina la kiungo kinachodhibiti kazi zote katika mwili wa binadamu ni nini? A) Ini B) Ubongo C) Moyo D) Figo" and the answer "Kiungo kinachodhibiti kazi zote ... ni ubongo. Kwa hivyo, chaguo B ndilo jibu sahihi."
5. Example 3: "Walimu na wanafunzi wanafanya kazi pamoja katika shule yetu." and its explanation.
6. Example 4: "Samahani, swali hili bado halipo katika mkusanyiko wetu wa maarifa."

In `src/modules/rag/prompts/router_prompt.py`: "Ni kiungo gani kinachodhibiti mwili? A) Ini B) Ubongo C) Moyo", "Wanafunzi wanafanya kazi pamoja.", "Asante, mwalimu!" and the word "suajili".

### Real run (R4)
- With Qdrant, bge-m3 and Gemma: Swahili questions retrieve relevant lessons, answers are Swahili first with both headings, and the no-match and router paths behave.
- On the server: add `COPY dataset_rag_swahili.csv ./` to the `Dockerfile` before turning Swahili on, and set `RAG_LANGUAGES=yoruba,swahili`. Check first-start indexing time and memory (app limit 1g, Qdrant 768m).
- The website does not send `language` yet, and `site/src/app/core/markdown.ts` only recognises the Yorùbá and English headings.
