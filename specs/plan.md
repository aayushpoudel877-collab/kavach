# Implementation Plan: Kavach — scam message checker for Nepal (v2)

**Branch**: `011-kavach-scam-checker` | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

## Summary

Kavach checks a message (typed, shared from the SMS app, or a screenshot read by OCR) with four
signals and a learned combiner:

1. **Transformer**: `intfloat/multilingual-e5-small` fine-tuned for 7-way classification (safe + 6 scam types).
2. **Classical**: TF-IDF (char 2–5 + word 1–2 grams) + logistic regression.
3. **Link model**: gradient-boosted trees on lexical URL features plus look-alike distance to a registry of official Nepali bank, wallet, telecom and government domains.
4. **Rules**: weighted red-flag patterns (OTP request, fee up front, threat, prize, guaranteed profit).

A stacking meta-model (logistic regression trained on out-of-fold predictions) turns the signals
into one calibrated risk. Occlusion attribution on the transformer marks the words that raised the
score. Hybrid retrieval (dense e5 embeddings + TF-IDF, merged with reciprocal rank fusion) picks
knowledge-base passages; a free OpenAI-compatible model (Ollama) streams the explanation and
answers follow-up questions, with a grounded template when none answers. A SQLite store keeps
community reports of numbers, links and wallet IDs, feedback votes and consented examples. A
bilingual React PWA is the front end.

## Technical Context

**Language/Version**: Python 3.11; JavaScript (React 18, Vite 6)
**Primary Dependencies**: FastAPI, PyTorch (CPU), transformers, scikit-learn, EasyOCR, httpx; React
**Storage**: SQLite (`KAVACH_DB`, default `backend/kavach.db`); model files in `backend/models/`
**Testing**: pytest (unit + API with a stub LLM), `npm run build`; CI runs tests and Docker build
**Target Platform**: Linux container (docker compose with an optional Ollama service); dev on Windows
**Project Type**: Web application
**Performance Goals**: text check < 1.5 s on CPU; screenshot < 15 s
**Constraints**: free AI only; fine-tuned model too large for git, so it ships as a GitHub Release asset and `scripts/fetch_models.py` downloads it (training from scratch also works)
**Scale/Scope**: ~4,000 training messages, ~25 KB passages, 8 endpoints, 2 pages (Check, Trends)

## Constitution Check

| Principle | Status |
|---|---|
| I. Smallest Complete Change | Bent on purpose: the user asked on 2026-12-17 for the advanced version over the minimal one. Each component maps to a user story; no speculative options. |
| II. Checked Before Shipped | pytest covers rules, URL model, ensemble metrics (SC-001, SC-005), retrieval, fallback, reports, rate limit and API. |
| III. Free AI Only | Ollama / free OpenAI-compatible endpoint, no keys; open-weights models from Hugging Face; template fallback. |
| IV. Licensed Content Only | Training messages and KB text are original. e5-small is MIT; EasyOCR Apache-2.0. |
| V. Green CI Before Merge | CI runs tests + Docker build. First push goes to `main` of a new repo. |

## Project Structure

```text
kavach/
├── backend/
│   ├── kavach/
│   │   ├── app.py          # FastAPI routes, rate limit, static page
│   │   ├── pipeline.py     # check(): signals → ensemble → attribution → RAG
│   │   ├── text.py         # normalisation, transliteration, indicator extraction
│   │   ├── redflags.py     # rules
│   │   ├── urls.py         # official-domain registry, URL features, link model
│   │   ├── classical.py    # TF-IDF + LR
│   │   ├── transformer.py  # fine-tuned e5 classifier + embedder
│   │   ├── ensemble.py     # stacking meta-model
│   │   ├── rag.py          # hybrid retrieval, LLM streaming, fallback
│   │   ├── ocr.py          # EasyOCR ne+en
│   │   └── db.py           # SQLite reports, feedback, stats
│   ├── scripts/            # make_dataset.py, train.py, fetch_models.py
│   ├── data/  kb/  models/  tests/
├── frontend/               # React PWA (Check, Trends), i18n ne/en
├── Dockerfile  docker-compose.yml  .github/workflows/ci.yml  README.md  MODEL_CARD.md
```
