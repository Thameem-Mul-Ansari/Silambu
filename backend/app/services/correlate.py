"""Compares a domain with genuine brands, blacklists and earlier cases."""
import re

from rapidfuzz.distance import DamerauLevenshtein
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..models import BlacklistEntry, BlacklistSource, Brand

_SWAPS = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a"})
# Second-level endings such as .co.in count as one ending.
_TWO_PART = {"co.in", "gov.in", "nic.in", "org.in", "net.in", "ac.in", "res.in", "co.uk", "com.au"}


def split(domain: str) -> tuple[str, str]:
    parts = domain.split(".")
    n = 2 if ".".join(parts[-2:]) in _TWO_PART and len(parts) > 2 else 1
    return (parts[-n - 1] if len(parts) > n else parts[0]), ".".join(parts[-n:])


def plain(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.translate(_SWAPS).replace("rn", "m"))


def compare(a: str, b: str) -> str:
    """How domain a imitates domain b, or an empty string."""
    (na, ta), (nb, tb) = split(a), split(b)
    if a == b:
        return ""
    if na == nb and ta != tb:
        return "Same name with a different ending"
    pa, pb = plain(na), plain(nb)
    if pa == pb:
        return "Look-alike letters or an added hyphen"
    if len(pb) >= 6 and DamerauLevenshtein.distance(pa, pb) <= (2 if len(pb) > 9 else 1):
        return "Small spelling change"
    if len(pb) >= 6 and pb in pa:
        return "Uses the full brand name"
    return ""


def lookalike(domain: str, page: dict, brands: list[Brand]) -> dict:
    name = plain(split(domain)[0])
    words = (page.get("title", "") + " " + page.get("text", "")[:400]).lower()
    best: dict = {}
    for b in brands:
        if b.domain == domain:
            return {}
        how = compare(domain, b.domain)
        aliases = [a.strip().lower() for a in b.aliases.splitlines() if a.strip()]
        in_name = next((a for a in aliases if len(plain(a)) >= 3 and plain(a) in name), "")
        on_page = b.name.lower() in words or any(len(a) > 5 and a in words for a in aliases)
        if how or in_name:
            return dict(brand=b.name, domain=b.domain, kind=b.kind, how=how or f"Uses the brand's short name \u201c{in_name}\u201d", on_page=on_page, in_domain=True)
        if on_page and not best:
            best = dict(brand=b.name, domain=b.domain, kind=b.kind, how="Shows the brand's name on the page", on_page=True, in_domain=False)
    return best


def blacklist(db: Session, domain: str) -> dict:
    if not db.scalar(select(BlacklistSource.id).where(BlacklistSource.enabled).limit(1)):
        return dict(status="Unknown", hits=[])
    rows = db.scalars(select(BlacklistEntry).join(BlacklistSource).options(joinedload(BlacklistEntry.source))
                      .where(BlacklistEntry.domain == domain, BlacklistSource.enabled)).all()
    hits = sorted((dict(source=e.source.name, reliability=e.source.reliability, reason=e.reason, listed_on=e.listed_on.isoformat() if e.listed_on else "",
                        action=e.action_taken) for e in rows), key=lambda h: -h["reliability"])
    top = hits[0]["reliability"] if hits else 0
    return dict(status="Not Found" if not hits else "Confirmed Blacklisted" if top >= 80 else "Reported" if top >= 50 else "Suspected", hits=hits)
