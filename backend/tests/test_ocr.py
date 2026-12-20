from pathlib import Path

import pytest

from kavach.labels import MODEL_DIR

SHOT = Path(__file__).parent / "fixtures" / "kyc-screenshot.png"
needs_ocr = pytest.mark.skipif(not (MODEL_DIR / "easyocr" / "devanagari.pth").exists(), reason="OCR models missing")


@needs_ocr
def test_reads_nepali_and_english_from_screenshot():
    from kavach.ocr import read_text
    text = read_text(SHOT.read_bytes())
    assert "eSewa" in text or "esewa" in text.lower()
    assert "KYC" in text
    assert "खाता" in text


@needs_ocr
def test_screenshot_check_end_to_end(client):
    r = client.post("/api/check-image", files={"image": ("s.png", SHOT.read_bytes(), "image/png")})
    assert r.status_code == 200
    body = r.json()
    assert "KYC" in body["ocr_text"] and body["verdict"] != "safe"


def test_repair_links_restores_dropped_punctuation():
    from kavach.ocr import repair_links
    assert repair_links("click esewa kyc update com hai", "esewa-kyc-updatecom") == "click esewa-kyc-update.com hai"
    assert repair_links("visit", "nabil-login com") == "visit nabil-login.com"
    assert repair_links("welcome", "welcome to the income") == "welcome"  # plain words are left alone
