"""Count, Hunt, Break."""
import math
import re
from collections import Counter, defaultdict
from itertools import combinations

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import HuntCandidate, Network, Site, now
from . import engine, live, mockworld, pageparser

KIND_NAMES = {"upi": "UPI ID", "ip": "Server", "ns": "Name server", "cert": "Certificate", "phone": "Phone number", "telegram": "Telegram", "dna": "Scam DNA", "name": "Name pattern"}
# Who can act on each kind of point.
WHO = {"upi": "Bank or UPI company", "ip": "Hosting provider", "ns": "Name server company", "phone": "Telecom company", "telegram": "Telegram"}
CAN_STOP = ("upi", "ip", "ns")


def clues(db: Session, s: Site) -> dict[str, set[str]]:
    ssl = s.intel.get("ssl") or {}
    return {"upi": set(s.page.get("upi", [])) or set(engine.mentioned(db, s, "upi")),
            "phone": set(s.page.get("phones", [])) or set(engine.mentioned(db, s, "phone")),
            "telegram": set(s.page.get("telegram", [])) or set(engine.mentioned(db, s, "telegram")),
            "ip": {s.intel.get("ip")} - {None, ""}, "ns": set(s.intel.get("ns", [])),
            "cert": {ssl["serial"]} if ssl.get("serial") else set(), "dna": {s.dna_group} - {""}}


def rebuild(db: Session) -> None:
    """Joins two sites into one network when they share at least two different kinds of clue."""
    sites = engine.all_sites(db)
    world, need = engine.build_world(sites), engine.setting(db, "network")["min_clues"]
    scams = [s for s in sites if s.domain not in world.trusted]
    info = {s.id: clues(db, s) for s in scams}
    g = nx.Graph()
    g.add_nodes_from(info)
    for a, b in combinations(scams, 2):
        if sum(bool((info[a.id][k] & info[b.id][k]) - world.shared) for k in info[a.id]) >= need:
            g.add_edge(a.id, b.id)
    # A link that an officer confirmed stays, even when the page goes offline later.
    by_domain, homes = {s.domain: s for s in scams}, defaultdict(list)
    for s in scams:
        homes[s.network_id].append(s)
    for c in db.scalars(select(HuntCandidate).where(HuntCandidate.status == "confirmed")):
        s = by_domain.get(c.domain)
        home = next((h for h in homes[c.network_id] if h is not s), None)
        if s and home:
            g.add_edge(s.id, home.id)
    by_id = {s.id: s for s in sites}
    for s in sites:
        if s.domain in world.trusted:
            s.network_id = None
    used: set[int] = set()
    for group in sorted(nx.connected_components(g), key=len, reverse=True):
        members = [by_id[i] for i in group]
        if len(members) < 2:
            members[0].network_id = None
            continue
        old = Counter(m.network_id for m in members if m.network_id and m.network_id not in used)
        net = db.get(Network, old.most_common(1)[0][0]) if old else None
        if not net:
            brand = Counter(m.lookalike["brand"] for m in members if m.lookalike.get("brand")).most_common(1)
            net = Network(name=f"{brand[0][0]} copies" if brand else members[0].fraud_type or "Linked sites")
            db.add(net)
            db.flush()
        used.add(net.id)
        for m in members:
            m.network_id = net.id
    for net in db.scalars(select(Network)):
        if net.id not in used:
            db.delete(net)
    db.flush()


# ---------------------------------------------------------------- count

def chao1(counts: list[int]) -> dict:
    """Estimates how many sites exist in total from how often each one was reported.

    Bias-corrected Chao1 with a log-normal 95% range (Chao 1984, 1987). It is a lower-bound estimate.
    """
    counts = [c for c in counts if c > 0]
    seen, n = len(counts), sum(counts)
    f1, f2 = counts.count(1), counts.count(2)
    hidden = f1 * (f1 - 1) / (2 * (f2 + 1))
    var = hidden + f1 * (2 * f1 - 1) ** 2 / (4 * (f2 + 1) ** 2) + f1 ** 2 * f2 * (f1 - 1) ** 2 / (4 * (f2 + 1) ** 4)
    if hidden > 0:
        k = math.exp(1.96 * math.sqrt(math.log(1 + var / hidden ** 2)))
        low, high = seen + hidden / k, seen + hidden * k
    else:
        low = high = seen
    return dict(seen=seen, reports=n, once=f1, twice=f2, hidden=round(hidden, 1), total=round(seen + hidden), low=max(seen, math.floor(low)), high=math.ceil(high),
                covered=round(100 * (1 - f1 / n)) if n else 0)


def count(net: Network) -> dict:
    est = chao1([len(s.complaints) for s in net.sites])
    hunted = sum(s.source == "hunt" for s in net.sites)
    found = len(net.sites)
    return dict(est, found=found, hunted=hunted, left=max(0, est["total"] - found))


# ---------------------------------------------------------------- hunt

_COMMON = {"bill", "billpay", "pay", "sale", "loan", "offers", "deals", "trade", "invest", "app", "bank", "track", "customs", "parcel", "fee", "vip", "pro", "update", "verify", "online",
           "india", "power", "outlet", "courier", "securities", "stores", "instantloan", "kyc", "dues", "disconnection", "powerbill"}


def search_words(net: Network) -> list[str]:
    parts = Counter()
    for s in net.sites:
        name = s.domain.split(".")[0]
        parts.update({p for p in re.split(r"[-\d]+", name) if len(p) >= 3 and p not in _COMMON})
    heads = Counter()
    for a, b in combinations(parts, 2):  # velgrow and velgrowpro share "velgrow"
        i = 0
        while i < min(len(a), len(b)) and a[i] == b[i]:
            i += 1
        if i >= 4:
            heads[a[:i]] += 1
    words = {p for p, n in parts.items() if n >= 2} | set(heads)
    words = {w for w in words if not any(o != w and o in w for o in words)}  # the shorter word already covers it
    return sorted(words or {parts.most_common(1)[0][0]} if parts else words)[:4]


def hunt(db: Session, net: Network) -> dict:
    """Looks for sister sites in public records. Officers confirm each one; nothing joins by itself."""
    mock = get_settings().is_mock
    words = search_words(net)
    listed = (mockworld if mock else live).certificate_search(words)
    known = {s.domain: s for s in db.scalars(select(Site))}
    sites = engine.all_sites(db)
    world, cfg = engine.build_world(sites), engine.setting(db, "network")
    have: dict[str, dict[str, str]] = defaultdict(dict)
    dna = [s.dna for s in net.sites if s.dna]
    for s in net.sites:
        for kind, values in clues(db, s).items():
            for v in values - world.shared:
                have[kind][v] = s.domain
    fresh = [r for r in listed if r["domain"] not in known]
    old = {c.domain: c for c in db.scalars(select(HuntCandidate).where(HuntCandidate.network_id == net.id))}
    result = []
    for r in fresh[:40 if mock else 25]:
        d = r["domain"]
        got = engine.fetch(d, f"https://{d}/", "phone", 0)
        page, info = pageparser.parse(got["html"], got.get("hidden")), engine.lookup(d, 0)
        found = [dict(kind="name", value=next(w for w in words if w in d), same_as="")]
        seen = {"upi": page["upi"], "phone": page["phones"], "telegram": page["telegram"], "ip": [info.get("ip")], "ns": info.get("ns", []),
                "cert": [r.get("serial"), (info.get("ssl") or {}).get("serial")]}
        for kind, values in seen.items():
            if hit := next((v for v in values if v and v in have[kind]), None):
                found.append(dict(kind=kind, value=hit, same_as=have[kind][hit]))
        best = max((pageparser.similarity(page["dna"], x) for x in dna), default=0)
        if best >= cfg["dna_match"]:
            found.append(dict(kind="dna", value=f"{round(best * 100)}% the same design", same_as=""))
        # A matching name alone is never enough: genuine sites have similar names too.
        strong = len(found) >= cfg["min_clues"] and any(f["kind"] != "name" for f in found)
        for f in found:
            f["label"] = KIND_NAMES[f["kind"]]
        c = old.get(d) or HuntCandidate(network_id=net.id, domain=d)
        c.clues, c.status = found, c.status if c.status in ("rejected", "confirmed") else "proposed" if strong else "weak"
        db.add(c)
        result.append(c)
    net.hunted_at = now()
    db.flush()
    return dict(words=words, searched=len(listed), already_known=len(listed) - len(fresh), candidates=result)


# ---------------------------------------------------------------- break

def points(db: Session, net: Network) -> tuple[dict, dict[int, dict]]:
    sites = engine.all_sites(db)
    world = engine.build_world(sites)
    info = {s.id: clues(db, s) for s in net.sites}
    pts: dict[str, dict] = {}
    for sid, kinds in info.items():
        for kind, values in kinds.items():
            for v in values:
                pts.setdefault(f"{kind}:{v}", dict(id=f"{kind}:{v}", kind=kind, value=v, label=KIND_NAMES[kind], who=WHO.get(kind, ""), sites=[], genuine=[]))["sites"].append(sid)
    for s in sites:
        if s.domain in world.trusted:
            for p in pts.values():
                if (p["kind"] == "ip" and s.intel.get("ip") == p["value"]) or (p["kind"] == "ns" and p["value"] in s.intel.get("ns", [])):
                    p["genuine"].append(s.domain)
    harm = engine.setting(db, "network")["harm_cost"]
    for p in pts.values():  # shared by many cases ranks high; also used by genuine sites ranks low
        p["weight"] = round(len(p["sites"]) / (1 + harm * len(p["genuine"])), 2)
    return pts, info


def stopped(info: dict[int, dict], chosen: set[str]) -> set[int]:
    """A site stops when its server or name server goes, or when every UPI ID it uses is frozen."""
    out = set()
    for sid, k in info.items():
        if any(f"ip:{v}" in chosen for v in k["ip"]) or any(f"ns:{v}" in chosen for v in k["ns"]) or (k["upi"] and all(f"upi:{v}" in chosen for v in k["upi"])):
            out.add(sid)
    return out


def plan(db: Session, net: Network) -> dict:
    """The cheapest set of points that stops every known site. Harm to genuine sites counts as cost."""
    pts, info = points(db, net)
    harm = engine.setting(db, "network")["harm_cost"]
    options = [p for p in pts.values() if p["kind"] in CAN_STOP]
    cost = {p["id"]: 1 + harm * len(p["genuine"]) for p in options}
    options.sort(key=lambda p: (cost[p["id"]], -len(p["sites"])))
    everyone, best, best_key = set(info), (), None
    for size in range(1, 5):  # networks are small, so an exact search is fast
        for combo in combinations([p["id"] for p in options[:22]], size):
            hit = stopped(info, set(combo))
            key = (-len(hit), sum(cost[c] for c in combo), size)
            if best_key is None or key < best_key:
                best, best_key = combo, key
        if best_key and -best_key[0] == len(everyone) and best_key[1] <= size:
            break  # no larger set can be cheaper
    hit = stopped(info, set(best))
    return dict(points=list(best), stops=sorted(hit), genuine_hit=sorted({g for b in best for g in pts[b]["genuine"]}), one_by_one=len(everyone),
                left=sorted(everyone - hit))


def simulate(db: Session, net: Network, chosen: list[str]) -> dict:
    pts, info = points(db, net)
    good = [c for c in chosen if c in pts]
    hit = stopped(info, set(good))
    by_id = {s.id: s for s in net.sites}
    victims = {c.id for i in hit for c in by_id[i].complaints}
    return dict(points=good, stops=sorted(hit), total=len(info), complaints=len(victims), genuine_hit=sorted({g for c in good for g in pts[c]["genuine"]}))


def graph(db: Session, net: Network) -> dict:
    from .. import views

    pts, _ = points(db, net)
    shown = [p for p in pts.values() if len(p["sites"]) >= 2 or p["kind"] in CAN_STOP]
    return dict(sites=[dict(id=s.id, domain=s.domain, risk=s.risk_score, level=s.risk_level, reports=len(s.complaints), source=s.source, verification=s.verification,
                            upi=views.payment_ids(s), shot=views.picture(s)) for s in
                       sorted(net.sites, key=lambda s: (-len(s.complaints), s.id))],
                points=sorted(shown, key=lambda p: -p["weight"]), genuine=sorted({g for p in shown for g in p["genuine"]}))
