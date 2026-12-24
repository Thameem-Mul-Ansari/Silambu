"""Runs a daily file through the steps the officer sees on screen."""
import logging
import threading

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import db as database
from ..db import SessionLocal
from ..models import Batch, Brand, Category, Complaint, ComplaintIndicator, Indicator, Network, Site
from . import ai, audit, engine, extract, intake, network

log = logging.getLogger("silambu")
STEPS = ["read", "match", "open", "check", "score"]
busy = threading.RLock()  # one change to the graph at a time keeps the networks consistent


def _progress(db: Session, b: Batch, step: str, done: int, total: int, **stats) -> None:
    b.step, b.done, b.total, b.stats = step, done, total, {**b.stats, **stats}
    db.commit()


def _add_clue(db: Session, c: Complaint, clue: dict, by: str, seen: set) -> None:
    key = (clue["kind"], clue["value"][:500])
    if key in seen:
        return
    seen.add(key)
    ind = db.scalar(select(Indicator).where(Indicator.kind == key[0], Indicator.value == key[1]))
    if not ind:
        ind = Indicator(kind=key[0], value=key[1])
        db.add(ind)
        db.flush()
    c.links.append(ComplaintIndicator(indicator=ind, found_by=by, snippet=clue.get("snippet", "")[:300]))


def read_complaint(db: Session, c: Complaint) -> list[str]:
    seen: set = set()
    c.language = extract.language(c.narrative)
    for clue in extract.from_text(c.narrative):
        _add_clue(db, c, clue, "pattern", seen)
    for clue in extract.from_fields(c.suspect):
        _add_clue(db, c, clue, "field", seen)
    with ai.about(f"Complaint {c.ack_no}", f"/complaints?q={c.ack_no}"):
        proposed = ai.find_clues(c.narrative)
    known = {v.lower() for _, v in seen}
    for clue in extract.keep_real(proposed, c.narrative):
        if clue["value"].lower() in known:  # the model often calls a UPI ID an email address
            continue
        _add_clue(db, c, clue, "ai", seen)
    return [v for k, v in seen if k == "website"]


def get_or_add_site(db: Session, domain: str, source: str = "complaint") -> tuple[Site, bool]:
    s = db.scalar(select(Site).where(Site.domain == domain))
    if s:
        return s, False
    brand = db.scalar(select(Brand).where(Brand.domain == domain))
    s = Site(domain=domain, url=f"https://{domain}/", source=source, trusted=bool(brand), intel={}, page={}, payment={}, blacklist={}, lookalike={}, ai_answers={}, dna=[], check_no=0)
    db.add(s)
    db.flush()
    return s, True


def options(db: Session) -> dict[str, str]:
    """Each website type with its fraud type and a few typical words."""
    rows = db.scalars(select(Category).where(Category.enabled).order_by(Category.id))
    return {c.website_type: "; ".join(x for x in (c.fraud_type, ", ".join(k.strip() for k in c.keywords.splitlines()[:8] if k.strip())) if x) for c in rows}


def process(batch_id: int, rows: list[dict], use_ai: bool = True) -> None:
    with busy, SessionLocal() as db, ai.paused(not use_ai):
        b = db.get(Batch, batch_id)
        try:
            b.status = "running"
            have = set(db.scalars(select(Complaint.ack_no).where(Complaint.ack_no.in_([r["ack_no"] for r in rows]))))
            new_rows = list({r["ack_no"]: r for r in rows if r["ack_no"] not in have}.values())
            _progress(db, b, "read", 0, len(new_rows), complaints=len(new_rows), repeated=len(rows) - len(new_rows))
            fresh, pairs = [], []
            for i, r in enumerate(new_rows, 1):
                c = Complaint(batch_id=b.id, **r)
                db.add(c)
                db.flush()
                pairs += [(c, d) for d in read_complaint(db, c)]
                fresh.append(c)
                _progress(db, b, "read", i, len(new_rows), clues=b.stats.get("clues", 0) + len(c.links))

            _progress(db, b, "match", 0, 1)
            refresh_vectors(db)
            with ai.about(b.filename, "/complaints"):
                vectors, name = ai.embed([c.narrative for c in fresh])
            for c, v in zip(fresh, vectors):
                c.embedding, c.embed_engine = v, name
            new_sites, touched = [], set()
            for c, d in pairs:
                s, added = get_or_add_site(db, d)
                if c not in s.complaints:
                    s.complaints.append(c)
                touched.add(s.id)
                if added:
                    new_sites.append(s)
            _progress(db, b, "match", 1, 1, sites=len(touched), new_sites=len(new_sites), known_sites=len(touched) - len(new_sites))

            for i, s in enumerate(new_sites, 1):
                engine.inspect(db, s)
                failed = s.page.get("result") != "Opened"
                _progress(db, b, "open", i, len(new_sites), opened=b.stats.get("opened", 0) + (not failed), failed=b.stats.get("failed", 0) + failed)
            opts = options(db)
            for i, s in enumerate(new_sites, 1):
                engine.ask_ai(s, opts)
                _progress(db, b, "check", i, len(new_sites))

            _progress(db, b, "score", 0, 1)
            finish(db)
            high = sum(s.risk_level in ("High", "Critical") for s in db.scalars(select(Site).where(Site.id.in_(touched))))
            b.status = "done"
            audit.log(db, "SILAMBU", "File processed", b.filename, f"{len(fresh)} complaints, {len(new_sites)} new sites")
            _progress(db, b, "score", 1, 1, risky=high, networks=len(db.scalars(select(Network.id)).all()))
        except Exception as e:
            log.exception("Batch %s failed", batch_id)
            db.rollback()
            b = db.get(Batch, batch_id)
            b.status, b.error = "failed", f"Stopped at the \u201c{b.step}\u201d step: {type(e).__name__}. The server log has the details."
            db.commit()


def finish(db: Session) -> None:
    """Networks depend on Scam DNA, so score first, then link the sites. New high-risk sites go on the watch list."""
    engine.score_all(db)
    network.rebuild(db)
    for s in db.scalars(select(Site).where(Site.check_no == 0, Site.risk_level.in_(("High", "Critical")), Site.watched.is_(False), Site.verification == "Pending")):
        s.watched = True
    engine.score_all(db)
    db.commit()


def start(batch_id: int, rows: list[dict]) -> None:
    threading.Thread(target=process, args=(batch_id, rows), daemon=True).start()


def refresh_vectors(db: Session) -> None:
    """Vectors from two different models cannot be compared, so older complaints are read again when the model changes."""
    name = ai.embedder()
    old = list(db.scalars(select(Complaint).where(Complaint.embed_engine != name, Complaint.embedding.is_not(None))))
    if old:
        vectors, used = ai.embed([c.narrative for c in old])
        for c, v in zip(old, vectors):
            c.embedding, c.embed_engine = v, used


def similar_complaints(db: Session, c: Complaint, limit: int = 5) -> list[tuple[Complaint, float]]:
    if not c.embedding:
        return []
    if database.has_pgvector:
        rows = db.execute(text("SELECT id, 1 - ((embedding::vector) <=> (CAST(:v AS double precision[])::vector)) AS s FROM complaints WHERE id <> :i AND embed_engine = :e "
                               "AND embedding IS NOT NULL ORDER BY s DESC LIMIT :n"), dict(v=c.embedding, i=c.id, e=c.embed_engine, n=limit)).all()
    else:
        others = db.execute(select(Complaint.id, Complaint.embedding).where(Complaint.id != c.id, Complaint.embed_engine == c.embed_engine, Complaint.embedding.is_not(None))).all()
        rows = sorted(((i, sum(a * b for a, b in zip(v, c.embedding))) for i, v in others), key=lambda r: -r[1])[:limit]
    return [(db.get(Complaint, i), float(s)) for i, s in rows]


__all__ = ["process", "start", "finish", "similar_complaints", "intake", "STEPS"]
