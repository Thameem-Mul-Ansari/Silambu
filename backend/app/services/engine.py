"""Opens a site, saves the proof, and scores it."""
import hashlib
import shutil
from collections import defaultdict
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..models import Brand, Category, Complaint, ComplaintIndicator, Evidence, Flag, Rule, Setting, Site, now
from . import ai, correlate, live, mockworld, pageparser
from .defaults import GENUINE, SETTINGS, UNSURE
from .rules import RULES, Case, World

SHOTS = Path(__file__).resolve().parent.parent / "mock_shots"


def setting(db: Session, key: str) -> dict:
    row = db.get(Setting, key)
    return {**SETTINGS[key], **(row.value if row else {})}


# ---------------------------------------------------------------- opening a site

def fetch(domain: str, url: str, view: str, check: int) -> dict:
    if get_settings().is_mock:
        out = mockworld.page(domain, view, check)
        names = [f"{domain}-v1.png"] if check and view == "phone" else []
        names += [f"{domain}-desktop.png" if view == "desktop" else f"{domain}.png"]
        shot = next((SHOTS / n for n in names if (SHOTS / n).exists()), None)
        return {**out, "shot": shot if out["html"] else None, "hidden": []}
    return live.open_page(url, view)


def lookup(domain: str, check: int) -> dict:
    return (mockworld.intel(domain, check) if get_settings().is_mock else live.intel(domain)) or {}


def _save_shot(site: Site, shot, view: str, stamp: str) -> tuple[str, str]:
    if not shot:
        return "", ""
    folder = get_settings().storage_dir / "evidence" / str(site.id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stamp}-{view}.png"
    shutil.copyfile(shot, path) if isinstance(shot, Path) else path.write_bytes(shot)
    path.chmod(0o440)  # read-only: evidence is never edited
    return str(path.relative_to(get_settings().storage_dir)), hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(db: Session, site: Site) -> None:
    """Opens the site as a phone and as a computer, reads its registration, and stores the evidence."""
    db.flush()
    phone = fetch(site.domain, site.url, "phone", site.check_no)
    parsed = pageparser.parse(phone["html"], phone.get("hidden"))
    views = [("phone", phone, parsed)]
    if phone["result"] == "Opened":
        desk = fetch(site.domain, site.url, "desktop", site.check_no)
        dp = pageparser.parse(desk["html"], desk.get("hidden"))
        parsed["cloaked"] = bool(dp["text"]) and dp["title"] != parsed["title"] and pageparser.similarity(dp["dna"], parsed["dna"]) < 0.3
        if parsed["cloaked"]:
            views.append(("desktop", desk, dp))
    at = now()
    for view, got, p in views:
        path, sha = _save_shot(site, got["shot"], view, at.strftime("%Y%m%d-%H%M%S-%f"))
        db.add(Evidence(site=site, captured_at=at, url=site.url, final_url=got["final_url"], result=got["result"], http_status=got["status"], redirects=got["redirects"],
                        title=p["title"][:300], text=p["text"][:20000], view=view, path=path, sha256=sha, text_sha256=hashlib.sha256(p["text"].encode()).hexdigest() if p["text"] else ""))
    old_upi = (site.page or {}).get("upi", [])
    parsed["redirects"], parsed["result"] = phone["redirects"], phone["result"]
    site.dna = parsed.pop("dna")
    changed = (site.payment or {}).get("changed", "")
    if old_upi and parsed["upi"] and set(old_upi) != set(parsed["upi"]):
        changed = f"{', '.join(old_upi)} to {', '.join(parsed['upi'])}"
    site.page, site.payment = parsed, {"changed": changed}
    site.intel = lookup(site.domain, site.check_no)
    site.lookalike = correlate.lookalike(site.domain, parsed, list(db.scalars(select(Brand))))
    site.checked_at = at


def group_dna(db: Session, sites: list[Site]) -> None:
    """Gives sites with the same page design the same Scam DNA label."""
    limit = setting(db, "network")["dna_match"]
    groups: list[tuple[str, list[int]]] = []
    for s in sorted(sites, key=lambda s: s.id):
        if not s.dna:
            s.dna_group = ""
            continue
        hit = next((g for g, d in groups if pageparser.similarity(d, s.dna) >= limit), None)
        if not hit:
            hit = "DNA-" + hashlib.sha256(repr(s.dna).encode()).hexdigest()[:6].upper()
            groups.append((hit, s.dna))
        s.dna_group = hit


# ---------------------------------------------------------------- scoring

def mentioned(db: Session, site: Site, kind: str) -> list[str]:
    """Clues that victims gave together with this site. Useful when the page itself cannot be opened."""
    return sorted({l.indicator.value for c in site.complaints for l in c.links if l.indicator.kind == kind})


def all_sites(db: Session) -> list[Site]:
    return list(db.scalars(select(Site).order_by(Site.id).options(
        selectinload(Site.complaints).selectinload(Complaint.links).joinedload(ComplaintIndicator.indicator), selectinload(Site.flags))))


def looks_genuine(s: Site) -> bool:
    if s.trusted or s.verified_type == GENUINE:
        return True
    old = s.intel.get("created", "9999") < str(now().year - 2)
    return s.verification != "Confirmed" and old and not s.lookalike and s.blacklist.get("status") != "Confirmed Blacklisted"


def build_world(sites: list[Site]) -> World:
    w = World(by_ip=defaultdict(set), by_upi=defaultdict(set), by_dna=defaultdict(set), by_ns=defaultdict(set))
    for s in sites:
        w.by_ip[s.intel.get("ip", "")].add(s.domain)
        w.by_dna[s.dna_group].add(s.domain)
        for n in s.intel.get("ns", []):
            w.by_ns[n].add(s.domain)
        for u in s.page.get("upi", []):
            w.by_upi[u].add(s.domain)
        if looks_genuine(s):
            w.trusted.add(s.domain)
            w.shared.update([s.intel.get("ip", ""), *s.intel.get("ns", [])])
        else:
            w.suspicious.add(s.domain)
            if s.verification == "Confirmed" or s.blacklist.get("status") == "Confirmed Blacklisted":
                w.bad.add(s.domain)
    for index in (w.by_ip, w.by_dna):
        index.pop("", None)
    return w


def evaluate(case: Case, rules: list[Rule], cfg: dict, rejected: set[str] = frozenset()) -> dict:
    """Pure scoring. Adds the points of each red flag and takes away the points of each genuine sign."""
    hits, applicable = [], 0
    for r in rules:
        if not r.enabled:
            continue
        by = "rule"
        if r.custom:
            words = [k.strip() for k in r.keywords.splitlines() if k.strip()]
            found = next((k for k in words if k.lower() in case.low), "") if case.text else None
            out = None if found is None else bool(found) and f"The page contains \u201c{found}\u201d."
        else:
            out = RULES[r.code][3](case) if r.code in RULES else None
            p = case.ai.get(r.code)
            if out is False and p is not None and p >= 0.7 and not looks_genuine(case.site):
                out, by = f"The decision model is {round(p * 100)}% sure: {ai.QUESTIONS[r.code]}", get_settings().decision_model
        if out is None:
            continue
        applicable += r.group != "genuine"
        if out:
            hits.append(dict(code=r.code, group=r.group, title=r.title, points=r.points, reason=out, found_by=by))
    red = [h for h in hits if h["points"] > 0 and h["code"] not in rejected]
    against, fors = sum(h["points"] for h in red), -sum(h["points"] for h in hits if h["points"] < 0 and h["code"] not in rejected)
    score = max(0, min(100, round(100 * (against - fors) / cfg["full_website"])))
    pay = max(0, min(100, round(100 * sum(h["points"] for h in red if h["group"] == "payment") / cfg["full_payment"])))
    level = "Critical" if score >= cfg["critical"] else "High" if score >= cfg["high"] else "Medium" if score >= cfg["medium"] else "Low"
    return dict(hits=hits, applicable=applicable, red=len(red), score=score, pay=pay, level=level, against=against, fors=fors)


def payment_summary(c: Case, hits: list[dict], pay: int, changed: str) -> dict:
    codes = {h["code"] for h in hits}
    gw = c.page.get("gateway", "")
    return dict(modes=c.modes, gateway="Identified" if gw else "Not identified", gateway_domain=gw, upi=c.upi, accounts=c.page.get("accounts", []), crypto=c.page.get("crypto", []),
                beneficiary="Visible" if c.page.get("accounts") else "Not visible", anonymous="P_ANON" in codes, suspicious=any(x.startswith("P_") for x in codes),
                illegal_gateway="Yes" if "P_ILLEGAL" in codes else "No" if gw else "Requires verification", red_flags=sum(x.startswith("P_") for x in codes), score=pay, changed=changed)


def guess_type(site: Site, cats: list[Category], score: int, cfg: dict) -> dict:
    """Keyword scoring over the complaint, page and address. Used when the local LLM is off."""
    if site.trusted or (looks_genuine(site) and score < cfg["medium"]):
        return dict(website_type=GENUINE, confidence=95 if site.trusted else 75, reason="Old domain with open details and no serious red flags.")
    story = " ".join(f"{c.narrative} {c.sub_category}" for c in site.complaints).lower()
    page = (site.page.get("text", "") + " " + site.page.get("title", "")).lower()
    ranked = []
    for c in cats:
        words = [k.strip().lower() for k in c.keywords.splitlines() if k.strip()]
        ranked.append((sum(2 * (w in page) + (w in story) + 2 * (w.replace(" ", "") in site.domain) for w in words), c.website_type))
    ranked.sort(key=lambda x: -x[0])
    (a, name), (b, _) = ranked[0], ranked[1]
    if a < 2:
        return dict(website_type=UNSURE, confidence=30, reason="There is too little information to choose a type.")
    conf = min(95, round(45 + 6 * min(a, 6) + 25 * (a - b) / a) - (0 if page.strip() else 25))
    return dict(website_type=name, confidence=conf, reason=f"The words on the page and in the complaints fit \u201c{name}\u201d best.")


def site_status(s: Site, notices: set[int]) -> str:
    if s.trusted or s.verified_type == GENUINE:
        return "Whitelisted"
    if s.id in notices:
        return "Previously Actioned"
    if s.blacklist.get("status") == "Confirmed Blacklisted":
        return "Blacklisted"
    if s.watched:
        return "Under Monitoring"
    return "Previously Reported" if len(s.complaints) > 1 or s.blacklist.get("hits") else "New"


def suggest_action(s: Site) -> str:
    if s.verified_type == GENUINE or s.website_type == GENUINE:
        return "None"
    if s.verification == "Confirmed":
        return "Notice"
    return "Verify" if s.ai_unsure else {"Critical": "Block", "High": "Notice", "Medium": "Verify", "Low": "Monitor"}[s.risk_level]


def ask_ai(site: Site, options: dict[str, str]) -> None:
    """Runs the local models once per site version and stores the answers."""
    if site.trusted or not (ai.ready("chat") or ai.ready("decision")):
        return
    facts = dict(domain=site.domain, copies=site.lookalike.get("brand", ""), genuine_site=site.lookalike.get("domain", ""), domain_created=site.intel.get("created", ""),
                 page_title=site.page.get("title", ""), page_text=site.page.get("text", "")[:3000], form_asks_for=site.page.get("asks", []), payment_modes=site.page.get("modes", []),
                 complaints=[c.narrative[:500] for c in site.complaints[:3]])
    with ai.about(site.domain, f"/sites/{site.id}"):
        site.ai_answers = dict(flags=ai.ask_red_flags(facts) if site.page.get("text") else {}, type=ai.classify(facts, options) or {})


def score_all(db: Session, only: set[int] | None = None) -> None:
    """Scores every site again, because one new site can change what is known about the others."""
    from ..models import Notice

    db.flush()
    sites = all_sites(db)
    group_dna(db, sites)
    for s in sites:
        s.blacklist = correlate.blacklist(db, s.domain)
    world, cfg = build_world(sites), setting(db, "scoring")
    rules = list(db.scalars(select(Rule).order_by(Rule.position, Rule.code)))
    cats = list(db.scalars(select(Category).where(Category.enabled)))
    done = set(db.scalars(select(Notice.site_id).where(Notice.status == "Approved")))
    for s in sites:
        if only is not None and s.id not in only:
            continue
        case = Case(s, world, len(s.complaints))
        old = {f.code: f for f in s.flags}
        r = evaluate(case, rules, cfg, {c for c, f in old.items() if f.review == "Rejected"})
        keep = set()
        for h in r["hits"]:
            keep.add(h["code"])
            if f := old.get(h["code"]):
                f.group, f.title, f.points, f.reason, f.found_by = h["group"], h["title"], h["points"], h["reason"], h["found_by"]
            else:
                s.flags.append(Flag(**h))
        for code, f in old.items():
            if code not in keep:
                s.flags.remove(f)
        s.risk_score, s.payment_score, s.risk_level, s.red_flags, s.applicable = r["score"], r["pay"], r["level"], r["red"], r["applicable"]
        s.payment = payment_summary(case, r["hits"], r["pay"], (s.payment or {}).get("changed", ""))
        t = (s.ai_answers or {}).get("type") or {}
        if not t.get("website_type"):
            t = {**guess_type(s, cats, r["score"], cfg), "engine": "rules"}
        s.website_type, s.ai_confidence, s.ai_reason, s.ai_engine = t["website_type"], t["confidence"], t.get("reason", ""), t["engine"]
        s.fraud_type = next((c.fraud_type for c in cats if c.website_type == s.website_type), "")
        s.ai_unsure = s.website_type != GENUINE and (s.ai_confidence < cfg["min_confidence"] or s.website_type == UNSURE)
        s.status, s.action = site_status(s, done), suggest_action(s)
    db.flush()
