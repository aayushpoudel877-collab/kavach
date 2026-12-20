"""Download everything Kavach needs to run without training:

1. the trained models (fine-tuned transformer, classical, link and ensemble models) from the
   latest GitHub release of this repository,
2. the base multilingual-e5-small model (used for retrieval) from Hugging Face,
3. the EasyOCR Nepali + English models.

  python scripts/fetch_models.py
"""
import io
import json
import os
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
REPO = os.getenv("KAVACH_REPO", "aayushpoudel877-collab/kavach")
ASSET = "kavach-models.zip"


def release_models():
    if (MODELS / "kavach-e5" / "config.json").exists():
        print("trained models already present")
        return
    api = f"https://api.github.com/repos/{REPO}/releases/latest"
    with urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "kavach-fetch"})) as r:
        assets = {a["name"]: a["browser_download_url"] for a in json.load(r)["assets"]}
    if ASSET not in assets:
        sys.exit(f"{ASSET} not found in the latest release of {REPO}; train instead: python scripts/train.py")
    print(f"downloading {assets[ASSET]}")
    with urllib.request.urlopen(assets[ASSET]) as r:
        data = r.read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():  # refuse paths that would escape models/
            if Path(name).is_absolute() or ".." in Path(name).parts:
                sys.exit(f"unsafe path in archive: {name}")
        z.extractall(MODELS)
    print("trained models ready")


def base_model():
    if (MODELS / "e5-small" / "config.json").exists():
        return
    from huggingface_hub import snapshot_download
    # local_dir avoids the symlinked cache, which fails on Windows without developer mode
    snapshot_download("intfloat/multilingual-e5-small", local_dir=MODELS / "e5-small",
                      allow_patterns=["config.json", "model.safetensors", "sentencepiece*", "tokenizer*", "special_tokens_map.json"])
    print("base e5 model ready")


def ocr_models():
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    import easyocr
    for langs in (["ne", "en"], ["en"]):
        easyocr.Reader(langs, gpu=False, model_storage_directory=str(MODELS / "easyocr"), verbose=False)
    print("OCR models ready")


if __name__ == "__main__":
    MODELS.mkdir(exist_ok=True)
    release_models()
    base_model()
    ocr_models()
