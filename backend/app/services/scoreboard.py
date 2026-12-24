"""Measures SILAMBU on the sample data, where the right answers are known. These are not real-world results."""
import random
from collections import defaultdict
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Brand, Rule, Site
from . import correlate, engine, extract, mock_complaints, mockworld, pageparser
from .network import chao1
from .rules import Case, World


def detection(db: Session) -> dict:
    """Scores every sample site alone, with no blacklist and no earlier cases. This is the hardest setting."""
    rules, cfg = list(db.scalars(select(Rule))), engine.setting(db, "scoring")
    brands = list(db.scalars(select(Brand)))
    rows, unopened = [], []
    for d, is_scam in mockworld.TRUTH.items():
        got = mockworld.page(d)
        page = pageparser.parse(got["html"])
        if got["result"] != "Opened":
            unopened.append(d)
        s = Site(domain=d, url="", page={**page, "redirects": got["redirects"], "cloaked": mockworld.page(d, "desktop")["html"] != got["html"]}, intel=mockworld.intel(d), blacklist={"status": "Not Found", "hits": []},
                 lookalike=correlate.lookalike(d, page, brands), ai_answers={}, dna=[], dna_group="", check_no=0, trusted=False, verification="Pending", verified_type="", payment={})
        r = engine.evaluate(Case(s, World(), 1), rules, cfg)
        rows.append(dict(domain=d, scam=is_scam, score=r["score"], flagged=r["score"] >= cfg["medium"], trap=mockworld.SITES[d]["trap"] and got["result"] == "Opened", caught=any(h["code"] == "C_TRAP" for h in r["hits"])))
    scam, good, traps = [r for r in rows if r["scam"]], [r for r in rows if not r["scam"]], [r for r in rows if r["trap"]]
    return dict(scam_total=len(scam), scam_caught=sum(r["flagged"] for r in scam), missed=[r["domain"] for r in scam if not r["flagged"]], good_total=len(good), false_alarms=[r["domain"] for r in good if r["flagged"]],
                traps_total=len(traps), traps_caught=sum(r["caught"] for r in traps), unopened=unopened, line=cfg["medium"], sites=rows)


@lru_cache
def languages() -> list[dict]:
    total, right = defaultdict(int), defaultdict(int)
    for r in mock_complaints.seed_rows() + mock_complaints.today_rows():
        if "_site" in r:
            t = r["Crime Additional Information"]
            lang = extract.language(t)
            total[lang] += 1
            right[lang] += any(c["kind"] == "website" and c["value"] == r["_site"] for c in extract.from_text(t))
    return [dict(language=k, total=total[k], right=right[k]) for k in ("English", "Tamil", "Tanglish") if total[k]]


@lru_cache
def hide_and_reveal(share: int = 60, rounds: int = 400) -> list[dict]:
    """Hides part of the complaints about each network, estimates the total, then compares with the full list."""
    r, out = random.Random(42), []
    for net, plan in mock_complaints.SEED.items():
        reports = [d for d, n in plan for _ in range(n)]
        real, keep = sum(x["net"] == net for x in mockworld.SITES.values()), max(3, round(len(reports) * share / 100))
        est, seen, inside = [], [], 0
        for _ in range(rounds):
            counts = defaultdict(int)
            for d in r.sample(reports, keep):
                counts[d] += 1
            c = chao1(list(counts.values()))
            est.append(c["total"])
            seen.append(c["seen"])
            inside += c["low"] <= real <= c["high"]
        out.append(dict(network=mockworld.NETWORK_NAMES[net], reports=len(reports), shown=keep, seen=round(sum(seen) / rounds, 1), estimate=round(sum(est) / rounds, 1), real=real, inside=round(100 * inside / rounds)))
    return out


def linking(db: Session) -> dict:
    """How many related sites SILAMBU has linked or proposed, and how many of those links are wrong."""
    from ..models import HuntCandidate, Network

    rows, right, wrong, total = [], 0, 0, 0
    for net in db.scalars(select(Network).order_by(Network.id)):
        members = [s.domain for s in net.sites]
        kinds = [mockworld.SITES.get(d, {}).get("net", "") for d in members]
        main = max(set(kinds), key=kinds.count)
        if not main:
            continue
        found = set(members) | set(db.scalars(select(HuntCandidate.domain).where(HuntCandidate.network_id == net.id, HuntCandidate.status.in_(("proposed", "confirmed")))))
        truth = {d for d, s in mockworld.SITES.items() if s["net"] == main}
        ok, bad = found & truth, sorted(found - truth)
        rows.append(dict(id=net.id, network=net.name, true_size=len(truth), found=len(ok), reported=sum(s.source == "complaint" for s in net.sites), wrong=bad))
        right, wrong, total = right + len(ok), wrong + len(bad), total + len(truth)
    return dict(networks=rows, found=right, wrong=wrong, total=total)


def review_time(db: Session) -> dict:
    from statistics import median

    t = [x for x in db.scalars(select(Site.review_seconds).where(Site.review_seconds.is_not(None)))]
    return dict(cases=len(t), median_seconds=round(median(t)) if t else None)
