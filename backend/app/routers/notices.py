from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from .. import views
from ..db import get_db
from ..models import Notice, Site, User, now
from ..security import need
from ..services import audit, notice, pipeline
from .sites import load as load_site

router = APIRouter(prefix="/api/notices", tags=["Notices"])
EDITABLE = ("subject", "facts", "act", "provisions", "request")


def load(db: Session, id: int) -> Notice:
    n = db.get(Notice, id)
    if not n:
        raise HTTPException(404, "This notice was not found.")
    return n


@router.get("")
def listing(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notice).options(joinedload(Notice.site), joinedload(Notice.author), joinedload(Notice.decider)).order_by(Notice.id.desc()))
    return [views.notice(n) for n in rows]


@router.get("/ready")
def ready(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    """Confirmed scam sites that have no notice yet."""
    have = select(Notice.site_id)
    return [dict(id=s.id, domain=s.domain, type=s.verified_type, recipients=notice.recipients(s))
            for s in db.scalars(select(Site).where(Site.verification == "Confirmed", Site.id.not_in(have)).order_by(Site.verified_at.desc()))]


class New(BaseModel):
    site_id: int
    role: Literal["Hosting provider", "Domain registrar"] = "Hosting provider"


@router.post("", status_code=201)
def create(data: New, user: User = Depends(need("notice.draft")), db: Session = Depends(get_db)):
    s = load_site(db, data.site_id)
    if s.verification != "Confirmed":
        raise HTTPException(409, "An officer must confirm this site as a scam before a notice can be drafted.")
    to = next((r for r in notice.recipients(s) if r["role"] == data.role), None)
    if not to:
        raise HTTPException(422, f"No {data.role.lower()} was found for this site.")
    n = Notice(ref_no=notice.next_ref(db), site_id=s.id, recipient=to["name"], recipient_email=to["email"], recipient_role=to["role"], body=notice.compose(db, s, to), created_by=user.id)
    db.add(n)
    db.flush()
    audit.log(db, user, "Notice drafted", n.ref_no, s.domain)
    db.commit()
    return views.notice(n)


class Edit(BaseModel):
    subject: str = Field(min_length=3, max_length=300)
    facts: str = Field(min_length=3, max_length=5000)
    act: str = Field(min_length=3, max_length=5000)
    provisions: str = Field(min_length=3, max_length=3000)
    request: str = Field(min_length=3, max_length=3000)


@router.put("/{id}")
def edit(id: int, data: Edit, user: User = Depends(need("notice.draft")), db: Session = Depends(get_db)):
    n = load(db, id)
    if n.status not in ("Draft", "Returned"):
        raise HTTPException(409, "Only a draft can be edited.")
    n.body = {**n.body, **data.model_dump()}
    audit.log(db, user, "Notice edited", n.ref_no)
    db.commit()
    return views.notice(n)


@router.post("/{id}/submit")
def submit(id: int, user: User = Depends(need("notice.draft")), db: Session = Depends(get_db)):
    n = load(db, id)
    if n.status not in ("Draft", "Returned"):
        raise HTTPException(409, "This notice was already sent for approval.")
    n.status, n.comment = "Sent for approval", ""
    audit.log(db, user, "Notice sent for approval", n.ref_no)
    db.commit()
    return views.notice(n)


class Verdict(BaseModel):
    approve: bool
    comment: str = Field("", max_length=1000)


@router.post("/{id}/decide")
def decide(id: int, data: Verdict, user: User = Depends(need("notice.approve")), db: Session = Depends(get_db)):
    n = load(db, id)
    if n.status != "Sent for approval":
        raise HTTPException(409, "This notice is not waiting for approval.")
    if n.created_by == user.id and data.approve:
        raise HTTPException(403, "Another supervisor must approve a notice that you drafted yourself.")
    if not data.approve and not data.comment.strip():
        raise HTTPException(422, "Say what should be changed.")
    n.status, n.comment, n.decided_by, n.decided_at = "Approved" if data.approve else "Returned", data.comment.strip(), user.id, now()
    db.flush()
    db.refresh(n, ["decider"])
    audit.log(db, user, f"Notice {n.status.lower()}", n.ref_no, n.comment)
    with pipeline.busy:
        pipeline.finish(db)
    return views.notice(n)


@router.get("/{id}/file.{kind}")
def download(id: int, kind: Literal["docx", "pdf"], user: User = Depends(need("export")), db: Session = Depends(get_db)):
    n = load(db, id)
    data = notice.docx(n) if kind == "docx" else notice.pdf(n)
    audit.log(db, user, "Notice downloaded", n.ref_no, kind.upper())
    db.commit()
    mime = "application/pdf" if kind == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{n.ref_no.replace("/", "-")}.{kind}"'})
