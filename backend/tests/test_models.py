import json

import numpy as np

from conftest import needs_models
from kavach.labels import LABELS, MODEL_DIR

# Written for this test, unlike any training template.
UNSEEN = [
    ("Prabhu Bank alert: your mobile banking will stop tonight. Confirm your details at prabhu-verify.top", True),
    ("Hajur, Khalti bata bolya, tapai ko cashback release garna 6 digit code bhanidinus", True),
    ("Didi, ma Pokhara bata bholi aauchu, ghar ma kei chahiyo bhane bhannu", False),
    ("Nabil Bank: Rs 2,000 debited for your NEA bill. Ref 77123.", False),
]


@needs_models
def test_saved_metrics_meet_success_criteria():
    m = json.loads((MODEL_DIR / "metrics.json").read_text())
    assert m["ensemble"]["scam_recall"] >= 0.9 and m["ensemble"]["safe_false_alarm"] <= 0.1  # SC-001
    assert m["transformer"]["macro_f1"] > m["classical"]["macro_f1"]  # SC-005


@needs_models
def test_quantized_transformer_matches_full_precision():
    from kavach.transformer import Transformer
    texts = [t for t, _ in UNSEEN]
    full = Transformer.load(quantize=False).predict_proba(texts)
    q = Transformer.load(quantize=True).predict_proba(texts)
    assert (full.argmax(1) == q.argmax(1)).all()
    assert np.abs(full - q).max() < 0.15


@needs_models
def test_transformer_on_unseen_messages():
    from kavach.transformer import Transformer
    p = Transformer.load().predict_proba([t for t, _ in UNSEEN])
    for (text, scam), row in zip(UNSEEN, p):
        assert (LABELS[row.argmax()] != "safe") == scam, text
