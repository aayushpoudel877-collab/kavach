# Quickstart validation

1. `cd kavach/backend && pip install -r requirements.txt`
2. `python scripts/make_dataset.py && python scripts/train.py` → prints test accuracy for both models; scam recall ≥ 0.90 and safe false-alarm ≤ 0.10 (SC-001).
3. `pytest` → all pass.
4. `cd ../frontend && npm install && npm run build`, then `cd ../backend && uvicorn kavach.app:app` and open http://localhost:8000.
5. Click each example: KYC example → "Likely scam" with highlighted phrases, steps and sources; family example → "Looks safe".
6. With Ollama stopped, `generated_by` is `template` and the explanation still shows (FR-006).
7. `docker build -t kavach . && docker run -p 8000:8000 kavach` → same page works.
