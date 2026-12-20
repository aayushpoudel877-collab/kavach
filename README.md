# Kavach (कवच): is this message a scam?

Kavach checks a suspicious SMS, Viber or Facebook message, or a screenshot of one, and tells you in Nepali or English whether it is a scam, which kind, which words gave it away, and what to do next.

![Kavach checking a fake eSewa KYC message](docs/check.png)

## Why

People in Nepal get scam messages every day: fake eSewa and Khalti KYC updates, NTC and Ncell "lucky draws", foreign-job offers that need an advance, someone with a "new number" who needs money right now. They arrive in Nepali, in English, and most often in Neplish (romanized Nepali mixed with English).

Phone spam filters are trained on English and do not explain anything. The people who lose the most, often parents and grandparents, get a message they cannot judge and nobody to ask. Kavach is built for them: paste or share the message, get a clear answer in Nepali, have it read aloud, and see the steps to take.

## What it does

- **Verdict in seconds**: Likely scam / Be careful / Looks safe, with a risk score and the scam type (7 types).
- **Screenshots**: upload or paste an image; OCR reads Nepali and English text, including links.
- **Shows its reasons**: highlights the warning-sign phrases, underlines the words the AI model reacted to, and shows each of the four checks behind the verdict.
- **Checks every link**: flags look-alikes of official Nepali bank, wallet, telecom and government sites (`esewa-kyc-update.com`, `eswea.com`, `khalti.com.np-secure.live`).
- **Explains and answers questions**: a local LLM writes the explanation from a curated knowledge base and answers follow-ups like "Maile OTP diye, aba ke garne?". With no LLM running, Kavach answers from the knowledge base directly.
- **Community reports**: report a scam's numbers and links in one tap; the next person who gets a message from that number sees how many people reported it. Look up any number or link on the Trends page.
- **Made for elderly users**: full Nepali interface, large text, read-aloud, and installable on Android so a message can be shared straight from the SMS app into Kavach.
- **Learns from use**: people can mark a verdict wrong and, only if they tick consent, share the message as a training example.
- **Private by default**: checked messages are never stored. Reporters are kept only as a salted hash.

## How it works

```mermaid
flowchart LR
    A[Message or screenshot] --> OCR[EasyOCR ne+en<br/>+ link repair]
    OCR --> T
    A --> T[Text]
    T --> M1[Fine-tuned multilingual<br/>transformer e5-small]
    T --> M2[TF-IDF + logistic<br/>regression]
    T --> M3[Link model<br/>gradient boosting]
    T --> M4[Red-flag rules]
    M1 & M2 & M3 & M4 --> E[Stacking meta-model]
    E --> V[Verdict + scam type]
    M1 --> X[Occlusion attribution]
    V --> R[Hybrid retrieval<br/>dense e5 + TF-IDF, RRF]
    R --> L[Local LLM via Ollama<br/>or template fallback]
    V --> DB[(SQLite: community reports)]
```

| Part | What | Why this choice |
|---|---|---|
| Deep learning | `intfloat/multilingual-e5-small` (118M params) fine-tuned for 8 classes, run with int8 dynamic quantization on CPU | Its tokenizer covers Devanagari, romanized Nepali and English in one model |
| Classical ML | TF-IDF on character 2–5-grams + word 1–2-grams, logistic regression | Character n-grams handle spelling variants ("garnus", "garnuhos") and typos; a strong, fast baseline |
| Link model | Gradient-boosted trees on URL features: official-domain registry, brand name in a non-official domain, Damerau–Levenshtein distance to official names, homoglyphs, risky endings, shorteners | Most Nepali scams hinge on one fake link |
| Ensemble | Logistic-regression stacking over the four signals in log-odds space, fit on out-of-sample predictions | Learns how much to trust each signal instead of a hand-set average |
| Explainability | Word occlusion on the transformer, measured in log-odds | Still ranks words when the model is 99% sure |
| RAG | Knowledge base of 14 scam patterns (English + Nepali), split into passages; dense e5 embeddings + TF-IDF, merged by reciprocal rank fusion, boosted by predicted type | Works across scripts; the advice comes from vetted text, not the LLM's memory |
| Generation | Any OpenAI-compatible server with no key (Ollama `qwen2.5:3b` by default), streamed over Server-Sent Events | Free and local; next steps always come from the knowledge base |
| OCR | EasyOCR (CRAFT + CRNN), Devanagari pass plus an English pass on Latin text to recover `.` and `-` in links | The Devanagari recogniser drops punctuation, which breaks links |
| Backend | FastAPI, SQLite (WAL), per-client rate limiting | |
| Frontend | React + Vite PWA with a Web Share Target, Nepali/English, speech synthesis | |

## Results

Measured on 731 test messages written from templates the models never saw in training (whole templates are held out, not just new fill-ins).

| Check | Scams caught | Safe messages wrongly flagged "likely scam" | AUC | Scam-type macro-F1 |
|---|---|---|---|---|
| **Kavach (combined)** | 100.0% | 0.0% | 1.000 | – |
| Fine-tuned transformer | 100.0% | 0.0% | 1.000 | 0.84 |
| TF-IDF + logistic regression | 100.0% | 0.0% | 0.993 | 0.51 |
| Red-flag rules | 83.3% | 0.0% | 0.972 | – |

**Read these numbers with care.** No public labelled set of Nepali scam messages exists, so the training data is generated from 190 original templates (see [`backend/scripts/make_dataset.py`](backend/scripts/make_dataset.py)). Scam vs. safe on unseen templates is nearly solved because generated scams are cleaner than real ones. Telling the scam *type* apart on wording the model has never seen is the harder task, and there the transformer clearly beats the classical model. Expect lower accuracy on real messages. The consent-based feedback loop exists to close that gap. See [MODEL_CARD.md](MODEL_CARD.md).

## Run it

### With Docker

```bash
docker compose up --build            # http://localhost:8000
docker compose --profile llm up -d   # also start Ollama for written explanations and chat
docker compose exec ollama ollama pull qwen2.5:3b
```

The image downloads the trained models from this repository's latest release.

### Locally

Python 3.11 and Node 20+.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
python scripts/fetch_models.py        # or train your own, below
cd ../frontend && npm ci && npm run build && cd ../backend
uvicorn kavach.app:app --port 8000    # http://localhost:8000
```

For written explanations and chat, install [Ollama](https://ollama.com) and run `ollama pull qwen2.5:3b`. Any other OpenAI-compatible server works:

| Variable | Default | |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:11434/v1` | empty = knowledge-base answers only |
| `LLM_MODEL` | `qwen2.5:3b` | |
| `KAVACH_DB` | `backend/kavach.db` | SQLite file for reports and feedback |
| `KAVACH_RATE` | `30` | requests per minute per client on heavy routes |
| `KAVACH_TRUST_PROXY` | unset | `1` to read the client address from `X-Forwarded-For` |

Frontend development with hot reload: `npm run dev` in `frontend/` (proxies `/api` to port 8000).

### Train it yourself

```bash
cd backend
python scripts/make_dataset.py   # writes data/messages.csv
python scripts/train.py          # about 45 minutes on a 16-core CPU, no GPU needed
python -m pytest -q
```

`train.py` fails if the ensemble misses 90% recall / 10% false alarms or the transformer stops beating the classical model. To add community examples: `python -m kavach.db export`, then rerun both scripts.

## API

| Route | |
|---|---|
| `POST /api/check` | `{text, lang}` → verdict, risk, type, signals, red flags, attribution, links, steps, sources |
| `POST /api/check-image` | multipart `image` → the same, plus `ocr_text` |
| `POST /api/explain` | SSE stream of the written explanation |
| `POST /api/chat` | SSE stream answering follow-up questions |
| `POST /api/report` | report links, numbers and wallet IDs (official domains are refused) |
| `GET /api/lookup?q=` | reports and link risk for one number or link |
| `POST /api/feedback` | was the verdict right; message text kept only with consent |
| `GET /api/stats` | community trends and model metrics |

Full contract: [`specs/contracts/api.md`](specs/contracts/api.md).

## Project layout

```
backend/kavach/     app.py (API) · pipeline.py · transformer.py · classical.py · urls.py
                    ensemble.py · redflags.py · rag.py · ocr.py · db.py · text.py
backend/scripts/    make_dataset.py · train.py · fetch_models.py
backend/kb/         entries.json (English) · entries.ne.json (Nepali)
backend/tests/      pytest suite, including an OCR fixture screenshot
frontend/src/       App · Check · Result · Chat · Trends · i18n
specs/              specification, plan, research notes and API contract
```

## Limits

- Advice, not a guarantee. When money is involved, call the bank or wallet on its official number; in an emergency call Nepal Police on 100.
- Training data is generated, so real-world accuracy is lower than the table above.
- The official-domain list covers the most-copied brands only; an unknown legitimate site gets a cautious score.
- Community reports can be abused. Reports are limited to one per item per person per day, and official domains cannot be reported, but there is no moderation queue yet.

## License

MIT. The knowledge base paraphrases public guidance from Nepal Police, Nepal Rastra Bank and the Department of Foreign Employment; it is not official advice from those bodies.
