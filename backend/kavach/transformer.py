"""Fine-tuned multilingual-e5-small classifier, plus the base model as a sentence embedder for RAG."""
import math
import os
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from .labels import LABELS, MODEL_DIR

BASE = os.getenv("KAVACH_BASE_MODEL") or (
    str(MODEL_DIR / "e5-small") if (MODEL_DIR / "e5-small" / "config.json").exists() else "intfloat/multilingual-e5-small")
FINETUNED = MODEL_DIR / "kavach-e5"
MAX_LEN = 96
torch.set_num_threads(os.cpu_count() or 4)


class Transformer:
    label = "Fine-tuned multilingual transformer (e5-small)"

    def __init__(self, model=None, tok=None):
        self.model, self.tok = model, tok

    def fit(self, texts, labels, epochs=5, lr=8e-5, batch=32, seed=0, log=print):
        torch.manual_seed(seed)
        self.tok = AutoTokenizer.from_pretrained(BASE)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            BASE, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)), label2id={l: i for i, l in enumerate(LABELS)})
        y = torch.tensor([LABELS.index(l) for l in labels])
        counts = torch.bincount(y, minlength=len(LABELS)).float().clamp(min=1)
        loss_fn = nn.CrossEntropyLoss(weight=counts.sum() / (len(LABELS) * counts))
        opt = torch.optim.AdamW(self.model.parameters(), lr=lr, weight_decay=0.01)
        steps = epochs * math.ceil(len(texts) / batch)
        sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
        g = torch.Generator().manual_seed(seed)
        self.model.train()
        t0 = time.time()
        for ep in range(epochs):
            total = 0.0
            for idx in torch.randperm(len(texts), generator=g).split(batch):
                enc = self.tok([texts[i] for i in idx], truncation=True, max_length=MAX_LEN, padding=True, return_tensors="pt")
                loss = loss_fn(self.model(**enc).logits, y[idx])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                opt.step(), sched.step(), opt.zero_grad()
                total += loss.item() * len(idx)
            log(f"  transformer epoch {ep + 1}/{epochs} loss {total / len(texts):.4f} ({time.time() - t0:.0f}s)")
        self.model.eval()
        return self

    @torch.no_grad()
    def predict_proba(self, texts, batch=64) -> np.ndarray:
        texts = list(texts)
        out = []
        for i in range(0, len(texts), batch):
            enc = self.tok(texts[i:i + batch], truncation=True, max_length=MAX_LEN, padding=True, return_tensors="pt")
            out.append(torch.softmax(self.model(**enc).logits, dim=1).numpy())
        return np.concatenate(out) if out else np.zeros((0, len(LABELS)))

    def save(self, d=FINETUNED):
        # stored as fp16 (half the download); loaded back as fp32 for CPU inference
        self.model.half().save_pretrained(d)
        self.model.float()
        self.tok.save_pretrained(d)

    @classmethod
    def load(cls, d=FINETUNED, quantize=True):
        model = AutoModelForSequenceClassification.from_pretrained(d, torch_dtype=torch.float32).eval()
        if quantize:
            # int8 dynamic quantization of Linear layers: ~2x faster on CPU, accuracy checked in tests
            model = torch.ao.quantization.quantize_dynamic(model, {nn.Linear}, dtype=torch.qint8)
        return cls(model, AutoTokenizer.from_pretrained(d))


class Embedder:
    """Base e5 sentence embeddings (mean pooling, L2-normalised). e5 expects 'query: ' / 'passage: ' prefixes."""

    def __init__(self, name=BASE):
        self.tok = AutoTokenizer.from_pretrained(name)
        self.model = AutoModel.from_pretrained(name).eval()

    @torch.no_grad()
    def encode(self, texts, prefix="query: ", batch=32) -> np.ndarray:
        out = []
        for i in range(0, len(texts), batch):
            enc = self.tok([prefix + t for t in texts[i:i + batch]], truncation=True, max_length=256,
                           padding=True, return_tensors="pt")
            h = self.model(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            emb = (h * mask).sum(1) / mask.sum(1)
            out.append(torch.nn.functional.normalize(emb, dim=1).numpy())
        return np.concatenate(out)


def is_trained(d=FINETUNED) -> bool:
    return (Path(d) / "config.json").exists()
