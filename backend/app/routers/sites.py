import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .. import views
from ..config import get_settings
from ..db import get_db
from ..models import Category, Complaint, ComplaintIndicator, Evidence, Flag, Site, User, now
from ..security import need
from ..services import ai, audit, engine, export, extract, pipeline
from ..services.defaults import GENUINE

router = APIRouter(prefix="/api", tags=["Sites"])
BRIEF = (selectinload(Site.complaints), selectinload(Site.flags), selectinload(Site.evidence), joinedload(Site.network))
FULL = (selectinload(Site.complaints).options(selectinload(Complaint.links).joinedload(ComplaintIndicator.indicator), selectinload(Complaint.sites)), selectinload(Site.flags),
        selectinload(Site.evidence), joinedload(Site.network), joinedload(Site.verifier))


def load(db: Session, id: int, opts=FULL) -> Site:
    s = db.scalar(select(Site).where(Site.id == id).options(*opts).execution_options(populate_existing=True))
    if not s:
        raise HTTPException(404, "This site was not found.")
    return s


def _filters(q: str, level: str, verification: str, type: str, watched: bool | None) -> list:
    f = []
    if q := q.strip().replace("%", ""):
        f.append(or_(Site.domain.ilike(f"%{q}%"), Site.website_type.ilike(f"%{q}%"), Site.page["upi"].astext.ilike(f"%{q}%"), Site.intel["ip"].astext.ilike(f"%{q}%")))
    if level:
        f.append(Site.risk_level == level)
    if verification:
        f.append(Site.ai_unsure.is_(True) if verification == "Unsure" else Site.verification == verification)
    if type:
        f.append(Site.website_type == type)
    if watched is not None:
        f.append(Site.watched.is_(watched))
    return f


@router.get("/sites")
def listing(q: str = "", level: str = "", verification: str = "", type: str = "", watched: bool | None = None, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    f = _filters(q, level, verification, type, watched)
    rows = db.scalars(select(Site).where(*f).options(*BRIEF).order_by(case((Site.verification == "Pending", 0), else_=1), Site.risk_score.desc(), Site.id).limit(300))
    levels = dict(db.execute(select(Site.risk_level, func.count()).group_by(Site.risk_level)).all())
    return dict(items=[views.site(s) for s in rows], total=db.scalar(select(func.count(Site.id))), levels=levels,
                pending=db.scalar(select(func.count(Site.id)).where(Site.verification == "Pending", Site.trusted.is_(False), Site.risk_level != "Low")))


@router.get("/categories/names")
def names(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    return list(pipeline.options(db))


@router.get("/sites/export.{kind}")
def download(kind: Literal["csv", "xlsx"], q: str = "", level: str = "", verification: str = "", type: str = "", watched: bool | None = None, user: User = Depends(need("export")), db: Session = Depends(get_db)):
    sites = db.scalars(select(Site).where(*_filters(q, level, verification, type, watched)).options(*BRIEF).order_by(Site.risk_score.desc(), Site.id)).all()
    rows = [export.record(s) for s in sites]
    audit.log(db, user, "List downloaded", kind.upper(), f"{len(rows)} sites")
    db.commit()
    data = export.to_csv(export.HEAD, rows) if kind == "csv" else export.to_xlsx(export.HEAD, rows, "SILAMBU record")
    mime = "text/csv" if kind == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="silambu_sites_{now():%Y%m%d}.{kind}"'})


class NewSite(BaseModel):
    address: str = Field(min_length=4, max_length=500)


@router.post("/sites", status_code=201)
def add(data: NewSite, user: User = Depends(need("complaint.upload")), db: Session = Depends(get_db)):
    """An officer can check any address without a complaint."""
    found = [c["value"] for c in extract.from_text(data.address) if c["kind"] == "website"]
    domain = found[0] if found else re.sub(r"^https?://", "", data.address.strip().lower()).split("/")[0]
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}", domain):
        raise HTTPException(422, "Type a website address, for example shop-offer.example.")
    with pipeline.busy:
        s, fresh = pipeline.get_or_add_site(db, domain, "officer")
        if fresh:
            engine.inspect(db, s)
            engine.ask_ai(s, pipeline.options(db))
            audit.log(db, user, "Site added", domain)
            pipeline.finish(db)
    return dict(id=s.id, fresh=fresh)


@router.get("/sites/{id}")
def one(id: int, user: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    return views.site_full(db, load(db, id), user)


class Review(BaseModel):
    review: Literal["Pending", "Confirmed", "Rejected"]


@router.patch("/flags/{id}")
def review_flag(id: int, data: Review, user: User = Depends(need("site.verify")), db: Session = Depends(get_db)):
    f = db.get(Flag, id)
    if not f:
        raise HTTPException(404, "This reason was not found.")
    f.review = data.review
    audit.log(db, user, f"Reason marked {data.review.lower()}", f.site.domain, f.title)
    db.flush()
    engine.score_all(db)
    db.commit()
    return views.site_full(db, load(db, f.site_id), user)


class Decision(BaseModel):
    decision: Literal["Confirmed", "Rejected", "Deferred"]
    type: str = Field("", max_length=120)
    remarks: str = Field("", max_length=2000)
    seconds: int | None = Field(None, ge=0, le=86400)


@router.post("/sites/{id}/decision")
def decide(id: int, data: Decision, user: User = Depends(need("site.verify")), db: Session = Depends(get_db)):
    """Confirm (the type may be corrected), reject as genuine, or leave for later."""
    s = load(db, id)
    if data.decision == "Confirmed":
        kind = data.type or s.website_type
        if kind == GENUINE or not db.scalar(select(Category.id).where(Category.website_type == kind)):
            raise HTTPException(422, "Choose the type of fraud before you confirm.")
        s.verified_type = kind
    else:
        s.verified_type = GENUINE if data.decision == "Rejected" else ""
    if data.decision != "Confirmed" and not data.remarks.strip():
        raise HTTPException(422, "Add a short remark, so that the next officer knows why.")
    s.verification, s.remarks, s.verified_by, s.verified_at = data.decision, data.remarks.strip(), user.id, now()
    if data.decision == "Rejected":
        s.watched = False
    if data.seconds is not None and data.decision != "Deferred":
        s.review_seconds = data.seconds
    corrected = f" (the AI said: {s.website_type})" if data.decision == "Confirmed" and s.verified_type != s.website_type else ""
    audit.log(db, user, {"Confirmed": "Scam confirmed", "Rejected": "Marked genuine", "Deferred": "Left for later"}[data.decision], s.domain, f"{s.verified_type}{corrected}. {s.remarks}".strip(". "))
    with pipeline.busy:
        pipeline.finish(db)
    return views.site_full(db, load(db, id), user)


class Watch(BaseModel):
    watched: bool


@router.post("/sites/{id}/watch")
def watch(id: int, data: Watch, user: User = Depends(need("monitor.run")), db: Session = Depends(get_db)):
    s = load(db, id)
    s.watched = data.watched
    audit.log(db, user, "Added to watch list" if data.watched else "Removed from watch list", s.domain)
    engine.score_all(db, {s.id})
    db.commit()
    return views.site_full(db, load(db, id), user)


@router.post("/sites/{id}/ask-ai")
def ask_again(id: int, user: User = Depends(need("site.verify")), db: Session = Depends(get_db)):
    if not (ai.ready("chat") or ai.ready("decision")):
        raise HTTPException(503, "The AI models are not ready. Start Ollama and pull the models, then try again.")
    s = load(db, id)
    engine.ask_ai(s, pipeline.options(db))
    audit.log(db, user, "AI check run", s.domain, s.ai_engine)
    engine.score_all(db)
    db.commit()
    return views.site_full(db, load(db, id), user)


@router.get("/sites/{id}/pack")
def pack(id: int, user: User = Depends(need("export")), db: Session = Depends(get_db)):
    s = load(db, id)
    audit.log(db, user, "Evidence pack downloaded", s.domain)
    db.commit()
    return Response(export.evidence_pack(s), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="evidence_{s.domain}.zip"'})


@router.get("/sites/{id}/genuine.png")
def genuine(id: int, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    path = views.genuine_picture(load(db, id, ()).lookalike.get("domain", ""))
    if not path:
        raise HTTPException(404, "There is no picture of the genuine site.")
    return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})


@router.get("/evidence/{id}.png")
def picture(id: int, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    e = db.get(Evidence, id)
    path = get_settings().storage_dir / e.path if e and e.path else None
    if not path or not path.exists():
        raise HTTPException(404, "There is no picture for this check.")
    return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})
