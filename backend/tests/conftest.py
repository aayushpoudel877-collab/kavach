import os
import sys
import tempfile
from pathlib import Path

# set before kavach modules import: no LLM, throwaway database
os.environ["LLM_BASE_URL"] = ""
os.environ["KAVACH_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from kavach.labels import MODEL_DIR  # noqa: E402

HAVE_MODELS = all((MODEL_DIR / f).exists() for f in ("classical.joblib", "links.joblib", "ensemble.joblib", "kavach-e5/config.json"))
needs_models = pytest.mark.skipif(not HAVE_MODELS, reason="trained models missing: run scripts/train.py or scripts/fetch_models.py")


@pytest.fixture(scope="session")
def client():
    if not HAVE_MODELS:
        pytest.skip("trained models missing")
    from fastapi.testclient import TestClient
    from kavach.app import app
    with TestClient(app) as c:
        yield c
