import hashlib
import json

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import AuditLog, User, now


def _digest(prev: str, at, who: str, action: str, target: str, detail: str) -> str:
    raw = json.dumps([prev, at.isoformat(), who, action, target, detail], ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def log(db: Session, who: User | str, action: str, target: str = "", detail: str = "") -> None:
    # The lock keeps two requests from linking to the same previous row.
    db.execute(text("SELECT pg_advisory_xact_lock(7452846)"))
    prev = db.scalar(select(AuditLog.hash).order_by(AuditLog.id.desc()).limit(1)) or "0" * 64
    name = who if isinstance(who, str) else f"{who.name} <{who.email}>"
    at, target = now(), target[:300]
    db.add(AuditLog(at=at, who=name, action=action, target=target, detail=detail, prev_hash=prev,
                    hash=_digest(prev, at, name, action, target, detail)))
    db.flush()


def verify_chain(db: Session) -> dict:
    prev, n = "0" * 64, 0
    for r in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        n += 1
        at = r.at.astimezone(now().tzinfo)
        if r.prev_hash != prev or r.hash != _digest(prev, at, r.who, r.action, r.target, r.detail):
            return {"ok": False, "rows": n, "broken_at": r.id}
        prev = r.hash
    return {"ok": True, "rows": n, "broken_at": None}
