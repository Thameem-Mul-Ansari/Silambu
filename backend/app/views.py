"""Turns database rows into JSON for the interface. Victim details are masked here, in one place."""
from sqlalchemy.orm import Session, object_session

from .config import get_settings
from .models import Alert, Batch, Complaint, Evidence, HuntCandidate, Network, Notice, Site, User
from .security import can, permissions_for
from .services import engine, network


def mask(value: str, keep: int = 2) -> str:
    return value[:keep] + "\u2022" * max(3, len(value) - keep) if value else ""


def user(u: User) -> dict:
    return dict(id=u.id, email=u.email, name=u.name, rank=u.rank, role=u.role, active=u.active, permissions=permissions_for(u.role))


def batch(b: Batch) -> dict:
    return dict(id=b.id, filename=b.filename, created_at=b.created_at, status=b.status, step=b.step, done=b.done, total=b.total, stats=b.stats, error=b.error)


def complaint(c: Complaint, who: User) -> dict:
    full = can(who, "pii.read")
    known = {l.indicator.value for l in c.links if l.indicator.kind != "handle"}  # "@name" is one clue, even when it was found twice
    return dict(id=c.id, ack_no=c.ack_no, category=c.category, sub_category=c.sub_category, reported_on=c.reported_on, district=c.district, police_station=c.police_station,
                complainant=c.complainant if full else mask(c.complainant, 1), complainant_mobile=c.complainant_mobile if full else mask(c.complainant_mobile), masked=not full,
                amount=c.amount, narrative=c.narrative, language=c.language,
                clues=[dict(kind=l.indicator.kind, value=l.indicator.value, found_by=l.found_by, snippet=l.snippet) for l in c.links if l.indicator.kind != "handle" or l.indicator.value not in known],
                sites=[dict(id=s.id, domain=s.domain, risk=s.risk_score, level=s.risk_level) for s in c.sites])


def payment_ids(s: Site) -> list[str]:
    """The UPI IDs on the page. When the page did not open, the ones that victims wrote in their complaints."""
    return s.page.get("upi") or engine.mentioned(object_session(s), s, "upi")


def picture(s: Site) -> int | None:
    return next((e.id for e in s.evidence if e.path and e.view == "phone"), None)


def site(s: Site) -> dict:
    return dict(id=s.id, domain=s.domain, url=s.url, status=s.status, source=s.source, trusted=s.trusted, watched=s.watched, risk=s.risk_score, level=s.risk_level, payment_risk=s.payment_score,
                red_flags=s.red_flags, type=s.website_type, fraud=s.fraud_type, confidence=s.ai_confidence, unsure=s.ai_unsure, action=s.action, verification=s.verification,
                verified_type=s.verified_type, network_id=s.network_id, network=s.network.name if s.network else "", reports=len(s.complaints), lost=sum(c.amount for c in s.complaints),
                trap=bool(s.page.get("ai_trap")), copies=s.lookalike.get("brand", ""), result=s.page.get("result", ""), checked_at=s.checked_at,
                beads=[f.points for f in s.flags if f.review != "Rejected"], shot=picture(s), upi=payment_ids(s))


def evidence(e: Evidence, ok: bool | None) -> dict:
    return dict(id=e.id, captured_at=e.captured_at, url=e.url, final_url=e.final_url, result=e.result, http_status=e.http_status, redirects=e.redirects, title=e.title, view=e.view,
                sha256=e.sha256, has_picture=bool(e.path), unchanged=ok)


def site_full(db: Session, s: Site, who: User) -> dict:
    from .services import export

    pictures = [evidence(e, export.check_file(e)) for e in s.evidence]
    genuine = s.lookalike.get("domain", "")
    page = {k: v for k, v in s.page.items() if k != "text"}
    return dict(site(s), reason=s.ai_reason, engine=s.ai_engine, remarks=s.remarks, applicable=s.applicable, verified_by=s.verifier.name if s.verifier else "", verified_at=s.verified_at,
                flags=[dict(id=f.id, code=f.code, group=f.group, title=f.title, points=f.points, reason=f.reason, found_by=f.found_by, review=f.review) for f in sorted(s.flags, key=lambda f: -abs(f.points))],
                intel=s.intel, page=page, text=s.page.get("text", "")[:4000], payment=s.payment, blacklist=s.blacklist, lookalike=s.lookalike, dna_group=s.dna_group, dna=s.dna,
                evidence=pictures, genuine_shot=bool(genuine and genuine_picture(genuine)), complaints=[complaint(c, who) for c in s.complaints], ai_ran=bool((s.ai_answers or {}).get("flags")),
                scale=engine.setting(db, "scoring"))


def genuine_picture(domain: str):
    path = engine.SHOTS / f"{domain}.png"
    return path if get_settings().is_mock and path.exists() else None


def candidate(c: HuntCandidate) -> dict:
    return dict(id=c.id, domain=c.domain, clues=c.clues, status=c.status, found_at=c.found_at, upi=next((x["value"] for x in c.clues if x["kind"] == "upi"), ""), has_picture=bool(genuine_picture(c.domain)))


def net(n: Network) -> dict:
    return dict(id=n.id, name=n.name, hunted_at=n.hunted_at, count=network.count(n), lost=sum(c.amount for s in n.sites for c in s.complaints), risk=max((s.risk_score for s in n.sites), default=0),
                sites=[dict(id=s.id, domain=s.domain, source=s.source, risk=s.risk_score) for s in n.sites])


def notice(n: Notice) -> dict:
    return dict(id=n.id, ref_no=n.ref_no, site_id=n.site_id, domain=n.site.domain, recipient=n.recipient, recipient_email=n.recipient_email, recipient_role=n.recipient_role, body=n.body,
                status=n.status, comment=n.comment, author=n.author.name, created_by=n.created_by, created_at=n.created_at, decider=n.decider.name if n.decider else "", decided_at=n.decided_at)


def alert(a: Alert) -> dict:
    return dict(id=a.id, at=a.at, site_id=a.site_id, domain=a.site.domain, field=a.field, old=a.old, new=a.new, important=a.important, seen=a.seen)
