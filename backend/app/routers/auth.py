from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import views
from ..config import get_settings
from ..db import get_db
from ..models import User
from ..security import ROLES, check_password, clear_failures, current_user, hash_password, note_failure, start_session, throttle, COOKIE
from ..services import audit
from ..services.defaults import DEMO_PASSWORD, DEMO_USERS

router = APIRouter(prefix="/api/auth", tags=["Sign in"])


class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class NewPassword(BaseModel):
    old: str = Field(max_length=200)
    new: str = Field(min_length=10, max_length=200)


@router.get("/options")
def options():
    s = get_settings()
    demo = s.demo and s.is_mock
    return dict(demo=demo, password=DEMO_PASSWORD if demo else "", accounts=[dict(email=e, name=n, rank=r, role=role, role_name=ROLES[role]) for e, n, r, role in DEMO_USERS] if demo else [])


@router.post("/login")
def login(data: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    key = f"{request.client.host if request.client else ''}|{email}"
    throttle(key)
    user = db.scalar(select(User).where(User.email == email))
    if not check_password(user, data.password) or not user.active:
        note_failure(key)
        audit.log(db, email[:120], "Sign-in failed")
        db.commit()
        raise HTTPException(401, "The email or password is wrong.")
    clear_failures(key)
    start_session(response, user)
    audit.log(db, user, "Signed in")
    db.commit()
    return views.user(user)


@router.post("/logout", status_code=204)
def logout(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version += 1
    audit.log(db, user, "Signed out")
    db.commit()
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(user: User = Depends(current_user)):
    return views.user(user)


@router.post("/password")
def password(data: NewPassword, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not check_password(user, data.old):
        raise HTTPException(400, "The current password is wrong.")
    user.password_hash, user.token_version = hash_password(data.new), user.token_version + 1
    audit.log(db, user, "Password changed")
    db.commit()
    start_session(response, user)
    return {"ok": True}
