import httpx
import pytest

from kavach import rag


@pytest.fixture(scope="module")
def retriever():
    return rag.Retriever(embedder=None)  # sparse only: fast; the API tests cover the hybrid path


def test_retrieves_matching_entry(retriever):
    hits = retriever.search("Tapai ko eSewa KYC update garnus natra account block huncha", "wallet_kyc")
    assert hits[0]["entry"] == "wallet-kyc"


def test_safe_verdict_leads_with_safe_guidance(retriever):
    hits = retriever.search("Your OTP is 4821. Do not share it.", None, safe=True)
    assert hits[0]["entry"] == "safe-signs"


def test_every_kb_entry_has_nepali_text():
    for e in rag.KB:
        ne = rag.KB_NE[e["id"]]
        assert ne["title"] and ne["how_it_works"] and len(ne["what_to_do"]) == len(e["what_to_do"])


def test_template_used_when_no_llm(retriever):
    events = list(rag.explain_stream(retriever, "Rs 5000 jitnu bhayo", "likely_scam", "lottery_prize",
                                     "Fake lottery or prize", [], "ne"))
    assert events[-1]["done"] and events[-1]["generated_by"] == "template"
    assert "ठगी" in events[0]["delta"]


def test_llm_stream_is_relayed(retriever, monkeypatch):
    monkeypatch.setattr(rag, "stream_llm", lambda messages: iter(["This ", "is a scam."]))
    events = list(rag.chat_stream(retriever, [{"role": "user", "content": "I paid the fee, what now?"}]))
    assert "".join(e.get("delta", "") for e in events) == "This is a scam."
    assert events[-1]["generated_by"] == "llm" and events[-1]["sources"]


def test_llm_dying_midway_keeps_partial_answer(retriever, monkeypatch):
    def broken(messages):
        yield "Partial"
        raise httpx.ReadTimeout("slow")
    monkeypatch.setattr(rag, "stream_llm", broken)
    events = list(rag.chat_stream(retriever, [{"role": "user", "content": "help"}]))
    assert events[0]["delta"] == "Partial" and events[-1]["generated_by"] == "llm"


def test_help_questions_never_get_the_safe_entry_first(retriever):
    hits = retriever.search("Maile paisa pathaisake, aba ke garne? I already sent money", None)
    assert hits[0]["entry"] != "safe-signs"
    assert "report" in {h["entry"] for h in hits}
