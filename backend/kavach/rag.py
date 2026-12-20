"""Hybrid retrieval over the knowledge base, and grounded generation with a free LLM.

Retrieval: each KB entry is split into passages (how it works / warning signs / what to do).
Dense ranks (multilingual e5 embeddings) and sparse ranks (TF-IDF character n-grams) are merged with
reciprocal rank fusion, then the predicted scam type gets a boost.

Generation: any OpenAI-compatible server that needs no key (Ollama by default) streams the answer.
When none answers, a template built from the retrieved passages is returned instead.
"""
import json
import os
from pathlib import Path

import httpx
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .labels import TYPE_NAMES, TYPE_NAMES_NE
from .redflags import REASONS_NE

KB_DIR = Path(__file__).resolve().parents[1] / "kb"
KB = json.loads((KB_DIR / "entries.json").read_text(encoding="utf-8"))
KB_NE = json.loads((KB_DIR / "entries.ne.json").read_text(encoding="utf-8")) if (KB_DIR / "entries.ne.json").exists() else {}
BY_ID = {e["id"]: e for e in KB}

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")  # empty string = template only
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:3b")
RRF_K = 60


def passages() -> list[dict]:
    out = []
    for e in KB:
        out.append({"id": f"{e['id']}#how", "entry": e["id"], "text": f"{e['title']}. {e['how_it_works']} Example: {e['example']}"})
        out.append({"id": f"{e['id']}#signs", "entry": e["id"], "text": f"{e['title']}. Warning signs: " + "; ".join(e["warning_signs"])})
        out.append({"id": f"{e['id']}#steps", "entry": e["id"], "text": f"{e['title']}. What to do: " + " ".join(e["what_to_do"])})
    return out


class Retriever:
    def __init__(self, embedder=None):
        self.passages = passages()
        texts = [p["text"] for p in self.passages]
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True).fit(texts)
        self.sparse = self.vec.transform(texts)
        self.embedder = embedder
        self.dense = embedder.encode(texts, prefix="passage: ") if embedder else None

    def search(self, query: str, scam_type: str | None = None, safe: bool = False, k: int = 4) -> list[dict]:
        """scam_type boosts that type's entries; safe=True (a safe verdict) leads with the safe-signs entry."""
        rankings = [cosine_similarity(self.vec.transform([query]), self.sparse)[0]]
        if self.embedder is not None:
            rankings.append(self.dense @ self.embedder.encode([query], prefix="query: ")[0])
        fused = np.zeros(len(self.passages))
        for scores in rankings:
            for rank, i in enumerate(np.argsort(-scores)):
                fused[i] += 1 / (RRF_K + rank + 1)
        for i, p in enumerate(self.passages):
            etype = BY_ID[p["entry"]]["type"]
            if scam_type and etype == scam_type:
                fused[i] += 2 / RRF_K  # worth roughly a top-1 rank in one retriever
            elif safe and etype == "safe":
                fused[i] += 2 / RRF_K
            elif safe and etype != "general":
                fused[i] -= 1 / RRF_K  # a safe verdict should not lead with scam write-ups
            elif not safe and etype == "safe":
                fused[i] -= 2 / RRF_K  # someone asking for help needs scam guidance, not "it is likely fine"
        top = np.argsort(-fused)[:k]
        return [{**self.passages[i], "score": round(float(fused[i]), 4)} for i in top]

    def entries(self, hits) -> list[dict]:
        return [BY_ID[e] for e in dict.fromkeys(h["entry"] for h in hits)]


def localise(entry: dict, lang: str) -> dict:
    ne = KB_NE.get(entry["id"]) if lang == "ne" else None
    return {**entry, **ne} if ne else entry


def sources(entries) -> list[dict]:
    return [{"id": e["id"], "title": e["title"], "source": e["source"]} for e in entries]


def next_steps(entries, lang="en", n=5) -> list[str]:
    return list(dict.fromkeys(s for e in entries for s in localise(e, lang)["what_to_do"]))[:n]


TEMPLATE = {
    "en": {"safe": "Kavach found no strong signs of a scam in this message. {how} If it later asks for money, a code or a click, check again.",
              "likely_scam": "This looks like a scam: {type}. {how}", "suspicious": "This could be a scam: {type}. {how}",
           "flags": " Red flags here: {flags}."},
    "ne": {"safe": "यो सन्देशमा ठगीका बलिया संकेत भेटिएनन्। {how} पछि पैसा, कोड वा लिंक माग्यो भने फेरि जाँच्नुहोस्।",
           "likely_scam": "यो ठगी जस्तो देखिन्छ: {type}। {how}", "suspicious": "यो ठगी हुन सक्छ: {type}। {how}",
           "flags": " यहाँका खतराका संकेत: {flags}।"},
}


def template_explanation(verdict, scam_type, flags, entries, lang="en"):
    t = TEMPLATE.get(lang, TEMPLATE["en"])
    names = TYPE_NAMES_NE if lang == "ne" else TYPE_NAMES
    how = localise(entries[0], lang)["how_it_works"] if entries else ""
    text = t[verdict].format(type=names.get(scam_type, ""), how=how)
    reason = (lambda f: REASONS_NE.get(f["rule"], f["reason"])) if lang == "ne" else (lambda f: f["reason"].split(".")[0].lower())
    reasons = ("; " if lang == "en" else ", ").join(dict.fromkeys(reason(f) for f in flags[:4]))
    return text + (t["flags"].format(flags=reasons) if verdict != "safe" and reasons else "")


def stream_llm(messages: list[dict]):
    """Yield text deltas from an OpenAI-compatible streaming endpoint. Raises on connection errors."""
    if not LLM_BASE_URL:
        raise httpx.ConnectError("LLM disabled")
    body = {"model": LLM_MODEL, "temperature": 0.2, "stream": True, "messages": messages}
    with httpx.stream("POST", f"{LLM_BASE_URL}/chat/completions", json=body,
                      timeout=httpx.Timeout(30, connect=3)) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                return
            delta = json.loads(data)["choices"][0].get("delta", {}).get("content")
            if delta:
                yield delta


def _context(hits) -> str:
    return "\n".join(f"[{h['id']}] {h['text']}" for h in hits)


LANG_RULE = {"en": "Answer in simple English.", "ne": "Answer in simple Nepali, written in Devanagari script."}


def _with_fallback(messages, fallback: str, srcs: list[dict]):
    """Stream LLM deltas as events; if the model is unreachable before the first token, send the fallback."""
    sent = False
    try:
        for d in stream_llm(messages):
            sent = True
            yield {"delta": d}
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        if sent:
            yield {"delta": " …"}  # cut off mid-answer; keep what was shown
    if not sent:
        yield {"delta": fallback}
    yield {"done": True, "generated_by": "llm" if sent else "template", "sources": srcs}


def explain_stream(retriever, text, verdict, scam_type, type_name, flags, lang="en"):
    hits = retriever.search(text, scam_type if verdict != "safe" else None, safe=verdict == "safe")
    entries = retriever.entries(hits)
    prompt = (f"A person in Nepal received this message:\n\"\"\"{text}\"\"\"\n\n"
              f"Kavach's models say: {verdict.replace('_', ' ')}" + (f", type: {type_name}" if type_name else "") + ".\n"
              f"Red flags found: {', '.join(f['phrase'] for f in flags) or 'none'}.\n\n"
              f"Notes you may use (do not invent facts beyond them):\n{_context(hits)}\n\n"
              "In 3 or 4 short sentences, explain to an elderly person why this message is or is not dangerous "
              f"and how this kind of trick works. No lists, no greeting. {LANG_RULE.get(lang, LANG_RULE['en'])}")
    fallback = template_explanation(verdict, scam_type, flags, entries, lang)
    yield from _with_fallback([{"role": "user", "content": prompt}], fallback, sources(entries))


def chat_stream(retriever, messages, context="", lang="en", scam_type=None):
    question = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    hits = retriever.search(f"{question} {context}"[:1500], scam_type)
    entries = retriever.entries(hits)
    system = ("You are Kavach, a calm helper for people in Nepal who think they got a scam message. "
              "Answer only from the notes below; if they do not cover the question, say so and suggest calling "
              "the bank or the Nepal Police Cyber Bureau. Never ask for or repeat OTPs, PINs or passwords. "
              f"Keep answers under 120 words. {LANG_RULE.get(lang, LANG_RULE['en'])}\n\n"
              + (f"The message they received:\n\"\"\"{context}\"\"\"\n\n" if context else "")
              + f"Notes:\n{_context(hits)}")
    head = {"en": "Here is what the guidance says:", "ne": "निर्देशन अनुसार:"}.get(lang, "Here is what the guidance says:")
    fallback = head + "\n" + "\n".join(f"• {s}" for s in next_steps(entries, lang, 4))
    yield from _with_fallback([{"role": "system", "content": system}, *messages[-8:]], fallback, sources(entries))
