"""Train every model, evaluate on templates no model has seen, and save.

Splits are by template, not by message, so test messages use wording the models never saw:
  test  (20% of templates per label)  -> final numbers only
  base  (80% of the rest)              -> fits the transformer and classical model
  blend (20% of the rest)              -> fits the stacking meta-model on out-of-sample predictions
Then the transformer and classical model are refit on all data and saved; the meta-model is kept.
Exits non-zero if SC-001 (recall >= 90%, false alarm <= 10%) or SC-005 (transformer beats classical
on macro-F1) fails.

  python scripts/train.py            # full run (~10 min on a 16-core CPU)
  python scripts/train.py --epochs 1 # quick run
"""
import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kavach.classical import Classical  # noqa: E402
from kavach.ensemble import Ensemble, features  # noqa: E402
from kavach.labels import LABELS, MODEL_DIR  # noqa: E402
from kavach.transformer import Transformer  # noqa: E402
from kavach.urls import LinkModel  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data" / "messages.csv"
LIKELY, SUSPICIOUS = 0.7, 0.4


def split_templates(rows, frac, seed):
    rng = random.Random(seed)
    held = set()
    for label in LABELS:
        temps = sorted({r["template"] for r in rows if r["label"] == label and r["template"] != "community"})
        rng.shuffle(temps)
        held |= set(temps[:max(1, round(len(temps) * frac))])
    return [r for r in rows if r["template"] not in held], [r for r in rows if r["template"] in held]


def scam_metrics(risk, labels):
    is_scam = np.array([l != "safe" for l in labels])
    return {"scam_recall": float((risk[is_scam] >= SUSPICIOUS).mean()),
            "safe_false_alarm": float((risk[~is_scam] >= LIKELY).mean()),
            "auc": float(roc_auc_score(is_scam, risk))}


def label_metrics(proba, labels):
    pred = [LABELS[i] for i in proba.argmax(1)]
    return {"macro_f1": float(f1_score(labels, pred, labels=LABELS, average="macro", zero_division=0)),
            "accuracy": float(np.mean([p == l for p, l in zip(pred, labels)]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=5)
    args = ap.parse_args()
    t0 = time.time()
    rows = list(csv.DictReader(DATA.open(encoding="utf-8")))
    dev, test = split_templates(rows, 0.2, seed=7)
    base, blend = split_templates(dev, 0.2, seed=11)
    col = lambda rs, k: [r[k] for r in rs]  # noqa: E731
    print(f"{len(rows)} messages: base {len(base)}, blend {len(blend)}, test {len(test)} (unseen templates)")
    MODEL_DIR.mkdir(exist_ok=True)

    links = LinkModel().fit()
    links.save()

    clf = Classical().fit(col(base, "text"), col(base, "label"))
    tr = Transformer().fit(col(base, "text"), col(base, "label"), epochs=args.epochs)
    probs = {name: {"classical": clf.predict_proba(col(s, "text")), "transformer": tr.predict_proba(col(s, "text"))}
             for name, s in (("blend", blend), ("test", test))}

    X_blend = features(probs["blend"]["transformer"], probs["blend"]["classical"], col(blend, "text"), links)
    X_test = features(probs["test"]["transformer"], probs["test"]["classical"], col(test, "text"), links)
    ens = Ensemble().fit(X_blend, [l != "safe" for l in col(blend, "label")])
    ens.save()

    y = col(test, "label")
    metrics = {}
    for name in ("classical", "transformer"):
        p = probs["test"][name]
        metrics[name] = {**scam_metrics(1 - p[:, 0], y), **label_metrics(p, y)}
    metrics["rules"] = scam_metrics(X_test[:, 3], y)
    metrics["ensemble"] = scam_metrics(ens.predict(X_test), y)
    metrics["ensemble_weights"] = ens.weights()
    metrics["transformer_confusion"] = {"labels": LABELS, "matrix": confusion_matrix(
        y, [LABELS[i] for i in probs["test"]["transformer"].argmax(1)], labels=LABELS).tolist()}
    metrics["data"] = {"messages": len(rows), "test_messages": len(test),
                       "templates": len({r["template"] for r in rows})}
    for name in ("classical", "transformer", "rules", "ensemble"):
        m = metrics[name]
        extra = f"  macro-F1 {m['macro_f1']:.3f}" if "macro_f1" in m else ""
        print(f"{name:12s} recall {m['scam_recall']:.1%}  false alarm {m['safe_false_alarm']:.1%}  AUC {m['auc']:.3f}{extra}")
    print("ensemble weights", metrics["ensemble_weights"])

    print("refitting classical + transformer on all data")
    Classical().fit(col(rows, "text"), col(rows, "label")).save()
    Transformer().fit(col(rows, "text"), col(rows, "label"), epochs=args.epochs).save()
    (MODEL_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"saved to {MODEL_DIR} in {time.time() - t0:.0f}s")

    e, c, t = metrics["ensemble"], metrics["classical"], metrics["transformer"]
    if e["scam_recall"] < 0.9 or e["safe_false_alarm"] > 0.1:
        sys.exit("SC-001 failed: ensemble needs recall >= 90% and false alarm <= 10%")
    if t["macro_f1"] <= c["macro_f1"]:
        sys.exit("SC-005 failed: transformer does not beat classical on macro-F1")


if __name__ == "__main__":
    main()
