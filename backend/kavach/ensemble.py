"""Stacking meta-model: combines the four signals into one calibrated scam probability."""
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression

from . import redflags
from .labels import MODEL_DIR
from .text import indicators

FEATURES = ["transformer", "classical", "links", "rules", "has_link", "strong_flags"]


def link_risk(text: str, links) -> tuple[float, int]:
    urls = [i["value"] for i in indicators(text) if i["kind"] == "url"]
    return (max((links.score(u)["risk"] for u in urls), default=0.0), len(urls))


def features(p_transformer: np.ndarray, p_classical: np.ndarray, texts, links) -> np.ndarray:
    rows = []
    for pt, pc, text in zip(p_transformer, p_classical, texts):
        flags = redflags.find(text)
        lr, n_links = link_risk(text, links)
        rows.append([1 - pt[0], 1 - pc[0], lr, redflags.score(flags), int(n_links > 0),
                     sum(f["strong"] for f in flags)])
    return np.array(rows, dtype=float)


def _logit(x):
    x = np.clip(x, 1e-4, 1 - 1e-4)
    return np.log(x / (1 - x))


class Ensemble:
    label = "Stacked ensemble (logistic regression over the four signals)"

    def __init__(self, clf=None):
        self.clf = clf

    @staticmethod
    def _prep(X):
        X = X.copy()
        X[:, :4] = _logit(X[:, :4])  # probabilities combine linearly in log-odds space
        return X

    def fit(self, X, is_scam):
        self.clf = LogisticRegression(C=1.0, max_iter=1000).fit(self._prep(X), is_scam)
        return self

    def predict(self, X) -> np.ndarray:
        return self.clf.predict_proba(self._prep(X))[:, 1]

    def weights(self) -> dict:
        return dict(zip(FEATURES, self.clf.coef_[0].round(3).tolist()))

    def save(self, d=MODEL_DIR):
        joblib.dump(self.clf, Path(d) / "ensemble.joblib")

    @classmethod
    def load(cls, d=MODEL_DIR):
        return cls(joblib.load(Path(d) / "ensemble.joblib"))
