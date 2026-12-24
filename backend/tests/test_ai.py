"""Checks the requests sent to Ollama and how the answers are used, with a stand-in for the Ollama server."""
import json

import httpx
import pytest

from app.services import ai

TYPES = ["Fake government website", "Fake loan website", "Suspicious website - category undetermined"]


@pytest.fixture
def ollama(app, monkeypatch):
    calls = []
    state = dict(pick="Fake government website", probability=0.9, up=True)

    def answer(request: httpx.Request) -> httpx.Response:
        if not state["up"]:
            raise httpx.ConnectError("refused")
        body = json.loads(request.content) if request.content else {}
        calls.append((request.url.path, body))
        if request.url.path == "/api/tags":
            return httpx.Response(200, json=dict(models=[dict(name="gemma4:12b"), dict(name="clef-flash:latest"), dict(name="bge-m3:latest")]))
        if request.url.path == "/api/embed":
            return httpx.Response(200, json=dict(embeddings=[[1.0] + [0.0] * 1023 for _ in body["input"]]))
        if request.url.path == "/api/chat":
            out = {"clues": [{"kind": "upi", "value": "kpbbills@okdemo"}, {"kind": "website", "value": "made-up.example"}]} if "clues" in body["format"]["properties"] else \
                {"website_type": "Fake government website", "reason": "It copies a power company.", "confidence": 92}
            return httpx.Response(200, json=dict(message=dict(content=json.dumps(out))))
        out = {k: dict(type="noul", noul=0.95) if q["type"] == "noul" else dict(type="choice", choice=state["pick"], probabilities={state["pick"]: state["probability"]}) for k, q in body["questions"].items()}
        return httpx.Response(200, json=dict(answers=out))

    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "ai_enabled", True)
    monkeypatch.setattr(ai, "_client", lambda timeout=None: httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(answer)))
    ai.status(force=True)
    yield calls, state
    monkeypatch.undo()
    ai.status(force=True)


def test_all_three_models_are_ready(ollama):
    assert all(m["ready"] for m in ai.status()["models"].values())


def test_invented_clues_are_dropped(ollama):
    from app.services.extract import keep_real
    text = "Paid to kpbbills@okdemo after a call."
    assert [c["value"] for c in keep_real(ai.find_clues(text), text)] == ["kpbbills@okdemo"]


def test_two_models_that_agree(ollama):
    r = ai.classify(dict(domain="x.example"), TYPES)
    assert r["website_type"] == TYPES[0] and r["confidence"] == 91 and "clef-flash" in r["engine"]


def test_two_models_that_disagree_ask_the_officer(ollama):
    ollama[1].update(pick="Fake loan website")
    assert ai.classify(dict(domain="x.example"), TYPES)["confidence"] <= 45


def test_red_flag_questions_and_vectors(ollama):
    assert ai.ask_red_flags(dict(page_text="hello"))["C_IDENTITY"] == 0.95
    vectors, name = ai.embed(["a", "b"])
    assert name == "bge-m3" and len(vectors) == 2 and len(vectors[0]) == ai.DIM


def test_ai_check_through_the_api(ollama, people):
    c = people["officer"]
    s = next(s for s in c.get("/api/sites").json()["items"] if s["domain"] == "kpb-dues.example")
    r = c.post(f"/api/sites/{s['id']}/ask-ai")
    assert r.status_code == 200 and "gemma4" in r.json()["engine"] and r.json()["ai_ran"]


def test_everything_still_works_when_ollama_stops(ollama):
    ollama[1]["up"] = False
    assert ai.status(force=True)["online"] is False
    assert ai.find_clues("x") == [] and ai.classify({}, TYPES) is None and ai.embed(["x"])[1] == "built-in"
