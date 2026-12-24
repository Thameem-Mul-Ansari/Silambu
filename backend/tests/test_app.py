import io
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.services import scoreboard
from app.services.network import chao1


def site_id(c, domain):
    return next(s["id"] for s in c.get("/api/sites", params=dict(q=domain)).json()["items"] if s["domain"] == domain)


def net(c, size=9):
    return next(n for n in c.get("/api/networks").json() if len(n["sites"]) == size)


def test_count_matches_the_worked_example():
    r = chao1([4, 2, 2, 1, 1, 1, 1, 1, 1])
    assert (r["seen"], r["hidden"], r["total"], r["low"], r["high"], r["covered"]) == (9, 5, 14, 9, 38, 57)
    assert chao1([])["total"] == 0


def test_needs_sign_in(app):
    c = TestClient(app)
    for path in ("overview", "sites", "complaints", "networks", "notices", "alerts", "settings", "scoreboard", "audit", "users", "evidence/1.png"):
        assert c.get(f"/api/{path}").status_code == 401, path
    assert c.post("/api/auth/login", json=dict(email="officer@silambu.demo", password="wrong")).status_code == 401


def test_too_many_wrong_passwords(app):
    c = TestClient(app)
    codes = [c.post("/api/auth/login", json=dict(email="nobody@silambu.demo", password="x")).status_code for _ in range(7)]
    assert codes == [401] * 6 + [429]


@pytest.mark.parametrize("role,method,path,body,want", [
    ("viewer", "post", "/api/batches/sample", None, 403), ("viewer", "get", "/api/sites/export.csv", None, 403), ("viewer", "post", "/api/alerts/check", None, 403),
    ("viewer", "post", "/api/networks/1/hunt", None, 403), ("viewer", "get", "/api/audit", None, 200), ("viewer", "get", "/api/users", None, 403),
    ("officer", "get", "/api/audit", None, 403), ("officer", "get", "/api/users", None, 403), ("officer", "put", "/api/settings/network", {"min_clues": 3}, 403),
    ("officer", "post", "/api/demo/reset", None, 403), ("officer", "post", "/api/notices/1/decide", {"approve": True}, 403),
    ("supervisor", "get", "/api/users", None, 403), ("supervisor", "post", "/api/demo/reset", None, 403), ("supervisor", "get", "/api/audit", None, 200),
    ("admin", "get", "/api/users", None, 200), ("admin", "post", "/api/notices", {"site_id": 1}, 403), ("admin", "post", "/api/sites/1/decision", {"decision": "Confirmed"}, 403),
])
def test_roles(people, role, method, path, body, want):
    r = getattr(people[role], method)(path, **({"json": body} if body else {}))
    assert r.status_code == want, r.text


def test_victim_details_are_masked_for_auditors(people):
    a, b = (people[r].get("/api/complaints").json()["items"][0] for r in ("viewer", "officer"))
    assert a["id"] == b["id"] and a["masked"] and not b["masked"]
    assert "\u2022" in a["complainant"] and "\u2022" in a["complainant_mobile"] and a["complainant_mobile"] != b["complainant_mobile"]


def test_seeded_cases(people):
    o = people["officer"].get("/api/overview").json()
    assert o["numbers"]["complaints"] == 39 and o["numbers"]["networks"] == 4
    by = {s["domain"]: s for s in o["sites"]}
    assert by["kpb-bill-pay.example"]["level"] == "Critical" and by["kpb-bill-pay.example"]["trap"]
    assert all(by[d]["level"] == "Low" for d in ("kaveripower.example", "madurai-malli.example", "sangamcollege.example"))


def test_site_page_and_evidence(people):
    c = people["officer"]
    s = c.get(f"/api/sites/{site_id(c, 'kpb-bill-pay.example')}").json()
    assert s["page"]["ai_trap"] and s["genuine_shot"] and len(s["complaints"]) >= 4
    e = next(e for e in s["evidence"] if e["has_picture"])
    assert e["unchanged"] and len(e["sha256"]) == 64
    assert c.get(f"/api/evidence/{e['id']}.png").headers["content-type"] == "image/png"
    assert c.get(f"/api/sites/{s['id']}/genuine.png").status_code == 200
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/sites/{s['id']}/pack").content))
    assert {"record.json", "sha256.txt"} <= set(z.namelist())


def test_rejecting_a_reason_lowers_the_score(people):
    c = people["officer"]
    s = c.get(f"/api/sites/{site_id(c, 'velgrowpro.example')}").json()
    f = max(s["flags"], key=lambda f: f["points"])
    after = c.patch(f"/api/flags/{f['id']}", json=dict(review="Rejected")).json()
    assert after["risk"] < s["risk"]
    assert c.patch(f"/api/flags/{f['id']}", json=dict(review="Pending")).json()["risk"] == s["risk"]


def test_hunt_finds_the_missing_sites(people):
    c = people["officer"]
    n = net(c)
    assert n["count"]["total"] == 14
    r = c.post(f"/api/networks/{n['id']}/hunt").json()
    good = [x for x in r["candidates"] if x["status"] == "proposed"]
    weak = {x["domain"] for x in r["candidates"] if x["status"] == "weak"}
    assert len(good) == 5 and all(len(x["clues"]) >= 2 for x in good)
    assert "kpb-cricket-club.example" in weak  # a similar name alone is not enough
    assert {x["upi"] for x in good} == {"kpbbills@okdemo", "powerdues@paydemo"}  # each one has a street on the map
    assert c.get(f"/api/networks/candidates/{good[0]['id']}.png").content[:4] == b"\x89PNG"
    for x in good:
        r = c.post(f"/api/networks/{n['id']}/candidates/{x['id']}", json=dict(decision="confirmed"))
        assert r.status_code == 200, r.text
    assert len(r.json()["sites"]) == 14


def test_break_plan_and_simulation(people):
    c = people["viewer"]
    n = net(c, 14)
    full = c.get(f"/api/networks/{n['id']}").json()
    assert all(s["upi"] for s in full["graph"]["sites"])  # also for the website that never opened
    assert len(full["plan"]["stops"]) == 14 and len(full["plan"]["points"]) <= 3 and not full["plan"]["genuine_hit"]
    assert len(c.post(f"/api/networks/{n['id']}/simulate", json=dict(points=full["plan"]["points"])).json()["stops"]) == 14
    shared = next(p for p in full["graph"]["points"] if p["genuine"])
    assert c.post(f"/api/networks/{n['id']}/simulate", json=dict(points=[shared["id"]])).json()["genuine_hit"]
    assert shared["weight"] < len(shared["sites"])


def test_notice_needs_a_confirmed_site_and_two_people(people):
    o, s = people["officer"], people["supervisor"]
    i = site_id(o, "kpb-billpay.test")
    assert o.post("/api/notices", json=dict(site_id=i)).status_code == 409
    assert o.post(f"/api/sites/{i}/decision", json=dict(decision="Deferred")).status_code == 422
    assert o.post(f"/api/sites/{i}/decision", json=dict(decision="Deferred", remarks="Waiting for the bank")).json()["verification"] == "Deferred"
    r = o.post(f"/api/sites/{i}/decision", json=dict(decision="Confirmed", type="Phishing website", seconds=95)).json()
    assert r["verification"] == "Confirmed" and r["verified_type"] == "Phishing website"
    n = o.post("/api/notices", json=dict(site_id=i)).json()
    assert "79(3)(b)" in n["body"]["basis"] and n["status"] == "Draft"
    assert s.post(f"/api/notices/{n['id']}/decide", json=dict(approve=True)).status_code == 409
    o.post(f"/api/notices/{n['id']}/submit")
    assert s.post(f"/api/notices/{n['id']}/decide", json=dict(approve=False)).status_code == 422
    assert s.post(f"/api/notices/{n['id']}/decide", json=dict(approve=False, comment="Add the loss")).json()["status"] == "Returned"
    o.post(f"/api/notices/{n['id']}/submit")
    assert s.post(f"/api/notices/{n['id']}/decide", json=dict(approve=True)).json()["status"] == "Approved"
    assert o.get(f"/api/notices/{n['id']}/file.pdf").content[:4] == b"%PDF"
    assert o.get(f"/api/notices/{n['id']}/file.docx").content[:2] == b"PK"
    assert people["viewer"].get("/api/scoreboard").json()["review"] == dict(cases=1, median_seconds=95)


def test_daily_file(people):
    c = people["officer"]
    data = c.get("/api/sample-file").content
    r = c.post("/api/batches", files=dict(file=("today.xlsx", data)))
    assert r.status_code == 202, r.text
    for _ in range(100):
        b = c.get(f"/api/batches/{r.json()['id']}").json()
        if b["status"] in ("done", "failed"):
            break
        time.sleep(0.1)
    assert b["status"] == "done", b
    assert b["stats"]["complaints"] == 8 and b["stats"]["new_sites"] == 3
    assert c.post("/api/batches", files=dict(file=("today.xlsx", data))).status_code == 409
    assert c.post("/api/batches", files=dict(file=("bad.xlsx", b"hello"))).status_code == 422
    assert c.post("/api/batches", files=dict(file=("notes.txt", b"hello"))).status_code == 422
    one = c.get("/api/complaints", params=dict(q="nila-courier")).json()["items"][0]
    assert c.get(f"/api/complaints/{one['id']}").json()["similar"]


def test_watch_list_finds_changes(people):
    c = people["officer"]
    r = c.post("/api/alerts/check").json()
    assert r["changes"] > 0
    fields = {a["field"] for a in c.get("/api/alerts").json()["items"] if a["domain"] == "kpb-bill-pay.example"}
    assert {"Payment ID", "Server (IP)"} <= fields


def test_add_any_address(people):
    c = people["officer"]
    assert c.post("/api/sites", json=dict(address="not a site")).status_code == 422
    r = c.post("/api/sites", json=dict(address="https://velgrow-nursery.example/home"))
    assert r.status_code == 201
    assert c.get(f"/api/sites/{r.json()['id']}").json()["level"] == "Low"


def test_exports(people):
    c = people["supervisor"]
    head = c.get("/api/sites/export.csv").content.decode("utf-8-sig").splitlines()[0]
    assert head.startswith("Complaint ID,URL,Final URL,Domain") and head.endswith("Date/Time")
    assert c.get("/api/sites/export.xlsx").content[:2] == b"PK"


def test_settings_are_checked(people):
    s = people["supervisor"]
    assert s.put("/api/settings/scoring", json=dict(medium=90)).status_code == 422
    assert s.put("/api/settings/network", json=dict(min_clues=1)).status_code == 422
    assert s.post("/api/rules", json=dict(title="Lucky draw words", points=6, keywords="lucky draw\nspin the wheel")).status_code == 201
    code = next(r["code"] for r in s.get("/api/settings").json()["rules"] if r["custom"])
    assert s.delete(f"/api/rules/{code}").status_code == 204
    assert s.delete("/api/rules/C_TRAP").status_code == 409


def test_disabling_a_user_ends_the_session(app, people):
    a = people["admin"]
    assert a.post("/api/users", json=dict(email="new@silambu.demo", name="New Officer", role="officer", password="long-password-1")).status_code == 201
    c = TestClient(app)
    c.post("/api/auth/login", json=dict(email="new@silambu.demo", password="long-password-1"))
    assert c.get("/api/auth/me").status_code == 200
    u = next(u for u in a.get("/api/users").json()["items"] if u["email"] == "new@silambu.demo")
    a.put(f"/api/users/{u['id']}", json=dict(name=u["name"], role="officer", active=False))
    assert c.get("/api/auth/me").status_code == 401


def test_audit_chain_notices_an_edit(people):
    from sqlalchemy import text

    from app import db
    assert people["admin"].get("/api/audit").json()["chain"]["ok"]
    with db.engine.begin() as c:
        c.execute(text("UPDATE audit_log SET detail = 'changed' WHERE id = 3"))
    r = people["admin"].get("/api/audit").json()["chain"]
    assert not r["ok"] and r["broken_at"] == 3


def test_accuracy_on_the_sample_data(people):
    from app import db
    with db.SessionLocal() as s:
        d = scoreboard.detection(s)
    assert d["scam_caught"] >= 34 and not d["false_alarms"] and d["traps_caught"] == d["traps_total"]
    assert all(x["right"] == x["total"] for x in scoreboard.languages())


def test_reset(people):
    assert people["admin"].post("/api/demo/reset").status_code == 200
    assert people["admin"].get("/api/overview").json()["numbers"]["complaints"] == 39
