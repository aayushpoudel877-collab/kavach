"""Vercel entry for kavach, cut down to fit a serverless function.

PyTorch does not fit Vercel's 500 MB limit, so the fine-tuned e5 transformer is replaced by the
TF-IDF model, knowledge-base search uses TF-IDF only, and screenshot OCR is off.
shortcut: lower scam-type accuracy than the Docker build; host the Docker image for the full models.
"""
import csv
import os
import shutil
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = Path("/tmp/app")  # only /tmp is writable: models and the reports DB live here
if not WORK.exists():
    skip = lambda d, names: [n for n in names if n in ("node_modules", ".git") or (d == str(ROOT) and n == "api")]
    shutil.copytree(ROOT, WORK, ignore=skip)
os.chdir(WORK / "backend")
sys.path.insert(0, str(WORK / "backend"))
os.environ.setdefault("KAVACH_DB", "/tmp/kavach.db")
os.environ.setdefault("KAVACH_OCR_WARMUP", "0")
os.environ.setdefault("KAVACH_TRUST_PROXY", "1")

import kavach  # noqa: E402
from kavach.classical import Classical  # noqa: E402


class Transformer:
    """Stands in for the fine-tuned transformer with the same predict_proba contract."""

    label = "TF-IDF (transformer off on Vercel)"

    def __init__(self, clf=None):
        self.clf = clf

    @classmethod
    def load(cls, *_, **__):
        return cls(Classical.load())

    def predict_proba(self, texts, batch=64):
        return self.clf.predict_proba(texts)


stub = types.ModuleType("kavach.transformer")
stub.Transformer, stub.Embedder, stub.is_trained = Transformer, lambda *_, **__: None, lambda *_: True
sys.modules["kavach.transformer"] = kavach.transformer = stub

from kavach.ensemble import Ensemble, features  # noqa: E402
from kavach.labels import MODEL_DIR  # noqa: E402
from kavach.urls import LinkModel  # noqa: E402

if not (MODEL_DIR / "classical.joblib").exists():
    # same template-held-out split as scripts/train.py, so the meta-model sees out-of-sample scores
    from scripts.train import split_templates

    MODEL_DIR.mkdir(exist_ok=True)
    rows = list(csv.DictReader((WORK / "backend/data/messages.csv").open(encoding="utf-8")))
    base, blend = split_templates(rows, 0.2, seed=11)
    links = LinkModel().fit()
    links.save()
    clf = Classical().fit([r["text"] for r in base], [r["label"] for r in base])
    p = clf.predict_proba([r["text"] for r in blend])
    Ensemble().fit(features(p, p, [r["text"] for r in blend], links), [r["label"] != "safe" for r in blend]).save()
    Classical().fit([r["text"] for r in rows], [r["label"] for r in rows]).save()

from kavach.app import STATE, app  # noqa: E402,F401
from kavach.pipeline import Kavach  # noqa: E402

STATE.setdefault("k", Kavach())  # don't rely on the platform running the ASGI lifespan
