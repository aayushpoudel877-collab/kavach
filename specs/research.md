# Research: Kavach v2

## Training data
- Decision: Original templates (≥15 per class, English / romanized / Devanagari), random fill-ins, plus automatic Devanagari→Roman transliteration of Devanagari templates, since people write the same message both ways. Hard negatives: real OTP deliveries, wallet receipts, bank credits. Consented community examples (`data/community.csv`) are added on retrain.
- Evaluation holds out whole templates, not just new fill-ins, so scores reflect unseen wording.
- Alternatives: UCI SMS Spam (English promo spam, wrong task); scraping (privacy).

## Transformer
- Decision: `intfloat/multilingual-e5-small` (118M params, MIT, XLM-R tokenizer covers Devanagari). Fine-tune all layers, max length 96, 3 epochs, AdamW lr 5e-5, class-weighted loss, on CPU (~10 min).
- Alternatives: xlm-roberta-base (2.4× larger, ~3× slower on CPU), MuRIL (Indic-focused, weaker on romanized + English mix), the fastText net from v1 (kept out: weaker on held-out templates).

## Link model
- Decision: registry of official domains (banks, wallets, telecoms, gov.np). Features: length, digits, hyphens, subdomain depth, TLD risk, shortener, brand token present while registered domain is not official, min Damerau-Levenshtein distance of the registered label to official labels, keyword count (kyc, verify, login, prize…). HistGradientBoostingClassifier trained on generated official vs phishing URLs.

## Ensemble
- Decision: 5-fold out-of-fold probabilities from classical + transformer, max link risk, rule score → logistic regression meta-model (stacking). Output risk is the meta-model probability.

## Attribution
- Decision: word occlusion on the transformer: drop each word, measure the drop in scam probability, batch all variants in one forward pass. Model-agnostic and readable; integrated gradients rejected (subword-level, harder to show).

## Retrieval
- Decision: KB entries split into passages (how it works / signs / steps). Dense: e5 base embeddings with `query:`/`passage:` prefixes. Sparse: TF-IDF char n-grams. Fuse with reciprocal rank fusion (k=60), boost the predicted scam type, take top 4.

## Generation
- Decision: OpenAI-compatible `/chat/completions` with `stream: true`, relayed as Server-Sent Events. Default Ollama `qwen2.5:3b` (good multilingual quality at small size). Fallback template from passages.

## Storage and abuse
- Decision: stdlib `sqlite3` in WAL mode. Reporter id = SHA-256(salt + client IP + date). Unique (indicator, reporter, day). In-memory token-bucket rate limit per IP.

## OCR
- Decision: EasyOCR with `['ne', 'en']`, lazy-loaded on first image. Tesseract rejected: needs a system binary and Nepali traineddata.
