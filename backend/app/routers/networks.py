from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import views
from ..db import get_db
from ..models import HuntCandidate, Network, Site, User
from ..security import need
from ..services import audit, engine, network, pipeline

router = APIRouter(prefix="/api/networks", tags=["Networks"])


def load(db: Session, id: int) -> Network:
    n = db.scalar(select(Network).where(Network.id == id).options(selectinload(Network.sites).selectinload(Site.complaints)).execution_options(populate_existing=True))
    if not n:
        raise HTTPException(404, "This network was not found.")
    return n


def full(db: Session, id: int) -> dict:
    n = load(db, id)
    c = db.scalars(select(HuntCandidate).where(HuntCandidate.network_id == id).order_by(HuntCandidate.domain)).all()
    order = {"proposed": 0, "weak": 1, "confirmed": 2, "rejected": 3}
    return dict(views.net(n), graph=network.graph(db, n), plan=network.plan(db, n), words=network.search_words(n), candidates=[views.candidate(x) for x in sorted(c, key=lambda x: (order[x.status], -len(x.clues)))])


@router.get("")
def listing(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Network).options(selectinload(Network.sites).selectinload(Site.complaints)))
    return sorted((views.net(n) for n in rows), key=lambda n: -len(n["sites"]))


@router.get("/{id}")
def one(id: int, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    return full(db, id)


class Name(BaseModel):
    name: str = Field(min_length=2, max_length=160)


@router.patch("/{id}")
def rename(id: int, data: Name, user: User = Depends(need("network.hunt")), db: Session = Depends(get_db)):
    n = load(db, id)
    audit.log(db, user, "Network renamed", n.name, data.name)
    n.name = data.name.strip()
    db.commit()
    return full(db, id)


@router.post("/{id}/hunt")
def hunt(id: int, user: User = Depends(need("network.hunt")), db: Session = Depends(get_db)):
    with pipeline.busy:
        n = load(db, id)
        r = network.hunt(db, n)
        audit.log(db, user, "Hunt run", n.name, f"{r['searched']} addresses checked with the words {', '.join(r['words'])}")
        db.commit()
    return dict(full(db, id), hunt=dict(words=r["words"], searched=r["searched"], already_known=r["already_known"]))


class Choice(BaseModel):
    decision: Literal["confirmed", "rejected"]


@router.post("/{id}/candidates/{cid}")
def decide(id: int, cid: int, data: Choice, user: User = Depends(need("network.hunt")), db: Session = Depends(get_db)):
    c = db.get(HuntCandidate, cid)
    if not c or c.network_id != id:
        raise HTTPException(404, "This site was not found.")
    with pipeline.busy:
        c.status = data.decision
        audit.log(db, user, "Hunted site confirmed" if data.decision == "confirmed" else "Hunted site rejected", c.domain, ", ".join(x["label"] for x in c.clues))
        if data.decision == "confirmed":
            s, fresh = pipeline.get_or_add_site(db, c.domain, "hunt")
            if fresh:
                engine.inspect(db, s)
                engine.ask_ai(s, pipeline.options(db))
            pipeline.finish(db)
        db.commit()
        new_id = c.network_id
    return full(db, new_id)


@router.get("/candidates/{cid}.png")
def candidate_picture(cid: int, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    """Sample data only. With real websites, the picture is taken when an officer confirms the link."""
    c = db.get(HuntCandidate, cid)
    path = views.genuine_picture(c.domain) if c else None
    if not path:
        raise HTTPException(404, "There is no picture of this website yet.")
    return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})


class Points(BaseModel):
    points: list[str] = Field(max_length=60)


@router.post("/{id}/simulate")
def simulate(id: int, data: Points, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    return network.simulate(db, load(db, id), data.points)
