from conftest import needs_models

KYC = "Tapai ko eSewa account block hudai cha. KYC update garna yo link ma click garnus esewa-kyc-update.com"


@needs_models
def test_check_scam(client):
    r = client.post("/api/check", json={"text": KYC}).json()
    assert r["verdict"] == "likely_scam" and r["scam_type"] == "wallet_kyc"
    assert {s["name"] for s in r["signals"]} == {"transformer", "classical", "links", "rules"}
    assert r["red_flags"] and r["attribution"] and len(r["next_steps"]) >= 2 and r["sources"]  # SC-003
    url = next(i for i in r["indicators"] if i["kind"] == "url")
    assert url["imitates"] == "esewa.com.np"


@needs_models
def test_check_safe_and_nepali(client):
    r = client.post("/api/check", json={"text": "Your Khalti OTP is 482913. Do not share this code with anyone.", "lang": "ne"}).json()
    assert r["verdict"] == "safe" and r["scam_type"] is None
    assert "ठगी" in r["explanation"]


@needs_models
def test_validation(client):
    assert client.post("/api/check", json={"text": "   "}).status_code == 422
    assert client.post("/api/check", json={"text": "x" * 2001}).status_code == 422
    assert client.post("/api/check", json={"text": "hi", "lang": "fr"}).status_code == 422


@needs_models
def test_report_then_count_and_lookup(client):
    body = {"indicators": [{"kind": "phone", "value": "9761112223"}, {"kind": "url", "value": "esewa.com.np"}], "scam_type": "lottery_prize"}
    assert client.post("/api/report", json=body).json() == {"saved": 1}  # the official domain is refused
    r = client.post("/api/check", json={"text": "Badhai cha! Rs 5 lakh jitnu bhayo, call 9761112223"}).json()
    assert next(i for i in r["indicators"] if i["value"] == "9761112223")["reports"] == 1
    assert client.get("/api/lookup", params={"q": "9761112223"}).json()["reports"] == 1
    assert client.post("/api/report", json={"indicators": [{"kind": "url", "value": "nabilbank.com"}]}).status_code == 422


@needs_models
def test_streams_fall_back_to_template(client):
    with client.stream("POST", "/api/explain", json={"text": KYC, "verdict": "likely_scam", "scam_type": "wallet_kyc"}) as r:
        body = "".join(r.iter_text())
    assert r.headers["content-type"].startswith("text/event-stream")
    assert '"generated_by": "template"' in body
    with client.stream("POST", "/api/chat", json={"messages": [{"role": "user", "content": "Maile OTP diye, aba ke garne?"}]}) as r:
        assert '"done": true' in "".join(r.iter_text())


@needs_models
def test_screenshots_offered_only_where_they_can_be_read(client, monkeypatch):
    assert client.get("/api/health").json()["screenshots"] is True
    monkeypatch.setattr("kavach.ocr.available", lambda: False)
    assert client.get("/api/health").json()["screenshots"] is False
    r = client.post("/api/check-image", files={"image": ("s.png", b"x", "image/png")})
    assert r.status_code == 503 and "paste the message" in r.json()["detail"]


@needs_models
def test_image_endpoint_rejects_bad_files(client):
    assert client.post("/api/check-image", files={"image": ("a.txt", b"hello", "text/plain")}).status_code == 415
    assert client.post("/api/check-image", files={"image": ("a.png", b"not an image", "image/png")}).status_code == 422


@needs_models
def test_feedback_and_stats(client):
    assert client.post("/api/feedback", json={"predicted": "safe", "correct": False, "label": "otp_bank", "text": "x", "consent": True}).json() == {"ok": True}
    s = client.get("/api/stats").json()
    assert s["feedback"]["votes"] >= 1 and s["model"]["ensemble"]


@needs_models
def test_rate_limit(client, monkeypatch):
    from kavach import app as appmod
    monkeypatch.setattr(appmod, "RATE", 2)
    appmod._hits.clear()
    codes = [client.post("/api/feedback", json={"predicted": "safe", "correct": True}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    appmod._hits.clear()
