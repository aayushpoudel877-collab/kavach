import json
import os
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import ocr, rag, redflags
from .labels import LABELS, MODEL_DIR, TYPE_NAMES
from .text import classify_query, indicators
from .urls import analyse

Lang = Literal["en", "ne"]
Verdict = Literal["likely_scam", "suspicious", "safe"]
RATE = int(os.getenv("KAVACH_RATE", "30"))  # requests per minute per client on the heavy routes
TRUST_PROXY = os.getenv("KAVACH_TRUST_PROXY") == "1"
STATE = {}


@asynccontextmanager
async def lifespan(app):
    from .pipeline import Kavach  # loads every model once
    STATE["k"] = Kavach()
    if os.getenv("KAVACH_OCR_WARMUP", "1") == "1":
        threading.Thread(target=ocr.warm_up, daemon=True).start()  # first screenshot would otherwise wait ~30 s
    yield


app = FastAPI(title="Kavach", description="Scam message checker for Nepal", lifespan=lifespan)
_hits: dict[str, deque] = defaultdict(deque)
LIMITED = {"/api/check", "/api/check-image", "/api/explain", "/api/chat", "/api/report", "/api/feedback"}


def client_id(request: Request) -> str:
    if TRUST_PROXY and (fwd := request.headers.get("x-forwarded-for")):
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.url.path in LIMITED:
        now, q = time.monotonic(), _hits[client_id(request)]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= RATE:
            return JSONResponse({"detail": "Too many checks in a minute. Wait a moment and try again."}, status_code=429,
                                headers={"Retry-After": str(int(60 - (now - q[0])) + 1)})
        q.append(now)
    return await call_next(request)


class CheckIn(BaseModel):
    text: str = Field(max_length=2000)
    lang: Lang = "en"

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Paste a message to check")
        return v.strip()


class ExplainIn(CheckIn):
    verdict: Verdict
    scam_type: Literal[tuple(LABELS)] | None = None


class Msg(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatIn(BaseModel):
    messages: list[Msg] = Field(min_length=1, max_length=20)
    context: str = Field("", max_length=2000)
    scam_type: Literal[tuple(LABELS)] | None = None
    lang: Lang = "en"


class Indicator(BaseModel):
    kind: Literal["url", "phone", "wallet"]
    value: str = Field(min_length=3, max_length=200)


class ReportIn(BaseModel):
    indicators: list[Indicator] = Field(min_length=1, max_length=10)
    scam_type: Literal[tuple(LABELS[1:])] | None = None


class FeedbackIn(BaseModel):
    predicted: Verdict
    correct: bool
    label: Literal[tuple(LABELS)] | None = None
    text: str | None = Field(None, max_length=2000)
    consent: bool = False


def sse(events):
    for e in events:
        yield f"data: {json.dumps(e, ensure_ascii=False)}\n\n"


@app.post("/api/check")
def api_check(body: CheckIn):
    return STATE["k"].check(body.text, body.lang)  # the text is not stored (FR-007)


@app.post("/api/check-image")
def api_check_image(image: UploadFile = File(...), lang: Lang = "en"):
    if not ocr.available():
        raise HTTPException(503, "This server can't read screenshots. Type or paste the message instead.")
    if image.content_type not in {"image/png", "image/jpeg", "image/webp"}:
        raise HTTPException(415, "Upload a PNG, JPEG or WebP screenshot")
    data = image.file.read(ocr.MAX_BYTES + 1)
    if len(data) > ocr.MAX_BYTES:
        raise HTTPException(413, "Screenshot is larger than 5 MB")
    try:
        text = ocr.read_text(data)
    except Exception as e:  # PIL raises several types for broken files
        raise HTTPException(422, "Could not read this image") from e
    if len(text.strip()) < 3:
        raise HTTPException(422, "No text found in the screenshot. Try a clearer one, or type the message.")
    return {**STATE["k"].check(text[:2000], lang), "ocr_text": text[:2000]}


@app.post("/api/explain")
def api_explain(body: ExplainIn):
    k = STATE["k"]
    events = rag.explain_stream(k.retriever, body.text, body.verdict, body.scam_type,
                                TYPE_NAMES.get(body.scam_type), redflags.find(body.text), body.lang)
    return StreamingResponse(sse(events), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/chat")
def api_chat(body: ChatIn):
    events = rag.chat_stream(STATE["k"].retriever, [m.model_dump() for m in body.messages], body.context, body.lang,
                            body.scam_type if body.scam_type != "safe" else None)
    return StreamingResponse(sse(events), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/report")
def api_report(body: ReportIn, request: Request):
    clean = []
    for ind in body.indicators:
        found = indicators(ind.value)
        # only real links/numbers, and never an official domain: stops people "reporting" the bank itself
        if found and not (found[0]["kind"] == "url" and analyse(found[0]["value"])["official"]):
            clean.append({"kind": found[0]["kind"], "value": found[0]["value"]})
    if not clean:
        raise HTTPException(422, "Nothing to report: no scam link or number found")
    return {"saved": STATE["k"].store.report(clean, body.scam_type, client_id(request))}


@app.get("/api/lookup")
def api_lookup(q: str):
    ind = classify_query(q[:300])
    if not ind:
        raise HTTPException(422, "Enter a phone number, wallet ID or link")
    k = STATE["k"]
    out = {**ind, **k.store.lookup(ind["value"])}
    if ind["kind"] == "url":
        out.update(k.links.score(ind["value"]))
    return out


@app.post("/api/feedback")
def api_feedback(body: FeedbackIn):
    text = body.text if body.consent and body.label else None  # text kept only with consent and a label
    STATE["k"].store.feedback(body.predicted, body.correct, body.label, text)
    return {"ok": True}


@app.get("/api/stats")
def api_stats():
    metrics = MODEL_DIR / "metrics.json"
    return {**STATE["k"].store.stats(), "model": json.loads(metrics.read_text()) if metrics.exists() else None}


@app.get("/api/health")
def health():
    return {"ok": "k" in STATE, "llm": rag.LLM_MODEL if rag.LLM_BASE_URL else None, "screenshots": ocr.available()}


EXAMPLES = [
    "Tapai ko eSewa account block hudai cha. KYC update garna yo link ma click garnus esewa-kyc-update.com",
    "बधाई छ! तपाईंको NTC नम्बरले रु १० लाख को पुरस्कार जित्यो। दाबी गर्न gift-ntc.online मा जानुहोस्",
    "Mama, ma Suman, yo mero naya number. Hospital ma chu, Rs 20,000 eSewa ma pathaidinu na 9812345678",
    "Your Khalti OTP is 482913. Do not share this code with anyone.",
    "Mummy, ma Pokhara pugey, sanchai chu. Beluka phone garchu",
]


@app.get("/api/examples")
def examples():
    return EXAMPLES


DIST = Path(os.getenv("KAVACH_STATIC", Path(__file__).resolve().parents[2] / "frontend" / "dist"))
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="page")
