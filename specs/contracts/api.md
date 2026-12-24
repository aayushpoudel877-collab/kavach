# API contract (v2)

## `POST /api/check`
Request `{ "text": "1–2000 chars" }` → `Check` (below). 422 on empty / too long. 429 when rate-limited.

## `POST /api/check-image`
multipart `image` (PNG/JPEG/WebP ≤ 5 MB) → `Check` plus `"ocr_text"`. 415 wrong type, 413 too big, 422 no text found.

## `Check`
```json
{
  "verdict": "likely_scam | suspicious | safe",
  "risk": 0.94,
  "scam_type": "wallet_kyc", "scam_type_label": "Fake wallet / bank KYC",
  "signals": [
    {"name": "transformer", "label": "Fine-tuned multilingual transformer", "risk": 0.97, "type": "wallet_kyc"},
    {"name": "classical", "label": "TF-IDF + logistic regression", "risk": 0.9, "type": "wallet_kyc"},
    {"name": "links", "label": "Link risk model", "risk": 0.99},
    {"name": "rules", "label": "Red-flag rules", "risk": 0.8}
  ],
  "red_flags": [{"phrase": "...", "start": 0, "end": 5, "reason": "...", "strong": true}],
  "attribution": [{"word": "KYC", "start": 30, "end": 33, "weight": 0.41}],
  "indicators": [{"kind": "url|phone|wallet", "value": "esewa-kyc-update.com", "reports": 3,
                   "risk": 0.99, "imitates": "esewa.com.np", "reasons": ["..."]}],
  "explanation": "string", "next_steps": ["string"],
  "sources": [{"id": "wallet-kyc#how", "title": "...", "source": "..."}],
  "generated_by": "template"
}
```
The explanation in `Check` is always the template; the page streams the LLM version from `/api/explain`.

## `POST /api/explain` (SSE)
`{ "text": "...", "verdict": "...", "scam_type": "..." }` → `text/event-stream` of `data: {"delta": "..."}` and a final `data: {"done": true, "generated_by": "llm|template", "sources": [...]}`.

## `POST /api/chat` (SSE)
`{ "messages": [{"role": "user|assistant", "content": "..."}], "context": "original message (optional)" }` → same stream format.

## `POST /api/report`
`{ "indicators": [{"kind": "...", "value": "..."}], "scam_type": "..." }` → `{ "saved": 2 }`.

## `GET /api/lookup?q=9812345678` → `{ "kind": "phone", "value": "9812345678", "reports": 4, "types": {"lottery_prize": 4} }`

## `POST /api/feedback`
`{ "text": "...", "predicted": "...", "correct": true, "label": "...", "consent": false }` → `{ "ok": true }`. Text saved only when `consent` is true.

## `GET /api/stats` → `{ "by_type": {...}, "last_30_days": [{"day": "...", "count": 3}], "top": [{"kind": "url", "value": "esewa-kyc…", "reports": 9}], "model": {metrics} }`

## `GET /api/health` → `{ "ok": true, "llm": "..." | null, "screenshots": true }`, `GET /api/examples`
The page offers screenshots only when `screenshots` is true. Without OCR on the server, `POST /api/check-image` answers 503.
