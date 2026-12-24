import re
import secrets
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import views
from ..config import get_settings
from ..db import get_db
from ..models import AuditLog, BlacklistEntry, BlacklistSource, Category, Rule, Setting, User
from ..security import PERMISSIONS, ROLES, hash_password, need
from ..services import audit, engine, pipeline, seed
from ..services.defaults import SETTINGS

router = APIRouter(prefix="/api", tags=["Settings"])


def rescore(db: Session) -> None:
    with pipeline.busy:
        pipeline.finish(db)


# ---------------------------------------------------------------- rules and settings

@router.get("/settings")
def settings(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    return dict(values={k: engine.setting(db, k) for k in SETTINGS},
                rules=[dict(code=r.code, group=r.group, title=r.title, points=r.points, enabled=r.enabled, custom=r.custom, keywords=r.keywords) for r in db.scalars(select(Rule).order_by(Rule.position, Rule.code))],
                categories=[dict(id=c.id, website_type=c.website_type, fraud_type=c.fraud_type, keywords=c.keywords, justification=c.justification, provisions=c.provisions, enabled=c.enabled)
                            for c in db.scalars(select(Category).order_by(Category.id))],
                blacklists=[dict(id=b.id, name=b.name, reliability=b.reliability, enabled=b.enabled, entries=[dict(id=e.id, domain=e.domain, reason=e.reason, listed_on=e.listed_on, action=e.action_taken) for e in b.entries])
                            for b in db.scalars(select(BlacklistSource).options(selectinload(BlacklistSource.entries)).order_by(BlacklistSource.reliability.desc()))])


@router.put("/settings/{key}")
def save_setting(key: str, data: dict[str, float | int | str], user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    if key not in SETTINGS:
        raise HTTPException(404, "This setting was not found.")
    clean = {}
    for k, v in data.items():
        base = SETTINGS[key].get(k)
        if base is None:
            continue
        if isinstance(base, str) != isinstance(v, str):
            raise HTTPException(422, f"The value for {k} is not valid.")
        if not isinstance(v, str) and not 0 <= v <= 1000:
            raise HTTPException(422, "Use a number from 0 to 1000.")
        clean[k] = v[:200] if isinstance(v, str) else v
    new = {**engine.setting(db, key), **clean}
    if key == "scoring" and not (0 < new["medium"] < new["high"] < new["critical"] <= 100 and new["full_website"] > 0 and new["full_payment"] > 0):
        raise HTTPException(422, "The levels must go up: Medium, then High, then Critical, up to 100.")
    if key == "network" and not (new["min_clues"] >= 2 and 0.3 <= new["dna_match"] <= 1):
        raise HTTPException(422, "Keep at least 2 clues, and a design match between 0.3 and 1.")
    row = db.get(Setting, key) or Setting(key=key, value={})
    row.value = new
    db.add(row)
    audit.log(db, user, "Settings changed", key, ", ".join(f"{k} = {v}" for k, v in clean.items()))
    rescore(db)
    return new


class RuleEdit(BaseModel):
    points: int = Field(ge=-100, le=100)
    enabled: bool
    keywords: str = Field("", max_length=2000)


class RuleNew(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    group: Literal["content", "payment"] = "content"
    points: int = Field(ge=1, le=100)
    keywords: str = Field(min_length=2, max_length=2000)


@router.put("/rules/{code}")
def edit_rule(code: str, data: RuleEdit, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    r = db.get(Rule, code)
    if not r:
        raise HTTPException(404, "This rule was not found.")
    if (r.group == "genuine") != (data.points < 0) and data.points:
        raise HTTPException(422, "Signs of a genuine site take points away. Red flags add points.")
    audit.log(db, user, "Rule changed", r.title, f"{r.points} to {data.points} points, {'on' if data.enabled else 'off'}")
    r.points, r.enabled = data.points, data.enabled
    if r.custom:
        r.keywords = data.keywords
    rescore(db)
    return {"ok": True}


@router.post("/rules", status_code=201)
def add_rule(data: RuleNew, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    db.add(Rule(code="X_" + secrets.token_hex(4).upper(), custom=True, position=900, **data.model_dump()))
    audit.log(db, user, "Rule added", data.title, data.keywords.replace("\n", ", "))
    rescore(db)
    return {"ok": True}


@router.delete("/rules/{code}", status_code=204)
def remove_rule(code: str, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    r = db.get(Rule, code)
    if not r or not r.custom:
        raise HTTPException(409, "Built-in rules can be switched off, but not removed.")
    audit.log(db, user, "Rule removed", r.title)
    db.delete(r)
    rescore(db)


class CategoryEdit(BaseModel):
    fraud_type: str = Field(max_length=120)
    keywords: str = Field(max_length=3000)
    justification: str = Field(max_length=3000)
    provisions: str = Field(max_length=3000)
    enabled: bool


class CategoryNew(CategoryEdit):
    website_type: str = Field(min_length=3, max_length=120)


@router.put("/categories/{id}")
def edit_category(id: int, data: CategoryEdit, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    c = db.get(Category, id)
    if not c:
        raise HTTPException(404, "This type was not found.")
    for k, v in data.model_dump().items():
        setattr(c, k, v)
    audit.log(db, user, "Fraud type changed", c.website_type)
    rescore(db)
    return {"ok": True}


@router.post("/categories", status_code=201)
def add_category(data: CategoryNew, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    if db.scalar(select(Category.id).where(Category.website_type == data.website_type)):
        raise HTTPException(409, "This type already exists.")
    db.add(Category(**data.model_dump()))
    audit.log(db, user, "Fraud type added", data.website_type)
    rescore(db)
    return {"ok": True}


class SourceEdit(BaseModel):
    reliability: int = Field(ge=0, le=100)
    enabled: bool


class SourceNew(BaseModel):
    name: str = Field(min_length=3, max_length=160)
    reliability: int = Field(50, ge=0, le=100)


class EntryNew(BaseModel):
    domains: str = Field(min_length=3, max_length=200_000)  # one per line
    reason: str = Field("", max_length=300)


@router.post("/blacklists", status_code=201)
def add_source(data: SourceNew, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    if db.scalar(select(BlacklistSource.id).where(BlacklistSource.name == data.name)):
        raise HTTPException(409, "This list already exists.")
    db.add(BlacklistSource(**data.model_dump()))
    audit.log(db, user, "Blacklist added", data.name)
    db.commit()
    return {"ok": True}


@router.put("/blacklists/{id}")
def edit_source(id: int, data: SourceEdit, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    b = db.get(BlacklistSource, id)
    if not b:
        raise HTTPException(404, "This list was not found.")
    b.reliability, b.enabled = data.reliability, data.enabled
    audit.log(db, user, "Blacklist changed", b.name, f"Reliability {data.reliability}%, {'on' if data.enabled else 'off'}")
    rescore(db)
    return {"ok": True}


@router.post("/blacklists/{id}/entries", status_code=201)
def add_entries(id: int, data: EntryNew, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    b = db.get(BlacklistSource, id)
    if not b:
        raise HTTPException(404, "This list was not found.")
    have = {e.domain for e in b.entries}
    new = {re.sub(r"^https?://", "", x.strip().lower()).split("/")[0].removeprefix("www.") for x in re.split(r"[\s,;]+", data.domains)}
    new = {d for d in new if re.fullmatch(r"[a-z0-9.-]+\.[a-z][a-z0-9-]+", d)} - have
    if not new:
        raise HTTPException(422, "No new website addresses were found.")
    b.entries += [BlacklistEntry(domain=d, reason=data.reason, listed_on=date.today()) for d in sorted(new)]
    audit.log(db, user, "Blacklist entries added", b.name, f"{len(new)} addresses")
    rescore(db)
    return {"added": len(new)}


@router.delete("/blacklist-entries/{id}", status_code=204)
def remove_entry(id: int, user: User = Depends(need("rules.edit")), db: Session = Depends(get_db)):
    if e := db.get(BlacklistEntry, id):
        audit.log(db, user, "Blacklist entry removed", e.domain, e.source.name)
        db.delete(e)
        rescore(db)


# ---------------------------------------------------------------- people

@router.get("/users")
def users(_: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    return dict(items=[views.user(u) for u in db.scalars(select(User).order_by(User.id))], roles=ROLES, matrix={p: sorted(r) for p, r in PERMISSIONS.items()})


class UserNew(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    name: str = Field(min_length=2, max_length=120)
    rank: str = Field("", max_length=80)
    role: Literal["admin", "supervisor", "officer", "viewer"]
    password: str = Field(min_length=10, max_length=200)


class UserEdit(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    rank: str = Field("", max_length=80)
    role: Literal["admin", "supervisor", "officer", "viewer"]
    active: bool
    password: str = Field("", max_length=200)


@router.post("/users", status_code=201)
def add_user(data: UserNew, admin: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "This email already has an account.")
    db.add(User(email=email, name=data.name, rank=data.rank, role=data.role, password_hash=hash_password(data.password)))
    audit.log(db, admin, "User added", email, ROLES[data.role])
    db.commit()
    return {"ok": True}


@router.put("/users/{id}")
def edit_user(id: int, data: UserEdit, admin: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    u = db.get(User, id)
    if not u:
        raise HTTPException(404, "This user was not found.")
    if u.id == admin.id and (not data.active or data.role != "admin"):
        raise HTTPException(409, "You cannot remove your own administrator access.")
    if data.password and len(data.password) < 10:
        raise HTTPException(422, "Use at least 10 characters for the password.")
    if data.password or data.role != u.role or not data.active:
        u.token_version += u.id != admin.id  # the change applies at once, not after the session ends
    u.name, u.rank, u.role, u.active = data.name, data.rank, data.role, data.active
    if data.password:
        u.password_hash = hash_password(data.password)
    audit.log(db, admin, "User changed", u.email, f"{ROLES[u.role]}, {'active' if u.active else 'disabled'}{', new password' if data.password else ''}")
    db.commit()
    return views.user(u)


# ---------------------------------------------------------------- audit and demo

@router.get("/audit")
def audit_log(before: int | None = None, _: User = Depends(need("audit.read")), db: Session = Depends(get_db)):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(50)
    rows = db.scalars(q.where(AuditLog.id < before) if before else q)
    return dict(items=[dict(id=r.id, at=r.at, who=r.who, action=r.action, target=r.target, detail=r.detail, hash=r.hash) for r in rows], chain=audit.verify_chain(db))


@router.post("/demo/reset")
def demo_reset(admin: User = Depends(need("demo.reset")), db: Session = Depends(get_db)):
    if not (get_settings().is_mock and get_settings().demo):
        raise HTTPException(409, "Only sample data can be reset.")
    seed.reset(db)
    audit.log(db, admin, "Sample data reset")
    db.commit()
    return {"ok": True}
