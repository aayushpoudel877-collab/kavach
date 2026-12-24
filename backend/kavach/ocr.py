"""Read Nepali and English text from a screenshot with EasyOCR (CRAFT detector + CRNN recognisers).

The Devanagari recogniser reads Nepali and Latin letters but drops '.' and '-', which breaks links
("esewa kyc update com"). So boxes containing Latin text get a second pass with the English
recogniser, and any link it finds is spliced back into the Nepali reading.
"""
import importlib.util
import io
import re
import threading

import numpy as np
from PIL import Image

from .labels import MODEL_DIR
from .text import URL_RE

MAX_BYTES = 5 * 1024 * 1024
MAX_SIDE = 1600
_readers = {}
_lock = threading.Lock()
LATIN = re.compile(r"[A-Za-z]")
# OCR often reads the last dot of a domain as a space: "esewa-kyc-update com" -> "esewa-kyc-update.com"
DOT_REPAIR = re.compile(r"\b([a-z0-9]+(?:-[a-z0-9]+)+|[a-z0-9]+\.[a-z0-9]+)\s+(com|np|xyz|info|online|site|top|click|live|net|org)\b",
                        re.IGNORECASE)
# ...or drops it: "esewa-kyc-updatecom". Only hyphenated words, so plain English words ending in "com" are left alone.
GLUED_TLD = re.compile(r"\b((?:[a-z0-9]+-)+[a-z0-9]+?)(com|xyz|info|online|site|top|click|live|net|org)\b", re.IGNORECASE)


def available() -> bool:
    return importlib.util.find_spec("easyocr") is not None  # the small hosted build leaves it out


def reader(lang: str):
    with _lock:
        if lang not in _readers:
            import easyocr  # heavy import, only when needed
            _readers[lang] = easyocr.Reader(["ne", "en"] if lang == "ne" else ["en"], gpu=False, verbose=False,
                                            model_storage_directory=str(MODEL_DIR / "easyocr"))
    return _readers[lang]


def warm_up():
    reader("ne"), reader("en")


def load_image(data: bytes) -> np.ndarray:
    img = Image.open(io.BytesIO(data))
    img.verify()  # rejects truncated or fake files before decoding
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return np.array(img)


def repair_links(nepali_text: str, english_text: str) -> str:
    english_text = GLUED_TLD.sub(r"\1.\2", DOT_REPAIR.sub(r"\1.\2", english_text))
    for m in URL_RE.finditer(english_text):
        url = m.group(0)
        loose = r"\W*".join(re.escape(p) for p in re.split(r"[^A-Za-z0-9]+", url) if p)
        new, n = re.subn(loose, url, nepali_text, count=1, flags=re.IGNORECASE)
        nepali_text = new if n else f"{nepali_text} {url}"
    return nepali_text


def read_text(data: bytes) -> str:
    img = load_image(data)
    boxes = []
    for box, text, conf in reader("ne").readtext(img):
        if conf < 0.2:
            continue
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        x0, x1, y0, y1 = int(min(xs)), int(max(xs)), int(min(ys)), int(max(ys))
        if LATIN.search(text):
            en = reader("en").recognize(img, horizontal_list=[[x0, x1, y0, y1]], free_list=[], detail=0)
            text = repair_links(text, " ".join(en))
        boxes.append(((y0 + y1) / 2, y1 - y0, x0, text))
    # group boxes into lines by vertical centre, then read each line left to right
    lines = []
    for cy, h, x0, text in sorted(boxes):
        if lines and abs(cy - lines[-1]["cy"]) < h / 2:
            lines[-1]["parts"].append((x0, text))
        else:
            lines.append({"cy": cy, "parts": [(x0, text)]})
    out = "\n".join(" ".join(t for _, t in sorted(line["parts"])) for line in lines)
    return re.sub(r"(?<=[ऀ-ॿ])[I|](?=\s|$)", "।", out).strip()  # danda misread as I or |
