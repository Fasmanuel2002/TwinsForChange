# English → Yorùbá parallel dataset (F1)

Translator findings for the developer. Built 2026-12-20.

## File
- Path: `data/fine_tuning/en_yo_parallel.csv` (gitignored, never commit).
- Rebuild: `uv run python -m src.fine_tuning.build_dataset` (downloads every source again; the output is byte-identical across runs, md5 `581f38aaf4c368864265cc7b94cfe6b8`).
- Encoding: UTF-8, every text cell Unicode NFC. Read it with `pd.read_csv(path, keep_default_na=False)`.
- Columns: `english, yoruba, category, source`.
- Direction: **English → Yorùbá** (`english` is the input, `yoruba` the label).
- Every pair is human-translated. No machine translation and no `[UNK]` tokens in this file.
- Not split. The developer makes the train/validation/test split.

## Rows
8,800 rows in total.

| category | rows | sources |
|---|---|---|
| Translation | 6,549 | `mafand_train` 6,549 |
| Reading comprehension | 1,388 | `belebele_question` 900, `belebele_passage` 488 |
| Sciences and humanities | 605 | `afrimmlu_test` 497, `afrimmlu_validation` 83, `afrimmlu_dev` 25 |
| Mathematics | 258 | `afrimgsm_test` 250, `afrimgsm_train` 8 |

The categories are unbalanced: MAFAND news is 74% of the rows. Stratify the split by `category` (or by `source`).

## What each source contributes
- **MAFAND-MT** (`masakhane-io/lafand-mt`, `data/json_files/en-yor/train.json`): news sentences. Only the train file is used. The repo also has `dev.json` and `test.json` for en-yor, which are human-translated news and could be an extra held-out test.
- **AfriMGSM** (`masakhane/afrimgsm`, configs `eng` + `yor`, splits train + test): the **question** text only. English and Yorùbá rows align by index. The script asserts that `answer_number` is the same on every row (it is). The 8 train rows start with `Question:` / `Ìbéèrè:`; this is left as it is. The answers were not used, because the English `answer` is empty in the test split.
- **AfriMMLU** (`masakhane/afrimmlu`, `eng` + `yor`, dev/validation/test): the **question** text only. The script asserts that subject and answer letter agree on every row (they do). Answer choices were not used: many are numbers or names that are the same in both languages.
- **Belebele** (`facebook/belebele`, `eng_Latn` + `yor_Latn`, test): the two files are in different orders, so they are joined on `(link, question_number)`. All 900 keys match. Two kinds of pair are kept:
  - `belebele_question`: the 900 questions (short, about 70–80 chars).
  - `belebele_passage`: each FLORES passage **once** (488 unique passages; the 900 questions share them). Passages are long: mean 476 EN / 454 YO chars, max 1,352 / 1,256. They are kept because they are full, well-formed paragraphs with tone marks (the questions mostly lack them, see below). If the developer's max sequence length is short, check that these fit, or drop `source == "belebele_passage"`.
  - The multiple-choice answers were not used.

## Cleaning
Every text cell: NFC, leading and trailing whitespace stripped, runs of whitespace collapsed to one space. Tone marks and under-dots are never changed.

Rows dropped:

| reason | rows | where |
|---|---|---|
| empty English or Yorùbá | 0 | |
| Yorùbá == English (untranslated) | 24 | MAFAND 22 (e.g. a whole untranslated article about a Pakistan march, names such as `Muhammadu Buhari`), AfriMMLU test 2 |
| exact duplicate pair | 74 | MAFAND 73, AfriMMLU test 1 |
| Belebele row with no English match | 0 | |

## Duplicates of one side (kept, the developer must handle them)
Do not let the same sentence sit in both train and test. Group by the English side (and by the Yorùbá side) when splitting.
- 36 rows (17 distinct English sentences, all MAFAND) share their English side with another row but have a different Yorùbá translation. Example: `--- The score board of Nigeria Professional football League (NPFL) last weekend.`
- 14 rows (7 distinct Yorùbá sentences; 8 MAFAND, 6 AfriMMLU) share their Yorùbá side. Most are harmless variants (`Used with permission.` vs `Used with permission`). Four are **translation errors in the source** (the Yorùbá belongs to a different English row). They were kept, because the rule is to drop only missing data:
  - AfriMMLU test: English "…from China…" has the Yorùbá for "…from India…"; English "…in the India…" has the Yorùbá for "…in the Ethiopia…".
  - MAFAND: two Jehovah's Witnesses news headlines whose Yorùbá belongs to the neighbouring headline (`Officers Torture Brother Vadim Kutsenko…` has the Yorùbá of the Aksenov headline; `U.S. Lawmakers Propose Resolution…` has the Yorùbá of `Russia Violated International Law in Detaining 18…`).
  - The developer drops these 4 rows before the split (see "How the developer uses it").

## Lengths (characters; no tokenizer used)

| category | EN mean | YO mean | EN max | YO max |
|---|---|---|---|---|
| Translation | 124 | 133 | 1,080 | 1,182 |
| Reading comprehension | 217 | 204 | 1,352 | 1,256 |
| Sciences and humanities | 96 | 93 | 429 | 409 |
| Mathematics | 237 | 239 | 615 | 607 |

Per source: MAFAND median 114 / 122, Belebele questions median 76 / 66, Belebele passages median 456 / 437, AfriMGSM test median 221 / 222, AfriMMLU test median 79 / 78. Total: 1.23 M English chars, 1.27 M Yorùbá chars. Yorùbá runs a few percent longer than English and has more words per row (26 vs 20 in MAFAND).

Longest rows (EN + YO chars): one Belebele passage (2,608), then two MAFAND sentences (2,240 and 2,206).

## Orthography (NFC and tone marks)
- All cells are NFC (asserted by the script).
- Share of Yorùbá cells with at least one tone mark (acute or grave): 99.8–100% for MAFAND, AfriMGSM, AfriMMLU and Belebele passages, but only **7.7% for Belebele questions**. Belebele questions mostly keep under-dots (ẹ, ọ, ṣ) but drop tone marks, e.g. `Gẹgẹ bi oju ewe naa, kini a o pe ni ojulowo itọni…`. Training on them teaches the model to sometimes leave tones out; scoring on them penalises a correct, fully toned output. Consider keeping them out of the test set or reporting them separately. (Done: they are not trained on and are reported as their own group, see below.)

## Licences (checked at the primary source on 2026-12-20)

| source | licence | primary source |
|---|---|---|
| MAFAND-MT | **CC BY-NC 4.0, non-commercial** | <https://github.com/masakhane-io/lafand-mt/blob/main/README.md> ("The license of the MT dataset is in CC-BY-4.0-NC"); also <https://huggingface.co/datasets/masakhane/mafand>. The repo's `LICENSE` file is GPL-3.0, but that covers the code. |
| AfriMGSM | Apache-2.0 | <https://huggingface.co/datasets/masakhane/afrimgsm> (card metadata `license: apache-2.0`) |
| AfriMMLU | Apache-2.0 | <https://huggingface.co/datasets/masakhane/afrimmlu> (card metadata `license: apache-2.0`) |
| Belebele (test set, incl. FLORES passages) | CC BY-SA 4.0 (share-alike) | <https://huggingface.co/datasets/facebook/belebele>, <https://github.com/facebookresearch/belebele#license> |
| GSM8K (F1b only) | MIT | <https://huggingface.co/datasets/openai/gsm8k> |

**Non-commercial:** MAFAND is 74% of the rows and is CC BY-NC 4.0. An adapter trained on it should be treated as non-commercial (fine for Hack4Edu; check before any commercial use). The base model, `google/gemma-3-4b-it`, is under the [Gemma Terms of Use](https://ai.google.dev/gemma/terms), which also apply to the adapter; `LICENSE_NOTE.txt` next to the adapter records both. Belebele is share-alike: a redistributed copy of this CSV must stay CC BY-SA.

## Benchmark contamination
AfriMGSM test, AfriMMLU and Belebele are public benchmarks, and the Belebele passages are FLORES-200 sentences. Once the model is trained on them, its scores on those benchmarks (and on FLORES-200) are no longer clean. Do not quote them as external benchmark results.

## Train-only Google Translate extra (F1b)
- Script: `src/fine_tuning/gt_extra.py`. Output: `data/fine_tuning/en_yo_gt_train_extra.csv`, same columns, `category = Mathematics`, `source = google_translate`.
- Input: GSM8K main **train** questions (7,473; none of them already appear in `en_yo_parallel.csv`). Translated with the Google Cloud Translation API v2, key from `GOOGLE_TRANSLATE_API_KEY`. `--limit N` (default 500) caps the cost.
- **These rows are machine-translated. Add them to the training split only, after splitting. They must never enter validation or test.**
- Not run yet: there is no API key. Checked: without the key the script stops with `GOOGLE_TRANSLATE_API_KEY is not set…`.

## How the developer uses it (F3)
- Cleaning before the split (`drop_noisy_pairs` in `src/fine_tuning/data.py`, QA round 1, QA-007). 45 rows are dropped, leaving 8,755:
  - 41 rows whose Yorùbá/English character ratio is outside 0.4 to 2.5 (the middle 98% of the data is 0.57 to 1.98). All are MAFAND. Checked by hand: most are neighbouring sentences shifted by one row (for example "The year was 1935." paired with a long Rutherford sentence, and the reverse) or loose paraphrases. About 5 are correct translations that spell out numbers in words (`Peak Attendance: 42,335`); they are dropped too, to keep the rule simple.
  - The 4 known misaligned rows listed under "Duplicates of one side" (matched by the start of their English text in `MISALIGNED_ENGLISH`).
- Split: 80 / 10 / 10, seed 42. Rows connected by a shared English or Yorùbá sentence (NFC, lowercase, whitespace collapsed) form one group, and a group never spans two splits. The split is stratified by the reporting group below, so every group is split 80/10/10 first.
- **Rule for the untoned Belebele questions (QA-001):** 832 of the 900 questions have no tone marks. They form their own group, **Reading comprehension (untoned questions)**, and after the split their train rows (720) are **dropped**. They stay in validation (90) and test (90). So the model is never trained to leave tones out, but the score on them is still reported. No style marker is added to the prompt. Removing rows from train cannot create a leak, and `assert_no_leak` also checks that no untoned row is in train.
- Result (train / validation / test): Translation 5,204 / 651 / 651, Reading comprehension (passages) 390 / 49 / 49, Reading comprehension (untoned questions) 0 / 90 / 90, Sciences and humanities 483 / 60 / 60, Mathematics 206 / 26 / 26. Total 6,283 / 876 / 876.
- The prompt says `Category: Reading comprehension` for both passages and questions. The **Reading comprehension** score is the passages only. The evaluation also reports **All (toned)**, which leaves out the untoned questions; it is the headline score, because **All** mixes two spelling styles.
- The optional Google-Translate extra is appended to train only. Any extra row whose normalised English or Yorùbá appears in validation or test is dropped. `assert_no_leak` checks both rules.
- Max length 1,024 tokens: the longest pair is 880 tokens with the Gemma 3 tokenizer (prompt, Yorùbá and `<end_of_turn>`), so no row is dropped. Yorùbá is about 1.8 characters per token, English about 4.7.

## Swahili RAG corpus
`dataset_rag_swahili.csv` (repository root), built by `notebooks/creation_dataset_rag_swahili.ipynb`. Columns as in `dataset_rag.csv`: `language` (`swa`, or `eng` for GSM8K), `source_dataset`, `search_context`, `pedagogical_answer`. All cells are NFC. It is for the tutor's search, not for training.

| source | rows | dropped | licence |
|---|---|---|---|
| AfriMGSM `swa` (train 8, test 250) | 258 | 0 | Apache-2.0 |
| AfriMMLU `swa` (dev 25, validation 83, test 500) | 608 | 0 | Apache-2.0 |
| Belebele `swh_Latn` (test) | 900 | 0 | CC BY-SA 4.0 (share-alike) |
| MAFAND-MT `en-swa` (train) | 6,552 | see below | CC BY-NC 4.0, **non-commercial** |
| GSM8K `main` (train, English) | 7,473 | 0 | MIT |
| **Total** | **15,791** | | |

MAFAND: 30,782 pairs read; 987 dropped (445 repeated, 341 untranslated, 201 with a Swahili/English length ratio outside 0.4 to 2.5, 0 empty), checked in that order; 6,552 of the remaining 29,795 sampled with seed 42.

Nothing is corrected. Known noise in the sources: typos in AfriMGSM (for example `wkenye`, and `32 + 42 + 74` for `32 + 42 = 74` in one train solution), and a few MAFAND rows with the Swahili of another sentence (4 sampled rows share their Swahili text with a different English sentence).
