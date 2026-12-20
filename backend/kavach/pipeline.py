"""check(): run every signal on one message and build the response (contracts/api.md `Check`)."""
import re

import numpy as np

from . import ensemble, rag, redflags
from .classical import Classical
from .db import Store
from .labels import LABELS, TYPE_NAMES
from .text import indicators
from .transformer import Embedder, Transformer
from .urls import LinkModel

LIKELY, SUSPICIOUS = 0.7, 0.4
MAX_OCCLUDE = 80  # words; longer messages skip attribution to keep checks fast


class Kavach:
    def __init__(self, store: Store | None = None, quantize=True):
        self.classical = Classical.load()
        self.transformer = Transformer.load(quantize=quantize)
        self.links = LinkModel.load()
        self.ensemble = ensemble.Ensemble.load()
        self.retriever = rag.Retriever(Embedder())
        self.store = store or Store()

    @staticmethod
    def attribution(p_full: np.ndarray, p_without: np.ndarray, words) -> list[dict]:
        """Occlusion in log-odds space: a confident model barely moves in probability when one word goes,
        but the drop in log-odds still ranks the words. Weights are relative to the strongest word."""
        logit = lambda p: np.log(np.clip(1 - p[..., 0], 1e-6, 1) / np.clip(p[..., 0], 1e-6, 1))  # noqa: E731
        drops = logit(p_full) - logit(p_without)
        top = drops.max(initial=0)
        if top < 0.05:
            return []
        out = [{"word": m.group(0), "start": m.start(), "end": m.end(), "weight": round(float(d / top), 3)}
               for m, d in zip(words, drops) if d / top >= 0.15]
        return sorted(out, key=lambda a: -a["weight"])[:8]

    def check(self, text: str, lang: str = "en") -> dict:
        flags = redflags.find(text)
        words = list(re.finditer(r"\S+", text))
        # one batched forward pass: the message, then the message with each word removed (occlusion)
        variants = [text] + ([text[:m.start()] + text[m.end():] for m in words] if len(words) <= MAX_OCCLUDE else [])
        pt_all = self.transformer.predict_proba(variants)
        pt, pc = pt_all[:1], self.classical.predict_proba([text])
        X = ensemble.features(pt, pc, [text], self.links)
        risk = float(self.ensemble.predict(X)[0])

        inds = indicators(text)
        counts = self.store.counts([i["value"] for i in inds])
        for i in inds:
            i["reports"] = counts.get(i["value"], 0)
            if i["kind"] == "url":
                s = self.links.score(i["value"])
                i.update(risk=s["risk"], imitates=s["imitates"], reasons=s["reasons"], codes=s["codes"])
        reported = any(i["reports"] >= 3 for i in inds)
        strong = any(f["strong"] for f in flags)
        verdict = ("likely_scam" if risk >= LIKELY or (reported and risk >= SUSPICIOUS)
                   else "suspicious" if risk >= SUSPICIOUS or strong or reported else "safe")
        scam_type = LABELS[1 + int((pt[0] + pc[0])[1:].argmax())] if verdict != "safe" else None
        type_name = TYPE_NAMES.get(scam_type)

        hits = self.retriever.search(text, scam_type, safe=verdict == "safe")
        entries = self.retriever.entries(hits)
        self.store.count_check(verdict)
        return {
            "verdict": verdict, "risk": round(risk, 3), "scam_type": scam_type, "scam_type_label": type_name,
            "signals": [
                {"name": "transformer", "label": self.transformer.label, "risk": round(float(1 - pt[0, 0]), 3),
                 "type": LABELS[1 + int(pt[0, 1:].argmax())]},
                {"name": "classical", "label": self.classical.label, "risk": round(float(1 - pc[0, 0]), 3),
                 "type": LABELS[1 + int(pc[0, 1:].argmax())]},
                {"name": "links", "label": self.links.label, "risk": round(float(X[0, 2]), 3)},
                {"name": "rules", "label": "Red-flag rules", "risk": round(float(X[0, 3]), 3)},
            ],
            "red_flags": flags,
            "attribution": self.attribution(pt_all[0], pt_all[1:], words) if len(variants) > 1 else [],
            "indicators": inds,
            "explanation": rag.template_explanation(verdict, scam_type, flags, entries, lang),
            "next_steps": rag.next_steps(entries, lang),
            "sources": rag.sources(entries),
            "generated_by": "template",
        }
