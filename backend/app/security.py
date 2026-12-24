"""Sign-in, sessions and role-based access."""
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

COOKIE = "silambu_session"
_hasher = PasswordHasher()
_DUMMY = _hasher.hash("not-a-real-password")

ROLES = {
    "admin": "Administrator",
    "supervisor": "Supervising officer",
    "officer": "Cyber patrolling officer",
    "viewer": "Auditor",
}

# The single place that says who can do what.
PERMISSIONS: dict[str, set[str]] = {
    "case.read": {"admin", "supervisor", "officer", "viewer"},
    "pii.read": {"admin", "supervisor", "officer"},  # victim names and phone numbers
    "complaint.upload": {"admin", "supervisor", "officer"},
    "site.verify": {"supervisor", "officer"},
    "network.hunt": {"supervisor", "officer"},
    "notice.draft": {"supervisor", "officer"},
    "notice.approve": {"supervisor"},
    "monitor.run": {"admin", "supervisor", "officer"},
    "export": {"admin", "supervisor", "officer"},
    "rules.edit": {"admin", "supervisor"},
    "users.manage": {"admin"},
    "audit.read": {"admin", "supervisor", "viewer"},
    "demo.reset": {"admin"},
}


def permissions_for(role: str) -> list[str]:
    return sorted(p for p, roles in PERMISSIONS.items() if role in roles)


def hash_password(p: str) -> str:
    return _hasher.hash(p)


def check_password(user: User | None, password: str) -> bool:
    # Always do the same work, so that timing does not reveal which emails exist.
    try:
        return _hasher.verify(user.password_hash if user else _DUMMY, password) and user is not None
    except Argon2Error:
        return False


_attempts: dict[str, deque] = defaultdict(deque)
MAX_TRIES, WINDOW = 6, 300


def throttle(key: str) -> None:
    q, t = _attempts[key], time.monotonic()
    while q and t - q[0] > WINDOW:
        q.popleft()
    if len(q) >= MAX_TRIES:
        raise HTTPException(429, "Too many wrong attempts. Wait 5 minutes and try again.")


def note_failure(key: str) -> None:
    _attempts[key].append(time.monotonic())


def clear_failures(key: str) -> None:
    _attempts.pop(key, None)


def start_session(response: Response, user: User) -> None:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(hours=s.session_hours)
    token = jwt.encode({"sub": str(user.id), "v": user.token_version, "exp": exp}, s.jwt_secret, "HS256")
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=s.cookie_secure,
                        max_age=s.session_hours * 3600, path="/")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Please sign in.")
    try:
        data = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Your session has ended. Please sign in again.")
    user = db.get(User, int(data["sub"]))
    if not user or not user.active or user.token_version != data.get("v"):
        raise HTTPException(401, "Your session has ended. Please sign in again.")
    return user


def need(permission: str):
    """Route guard: Depends(need("notice.approve"))."""
    allowed = PERMISSIONS[permission]

    def guard(user: User = Depends(current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(403, f"Your role ({ROLES[user.role]}) cannot do this.")
        return user

    return guard


def can(user: User, permission: str) -> bool:
    return user.role in PERMISSIONS[permission]
