# Tasks: Kavach v2

## Phase 1: Setup
- [X] T001 Repo skeleton `kavach/` with backend venv and Vite frontend
- [X] T002 Add transformers, EasyOCR, python-multipart to `kavach/backend/requirements.txt`

## Phase 2: Foundational (data + models)
- [X] T003 Expand `kavach/backend/scripts/make_dataset.py`: ≥15 templates per class, transliteration augmentation in `kavach/backend/kavach/text.py` (data-model.md `Training example.template`, `Training example.label`)
- [X] T004 [P] Expand `kavach/backend/kb/entries.json` (data-model.md `Knowledge-base entry.*`)
- [X] T005 [P] Classical model `kavach/backend/kavach/classical.py`
- [X] T006 [P] Transformer fine-tune + embedder `kavach/backend/kavach/transformer.py`
- [X] T007 [P] Official-domain registry, URL features and link model `kavach/backend/kavach/urls.py`
- [X] T008 Rules with weights `kavach/backend/kavach/redflags.py`
- [X] T009 Stacking meta-model `kavach/backend/kavach/ensemble.py`
- [X] T010 `kavach/backend/scripts/train.py`: held-out-template evaluation, out-of-fold stacking, save models + `models/metrics.json`, fail on SC-001/SC-005

## Phase 3: US1 + US3 check and second opinion
- [X] T011 [US1] `kavach/backend/kavach/pipeline.py` check() with attribution
- [X] T012 [US1] `/api/check`, rate limit in `kavach/backend/kavach/app.py`

## Phase 4: US2 + US6 explanation and chat
- [X] T013 [US2] Hybrid retrieval + SSE streaming + fallback `kavach/backend/kavach/rag.py`; `/api/explain`, `/api/chat`

## Phase 5: US4 screenshots
- [X] T014 [US4] `kavach/backend/kavach/ocr.py` and `/api/check-image`

## Phase 6: US5 + US8 community
- [X] T015 [US5] `kavach/backend/kavach/db.py` reports, lookup, feedback, stats; routes in `app.py`

## Phase 7: US7 frontend
- [X] T016 [US7] i18n strings `kavach/frontend/src/i18n.js`
- [X] T017 [US7] Check page (text/image input, result, highlights, links, chat, report, feedback, read aloud) `kavach/frontend/src/`
- [X] T018 [US8] Trends page `kavach/frontend/src/Trends.jsx`
- [X] T019 [US7] PWA manifest with share target and service worker `kavach/frontend/public/`

## Phase 8: Polish
- [X] T020 pytest suite `kavach/backend/tests/`
- [X] T021 [P] `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `scripts/fetch_models.py`
- [ ] T022 [P] `README.md`, `MODEL_CARD.md`
- [ ] T023 Browser check, create public GitHub repo, push, upload model release
