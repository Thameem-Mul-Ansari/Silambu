"""Home page, watch list and the honest scoreboard."""
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .. import views
from ..config import get_settings
from ..db import get_db
from ..models import Alert, Complaint, Evidence, HuntCandidate, Network, Notice, Site, User
from ..security import need
from ..services import ai, monitor, scoreboard

router = APIRouter(prefix="/api", tags=["Work"])


@router.get("/overview")
def overview(user: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    sites = db.scalars(select(Site).options(selectinload(Site.complaints), selectinload(Site.flags), selectinload(Site.evidence), joinedload(Site.network)).order_by(Site.risk_score.desc())).unique().all()
    nets = [views.net(n) for n in db.scalars(select(Network).options(selectinload(Network.sites).selectinload(Site.complaints)))]
    scams = [s for s in sites if not s.trusted and s.risk_level != "Low" and s.verification != "Rejected"]
    days = db.execute(select(Complaint.reported_on, func.count(), func.sum(Complaint.amount)).where(Complaint.reported_on.is_not(None)).group_by(Complaint.reported_on).order_by(Complaint.reported_on)).all()
    waiting = [s for s in sites if s.verification == "Pending" and not s.trusted and s.risk_level != "Low"]
    return dict(sites=[views.site(s) for s in sites], networks=sorted(nets, key=lambda n: -len(n["sites"])),
                numbers=dict(complaints=db.scalar(select(func.count(Complaint.id))), lost=db.scalar(select(func.coalesce(func.sum(Complaint.amount), 0))), scams=len(scams), networks=len(nets),
                             unseen=sum(n["count"]["left"] for n in nets), waiting=len(waiting), unsure=sum(s.ai_unsure for s in waiting),
                             confirmed=sum(s.verification == "Confirmed" for s in sites), evidence=db.scalar(select(func.count(Evidence.id)).where(Evidence.sha256 != "")),
                             traps=sum(bool(s.page.get("ai_trap")) for s in sites)),
                tasks=dict(verify=len(waiting), proposed=db.scalar(select(func.count(HuntCandidate.id)).where(HuntCandidate.status == "proposed")),
                           not_hunted=sum(1 for n in nets if not n["hunted_at"]), approve=db.scalar(select(func.count(Notice.id)).where(Notice.status == "Sent for approval")),
                           returned=db.scalar(select(func.count(Notice.id)).where(Notice.status == "Returned", Notice.created_by == user.id)), alerts=db.scalar(select(func.count(Alert.id)).where(Alert.seen.is_(False)))),
                days=[dict(day=d, complaints=n, lost=a) for d, n, a in days], kinds=Counter(s.fraud_type for s in scams if s.fraud_type).most_common(6),
                districts=[list(x) for x in db.execute(select(Complaint.district, func.count()).group_by(Complaint.district).order_by(func.count().desc()).limit(8)).all()])


@router.get("/ai")
def ai_status(refresh: bool = False, _: User = Depends(need("case.read"))):
    s = get_settings()
    return dict(ai.status(refresh), mode="mock" if s.is_mock else "live")


@router.get("/alerts")
def alerts(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Alert).options(joinedload(Alert.site)).order_by(Alert.id.desc()).limit(200))
    return dict(items=[views.alert(a) for a in rows], watched=db.scalar(select(func.count(Site.id)).where(Site.watched)), minutes=get_settings().monitor_minutes)


@router.post("/alerts/check")
def check(user: User = Depends(need("monitor.run")), db: Session = Depends(get_db)):
    return monitor.run(db, user)


class Seen(BaseModel):
    ids: list[int] = []


@router.post("/alerts/seen", status_code=204)
def seen(data: Seen, _: User = Depends(need("monitor.run")), db: Session = Depends(get_db)):
    q = select(Alert).where(Alert.seen.is_(False))
    for a in db.scalars(q.where(Alert.id.in_(data.ids)) if data.ids else q):
        a.seen = True
    db.commit()


@router.get("/scoreboard")
def board(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    if not get_settings().is_mock:
        raise HTTPException(404, "The scoreboard needs the sample data, because it compares SILAMBU with known answers.")
    return dict(detection=scoreboard.detection(db), languages=scoreboard.languages(), count=scoreboard.hide_and_reveal(), linking=scoreboard.linking(db), review=scoreboard.review_time(db))
