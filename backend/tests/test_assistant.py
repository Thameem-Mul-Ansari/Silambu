"""Knowledge graph, radar, AI activity and Ask SILAMBU, with a stand-in for the language model."""
import json
import time

import pytest

from app.services import ai, knowledge


@pytest.fixture
def model(app, monkeypatch):
    """Answers each kind of request with what the test put in the box."""
    box = dict(plan=[], answer="", explanation="", seen=[])

    def chat(system, user, schema):
        box["seen"].append(user)
        props = schema["properties"]
        if "tool" in props:
            return box["plan"].pop(0) if box["plan"] else dict(tool="done", text="", second="")
        return dict(answer=box["answer"]) if "answer" in props else dict(explanation=box["explanation"])

    monkeypatch.setattr(ai, "ready", lambda kind: kind == "chat")
    monkeypatch.setattr(ai, "_chat", chat)
    return box


def ask(c, question, **more):
    r = c.post("/api/chat", json=dict(question=question, **more))
    assert r.status_code == 200, r.text
    lines = [json.loads(x) for x in r.text.splitlines()]
    assert lines[-1]["type"] == "answer", lines
    return lines


def test_needs_sign_in(app):
    from fastapi.testclient import TestClient
    c = TestClient(app)
    assert [c.get(f"/api/{p}").status_code for p in ("graph", "regions", "ai/activity")] == [401] * 3
    assert c.post("/api/chat", json=dict(question="hello")).status_code == 401 and c.post("/api/ai/run").status_code == 401


def test_graph_of_one_network(people):
    c = people["viewer"]
    n = max(c.get("/api/networks").json(), key=lambda n: len(n["sites"]))
    g = c.get("/api/graph", params=dict(network=n["id"])).json()
    ids = {x["id"] for x in g["nodes"]}
    assert {f"site:{s['domain']}" for s in n["sites"]} <= ids and all(a in ids and b in ids for a, b in g["edges"])
    assert any(x["kind"] == "upi" for x in g["nodes"]) and any(x["kind"] == "site" and x["genuine"] for x in g["nodes"])
    assert len(c.get("/api/graph").json()["nodes"]) > len(ids)
    assert c.get("/api/graph?network=99999").status_code == 404


def test_why_two_websites_are_linked(people):
    r = people["viewer"].post("/api/graph/explain", json=dict(a="site:kpb-bill-pay.example", b="site:kpb-billpay.test")).json()
    assert r["strength"] == "Strong" and r["engine"] == "rules" and r["path"][0] == "site:kpb-bill-pay.example"
    assert people["viewer"].post("/api/graph/explain", json=dict(a="site:nothing.example")).status_code == 404


def test_a_shared_server_alone_proves_nothing(app):
    import networkx as nx
    g = nx.Graph()
    for d in "ab":
        g.add_node(d, kind="site", value=f"{d}.example")
        g.add_node("ip", kind="ip", value="203.0.113.1", genuine=True)
        g.add_edge(d, "ip", weight=5)
    r = knowledge.pair(g, "a", "b", 2)
    assert r["strength"] == "Weak" and knowledge.SHARED_NOTE in r["facts"][0]
    g.add_node("c", kind="site", value="c.example")
    g.add_node("d", kind="district", value="Salem")
    assert knowledge.pair(g, "a", "c", 2)["strength"] == "None"


def test_invented_ids_never_reach_the_officer(people, model):
    pair = dict(a="site:kpb-bill-pay.example", b="site:kpb-billpay.test", simple=True)
    model["explanation"] = "Both websites send money to the same person."
    assert people["officer"].post("/api/graph/explain", json=pair).json()["text"] == model["explanation"]
    model["explanation"] = "Both websites pay made-up@okdemo."
    r = people["officer"].post("/api/graph/explain", json=pair).json()
    assert r["engine"] == "rules" and "made-up" not in r["text"]


def test_radar_adds_up(people):
    c = people["viewer"]
    r, o = c.get("/api/regions").json(), c.get("/api/overview").json()
    assert sum(x["complaints"] for x in r["rows"]) + r["undated"] == o["numbers"]["complaints"]
    assert abs(sum(x["lost"] for x in r["rows"]) - o["numbers"]["lost"]) < 1


@pytest.mark.parametrize("question,step,part", [
    ("Which UPI ID is used the most?", "Counting shared clues", "UPI ID"), ("Which district has the most complaints?", "Counting complaints by district", "complaints"),
    ("Tell me about kpb-bill-pay.example", "Opening the website kpb-bill-pay.example", "risk"), ("Tell me about the Kaveri network", "Opening the network", "Kaveri"),
    ("How is kpb-bill-pay.example connected to kpb-billpay.test?", "Tracing the link", "Both"), ("What should I check first?", "Listing the riskiest", "risk"),
    ("someone promised a parcel", "Searching the complaints", "Complaint"), ("How many cases in total?", "Reading the totals", "complaints"),
])
def test_questions_work_without_a_model(people, question, step, part):
    lines = ask(people["officer"], question)
    assert step in lines[0]["text"] and part in lines[-1]["text"] and lines[-1]["engine"] == "rules" and lines[-1]["links"]


def test_the_model_chooses_look_ups_and_answers(people, model):
    model.update(plan=[dict(tool="district", text="Chennai", second=""), dict(tool="most_shared", text="upi", second="")], answer="Chennai has the most complaints.")
    lines = ask(people["officer"], "Which place is worst, and who gets the money?")
    assert [x["text"] for x in lines if x.get("facts") and x["type"] == "step"] == ["Counting complaints by district", "Counting shared clues"]
    assert lines[-1]["text"] == "Chennai has the most complaints." and lines[-1]["engine"].startswith("gemma")


def test_a_made_up_answer_is_replaced_by_the_facts(people, model):
    model.update(plan=[dict(tool="overview", text="", second="")], answer="The main site is evil-site.example.")
    last = ask(people["officer"], "Give me a summary")[-1]
    assert last["engine"] == "rules" and "evil-site" not in last["text"]


def test_victim_details_and_page_traps_stay_out_of_the_prompt(people, model):
    c = people["officer"]
    victims = {x for page in (1, 2, 3) for r in c.get("/api/complaints", params=dict(page=page)).json()["items"] for x in (r["complainant"], r["complainant_mobile"])}
    s = next(s for s in c.get("/api/sites").json()["items"] if s["domain"] == "kpb-bill-pay.example")
    trap = c.get(f"/api/sites/{s['id']}").json()["page"]["ai_trap"]
    for plan in (dict(tool="website", text="kpb-bill-pay.example", second=""), dict(tool="search_complaints", text="electricity", second=""), dict(tool="network", text="Kaveri", second="")):
        model["plan"] = [plan]
        ask(c, "What is this?")
    sent = "\n".join(model["seen"])
    assert trap[:60] not in sent and not [v for v in victims if v and v in sent]


def test_every_ai_step_is_shown(people, model):
    model.update(plan=[dict(tool="overview", text="", second="")], answer="There are complaints.")
    ask(people["officer"], "Summary of the week please")
    a = people["viewer"].get("/api/ai/activity").json()
    assert a["runs"][0]["task"] == "chat" and a["runs"][0]["read"] == "Summary of the week please" and a["totals"]["chat"]["runs"] >= 2
    assert all(r["task"] == "chat" for r in people["viewer"].get("/api/ai/activity?task=chat").json()["runs"])


def test_ai_check_on_all_waiting_websites(people, model, monkeypatch):
    assert people["viewer"].post("/api/ai/run").status_code == 403
    monkeypatch.setattr(ai, "status", lambda force=False: dict(models=dict(chat=dict(ready=True))))
    monkeypatch.setattr(ai, "_chat", lambda *a: dict(website_type="Fake government website", reason="It copies a power company.", confidence=90))
    c = people["officer"]
    before = c.get("/api/ai/activity").json()
    assert before["waiting"] and c.post("/api/ai/run").status_code == 202
    for _ in range(200):
        after = c.get("/api/ai/activity").json()
        if not after["job"]["running"]:
            break
        time.sleep(0.1)
    assert after["job"] == dict(running=False, done=before["waiting"], total=before["waiting"], error="") and after["waiting"] == 0
    assert after["effect"]["ai_sites"] >= before["waiting"]


def test_a_district_question_counts_only_that_district(people, model):
    model.update(plan=[dict(tool="most_shared", text="upi", second="")])
    step = next(x for x in ask(people["officer"], "Which UPI ID is behind the most complaints in Chennai?") if x.get("facts"))
    assert all("from Chennai" in f for f in step["facts"])
    here = sum(x["complaints"] for x in people["officer"].get("/api/regions").json()["rows"] if x["district"] == "Chennai")
    assert max(int(f.split(": ")[1].split()[0]) for f in step["facts"]) <= here


def test_tamil_is_checked(people, model):
    pair = dict(a="site:kpb-bill-pay.example", b="site:kpb-billpay.test", simple=True, language="Tamil")
    model["explanation"] = "This is English."
    assert people["officer"].post("/api/graph/explain", json=pair).json()["engine"] == "rules"
    model["explanation"] = "இரண்டு இணையதளங்களும் ஒரே நபருக்கு பணம் அனுப்பச் சொல்கின்றன."
    assert people["officer"].post("/api/graph/explain", json=pair).json()["text"] == model["explanation"]


def test_the_model_gets_a_guide_to_the_website_types(people, monkeypatch):
    names = people["officer"].get("/api/categories/names").json()
    assert isinstance(names, list) and "Fake loan website" in names
    seen = []
    monkeypatch.setattr(ai, "ready", lambda kind: kind == "chat")
    monkeypatch.setattr(ai, "_chat", lambda system, user, schema: seen.append((system, schema)) or dict(website_type="Fake loan website", reason="It asks for a fee.", confidence=90))
    assert ai.classify(dict(domain="x.example"), {"Fake loan website": "Advance fee loan fraud; loan", "Illegal content website": ""})["confidence"] == 90
    system, schema = seen[0]
    assert "Advance fee loan fraud" in system and "percentage" in system and schema["properties"]["website_type"]["enum"] == ["Fake loan website", "Illegal content website"]


def test_a_known_clue_with_another_label_is_not_counted_as_new(app, monkeypatch):
    from app.db import SessionLocal
    from app.models import Complaint
    from app.services import pipeline
    monkeypatch.setattr(ai, "find_clues", lambda text: [dict(kind="email", value="newperson@okdemo"), dict(kind="facebook", value="Ravi Traders")])
    with SessionLocal() as db:
        c = Complaint(ack_no="TEST-LABEL", narrative="Paid to newperson@okdemo after seeing Ravi Traders.")
        db.add(c)
        pipeline.read_complaint(db, c)
        found = [(l.indicator.kind, l.indicator.value, l.found_by) for l in c.links]
        db.rollback()
    assert ("upi", "newperson@okdemo", "pattern") in found and [f for f in found if f[2] == "ai"] == [("facebook", "Ravi Traders", "ai")]
