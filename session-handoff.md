# Session handoff

## Next step: Swahili RAG, R4 (author)
R1 to R3 passed (`qa/rag_swahili_qa_report.md`). Nothing has run yet with the real Qdrant, bge-m3 and Gemma. The code is on `feat/rag-swahili`, ready for a pull request to `main`.

1. **On the work PC:** set `RAG_LANGUAGES=yoruba,swahili` in `.env`, start the backend and send `{"question": "...", "language": "swahili"}` to `POST /ask/rag` at `/docs`. The first start indexes 15,791 Swahili rows, and the app doesn't answer until it finishes.
2. **A Swahili speaker** checks the sentences listed in the QA report.
3. **Production:** in the `Dockerfile`, add `COPY dataset_rag_swahili.csv ./` after `COPY dataset_rag.csv ./`, and set `RAG_LANGUAGES=yoruba,swahili` on the server. Keep `yoruba` in the list, or the website stops working. Watch the memory (app 1 GB, Qdrant 768 MB).
4. **Website (not started):** a language selector that sends `language`, and the heading `### Maelezo kwa Kiswahili` in `site/src/app/core/markdown.ts`.
5. **Open Minor findings:** QA-S01 (English-first answers aren't reordered if the Swahili heading has a flag or another style; look for it in the real run), QA-S02 (Yorùbá references in the shared fallback prompt and one Swahili router example), QA-S05 (`/ask/plain` rejects an unknown `language`). QA-S03 and QA-S04 (docs) are fixed.

## Next step: fine-tuning
1. Swahili (F11): the code is only on the author's laptop, not committed. Run `ft-qa-engineer` on it first. After a PASS, commit, push (ask the author) and check that CI is green.
2. **Author (F12):** run `notebooks/fine_tuning_swahili.ipynb` on a Colab A100, `SMOKE_TEST = True` first. See "Swahili run" in `docs/fine_tuning_runbook.md`.
3. **Author (F7):** save the executed Yorùbá notebook with its outputs and confirm that its last cell passed.
4. **Open Minor findings (QA round 4):** QA-010 (`docs/dataset.md` says about 5 correct pairs are dropped, QA counts 10–12), QA-013 (alpha 64 vs 16 in Google's Gemma 3 guide; documented, early stopping guards it), QA-014 (`evaluate.py` sets `tokenizer.padding_side = "left"` on the shared tokenizer; training is unaffected today).
5. F1b (Google Translate extra) still waits for an API key.
