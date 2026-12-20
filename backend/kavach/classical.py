"""TF-IDF (character + word n-grams) + logistic regression."""
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union

from .labels import LABELS, MODEL_DIR


class Classical:
    label = "TF-IDF + logistic regression"

    def __init__(self, pipe=None):
        self.pipe = pipe

    def fit(self, texts, labels):
        # char_wb n-grams cope with Devanagari, romanized spellings and typos without a tokenizer
        self.pipe = make_pipeline(
            make_union(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2),
                       TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"[^\s.,!?:;\"'()]+")),
            LogisticRegression(C=10, max_iter=3000, class_weight="balanced"),
        ).fit(texts, labels)
        return self

    def predict_proba(self, texts) -> np.ndarray:
        p = self.pipe.predict_proba(list(texts))
        out = np.zeros((len(p), len(LABELS)))
        for j, c in enumerate(self.pipe.classes_):
            out[:, LABELS.index(c)] = p[:, j]
        return out

    def save(self, d=MODEL_DIR):
        joblib.dump(self.pipe, Path(d) / "classical.joblib")

    @classmethod
    def load(cls, d=MODEL_DIR):
        return cls(joblib.load(Path(d) / "classical.joblib"))
