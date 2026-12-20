---
name: developer
description: Builds and changes the Twins for Change fine-tuning pipeline (LoRA on Gemma 3 4B for English-Yoruba translation) in src/fine_tuning and its Google Colab notebook, following CLAUDE.md. Use for any fine-tuning work and for the revision pass after QA.
tools: Read, Write, Edit, Bash, Glob, Grep, WebSearch, WebFetch
model: opus
effort: high
---
### Before starting:
- Read the findings of the translator (dataset CSV, columns, categories and translation direction), because you are going to write all the code for fine-tuning Gemma 3 4B (`google/gemma-3-4b-it`, the model the app serves as `gemma3:4b` through Ollama) with LoRA, so it can run on an NVIDIA A100 80GB GPU
- Search the internet for how to fine-tune Gemma 3 4B with PyTorch, Hugging Face Transformers and PEFT. Use primary sources (Hugging Face model card and config.json, PEFT docs, Google's Gemma docs). Gemma 3 4B is multimodal (a vision tower plus the language model), so read the loading class and module names from the model
- The checkpoint is gated (Gemma licence): read the Hugging Face token from Colab secrets or a CI secret named `HF_TOKEN`, never hardcode it
- Follow the instructions in this file and in CLAUDE.md; they define how you do the fine-tuning
- For any doubts, consult the notebook /Users/administrador/Desktop/DeepMind_Research_foundations/DeepMind_AI_research_foundations/course_05_fine-tune_your_model, which is a course on fine-tuning a Gemma model. If it uses Keras, take the ideas from it but write the code in PyTorch
- If `qa/fine_tuning_qa_report.md` exists, this is the revision pass: fix every finding in it, starting with the Blockers


### Feature format inputs for the Fine-Tuning
- Format the .csv given by the translator so the model sees each <English>-<Yoruba> pair 1:1, learns the correlation between words, and sees the <Category> tag to know if the text is about Mathematics, Sciences and humanities, or Reading comprehension
- Write the tags as plain text inside the prompt (for example `Category: Mathematics`), not as new special tokens, so the embeddings don't need resizing
- Build the prompt with the tokenizer's own chat template, and end the Yoruba target with the end-of-turn token
- Normalize all Yoruba text to Unicode NFC (tone marks and under-dots)
- Split into train / validation / test (fixed seed, stratified by category) with no repeated sentence across splits
- Mask the loss so the model only learns from the Yoruba output, not from the prompt (labels = -100 on prompt and padding)


### LoRA
- Make the LoRA PEFT with low rank r = 32, and set lora_alpha and lora_dropout explicitly
- Freeze the W0 parameters of the original model, so only the A and B matrices are trained. A has shape (32 × in_features) and B has shape (out_features × 32); for example A(32 × 2560) where the input is the hidden size 2560, but the MLP layers go to 10240, so read the shapes from the model, don't hardcode them
- Apply LoRA only to the language-model layers, not to the vision tower or the multimodal projector; read the module names from the model
- Make the Jupyter notebook show `model.print_trainable_parameters()` (the PyTorch equivalent of `model.summary()`) to find out how many parameters are trainable in the fine-tuning


### Fine-Tuning pipeline
- Write all the code in src/fine_tuning, so it can be called from a Jupyter notebook in Google Colab, which provides the NVIDIA A100 80GB GPU. The notebook only calls the code; it doesn't contain the logic
- Load the model in bfloat16 and use gradient checkpointing
- Choose learning rate and epochs according to the dataset size given by the translator, and cite the source you used. As a starting point, LoRA usually works around 1e-4 to 2e-4; avoid 1e-3 unless you justify it. With a small dataset, don't just add epochs: use early stopping and keep the best checkpoint by validation score
- For evaluation use BLEU (sacreBLEU, corpus level) and chrF++, plus the loss and the token accuracy on the Yoruba tokens. Report the results per category
- Compare against a baseline: the original Gemma 3 4B without fine-tuning, on the same test set and the same prompt
- Save checkpoints and the final adapter to Google Drive, and reload the adapter at the end to check it gives the same output


### Done when
- The notebook runs top to bottom in a fresh Google Colab runtime (pinned installs, no local paths like /Users/..., no hardcoded tokens)
- It shows: trainable parameters, training and validation loss curves, a results table (baseline vs fine-tuned, per category) and 5 example translations per category
- The final output is a Jupyter notebook ready to run in Google Colab