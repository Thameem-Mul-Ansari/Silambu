"""Knowledge graph, regional radar, AI activity and Ask SILAMBU."""
import json
import logging
import threading
from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import SessionLocal, get_db
from ..models import AiRun, Complaint, ComplaintIndicator, Flag, Network, Site, User
from ..security import need
from ..services import ai, assistant, audit, engine, knowledge, pipeline

router = APIRouter(prefix="/api", tags=["Assistant"])
log = logging.getLogger("silambu")


# ---------------------------------------------------------------- knowledge graph

@router.get("/graph")
def graph(network: int | None = None, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    if network is not None and not db.get(Network, network):
        raise HTTPException(404, "This network was not found.")
    return knowledge.view(db, network)


class Pair(BaseModel):
    a: str = Field(min_length=3, max_length=600)
    b: str = Field(default="", max_length=600)
    language: Literal["English", "Tamil"] = "English"
    simple: bool = False  # true asks the local model to rephrase the facts


@router.post("/graph/explain")
def explain(data: Pair, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    r = knowledge.explain(db, data.a, data.b)
    if not r:
        raise HTTPException(404, "This item is not in the graph any more. Load the page again.")
    return dict(r, **(knowledge.in_simple_words(r, data.language) if data.simple else dict(text=" ".join(r["facts"]), engine="rules")))


# ---------------------------------------------------------------- radar

@router.get("/regions")
def regions(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    """Counts for each district, day, kind of fraud and network. The page adds them up for the chosen dates."""
    rows: Counter = Counter()
    lost: Counter = Counter()
    undated = 0
    for c in db.scalars(select(Complaint).options(selectinload(Complaint.sites).joinedload(Site.network))):
        if not c.reported_on:
            undated += 1
            continue
        s = max((s for s in c.sites if s.risk_level != "Low"), key=lambda s: s.risk_score, default=None)
        key = (c.district or "Not given", c.reported_on.isoformat(), s.fraud_type if s and s.fraud_type else "No scam website found", s.network_id if s else None, s.network.name if s and s.network else "")
        rows[key] += 1
        lost[key] += c.amount
    return dict(rows=[dict(district=k[0], day=k[1], kind=k[2], network_id=k[3], network=k[4], complaints=n, lost=lost[k]) for k, n in sorted(rows.items(), key=lambda x: x[0][:3])], undated=undated)


# ---------------------------------------------------------------- AI activity

_job = dict(running=False, done=0, total=0, error="")
_job_lock = threading.Lock()


def _waiting(db: Session) -> list[tuple[int, str]]:
    q = select(Site.id, Site.domain).where(Site.trusted.is_(False), Site.ai_engine == "rules", Site.risk_level != "Low", Site.verification == "Pending").order_by(Site.risk_score.desc())
    return [tuple(r) for r in db.execute(q)]


@router.get("/ai/activity")
def activity(task: str = "", _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    q = select(AiRun).order_by(AiRun.id.desc()).limit(80)
    runs = db.scalars(q.where(AiRun.task == task) if task else q)
    totals = {t: dict(runs=n, failed=n - ok, seconds=round(ms / 1000 / n, 1)) for t, n, ok, ms in
              db.execute(select(AiRun.task, func.count(), func.count().filter(AiRun.ok), func.sum(AiRun.ms)).group_by(AiRun.task))}
    by_ai = select(func.count()).select_from(ComplaintIndicator)
    return dict(runs=[dict(id=r.id, at=r.at, task=r.task, model=r.model, subject=r.subject, link=r.link, read=r.read, answer=r.answer, ok=r.ok, ms=r.ms) for r in runs], totals=totals,
                effect=dict(clues=db.scalar(by_ai), ai_clues=db.scalar(by_ai.where(ComplaintIndicator.found_by == "ai")), sites=db.scalar(select(func.count(Site.id)).where(Site.trusted.is_(False))),
                            ai_sites=db.scalar(select(func.count(Site.id)).where(Site.ai_engine != "rules")), ai_flags=db.scalar(select(func.count(Flag.id)).where(Flag.found_by != "rule")),
                            unsure=db.scalar(select(func.count(Site.id)).where(Site.ai_unsure, Site.ai_engine != "rules"))),
                waiting=len(_waiting(db)), job=_job)


def _run_all(sites: list[tuple[int, str]]) -> None:
    try:
        for id, domain in sites:
            with SessionLocal() as db:
                s = db.get(Site, id)
                if s and s.domain == domain:  # the sample data may have been reset meanwhile
                    engine.ask_ai(s, pipeline.options(db))
                    answers = s.ai_answers
                    db.rollback()
                    with pipeline.busy:  # the slow model call above does not hold up other officers
                        s = db.get(Site, id)
                        if s and s.domain == domain:
                            s.ai_answers = answers
                            engine.score_all(db)
                            db.commit()
            _job["done"] += 1
    except Exception as e:
        log.exception("The AI check stopped")
        _job["error"] = f"The AI check stopped ({type(e).__name__}). The server log has the details."
    finally:
        _job["running"] = False


@router.post("/ai/run", status_code=202)
def run(user: User = Depends(need("site.verify")), db: Session = Depends(get_db)):
    """Asks the models about every risky website that so far has only a suggestion from the rules."""
    if not (ai.status(True)["models"]["chat"]["ready"] or ai.ready("decision")):
        raise HTTPException(503, "The AI models are not ready. Start Ollama and pull the models, then try again.")
    sites = _waiting(db)
    with _job_lock:
        if _job["running"]:
            raise HTTPException(409, "The AI check is already running.")
        _job.update(running=bool(sites), done=0, total=len(sites), error="")
    if sites:
        audit.log(db, user, "AI check run", f"{len(sites)} websites")
        db.commit()
        threading.Thread(target=_run_all, args=(sites,), daemon=True).start()
    return _job


# ---------------------------------------------------------------- Ask SILAMBU

class Turn(BaseModel):
    who: Literal["officer", "silambu"]
    text: str = Field(max_length=4000)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=600)
    history: list[Turn] = Field(default=[], max_length=12)


@router.post("/chat")
def chat(data: Question, _: User = Depends(need("case.read"))):
    """Sends one JSON object per line: each step while it happens, then the answer."""
    past = [dict(who=t.who, text=t.text[:500]) for t in data.history[-4:]]

    def lines():
        try:
            for x in assistant.ask(data.question.strip(), past):
                yield json.dumps(x, ensure_ascii=False) + "\n"
        except Exception:
            log.exception("The question failed")
            yield json.dumps(dict(type="error", text="Something went wrong while answering. Try again.")) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")
