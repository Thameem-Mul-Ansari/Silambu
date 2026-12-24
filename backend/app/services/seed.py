"""First run: tables, default rules and lists, and the sample cases when DEMO=true."""
import shutil

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import Base, SessionLocal
from ..models import Batch, BlacklistEntry, BlacklistSource, Brand, Category, Rule, Site, User
from ..security import hash_password
from . import audit, intake, mock_complaints, mockworld, pipeline
from .defaults import BLACKLISTS, CATEGORIES, DEMO_PASSWORD, DEMO_USERS
from .rules import RULES


def defaults(db: Session) -> None:
    have = set(db.scalars(select(Rule.code)))
    for i, (code, (group, title, points, _)) in enumerate(RULES.items()):
        if code not in have:
            db.add(Rule(code=code, group=group, title=title, points=points, position=i, keywords=""))
    if not db.scalar(select(Category.id).limit(1)):
        db.add_all(Category(**c) for c in CATEGORIES)
    s = get_settings()
    if s.is_mock and not db.scalar(select(Brand.id).limit(1)):
        db.add_all(Brand(domain=d, **b) for d, b in mockworld.BRANDS.items())
    if s.is_mock and not db.scalar(select(BlacklistSource.id).limit(1)):
        for b in BLACKLISTS:
            db.add(BlacklistSource(name=b["name"], reliability=b["reliability"], entries=[
                BlacklistEntry(domain=d, reason=r, listed_on=on, action_taken=act) for d, r, on, act in b["entries"]]))
    db.commit()


def demo_users(db: Session) -> None:
    if not db.scalar(select(User.id).limit(1)):
        db.add_all(User(email=e, name=n, rank=r, role=role, password_hash=hash_password(DEMO_PASSWORD)) for e, n, r, role in DEMO_USERS)
        db.commit()


def sample_cases(db: Session) -> None:
    if db.scalar(select(Site.id).limit(1)):
        return
    data = mock_complaints.to_xlsx(mock_complaints.seed_rows())
    b = Batch(filename="ncrp_last_month.xlsx", sha256="", total=0, stats={})
    db.add(b)
    db.commit()
    pipeline.process(b.id, intake.read(b.filename, data), use_ai=False)


def reset(db: Session) -> None:
    """Clears every case and loads the sample data again. Users stay, so nobody is signed out."""
    with pipeline.busy:
        names = [t.name for t in Base.metadata.sorted_tables if t.name != "users"]
        db.execute(text("TRUNCATE " + ", ".join(f'"{n}"' for n in names) + " RESTART IDENTITY CASCADE"))
        db.commit()
        shutil.rmtree(get_settings().storage_dir / "evidence", ignore_errors=True)
        defaults(db)
        audit.log(db, "SILAMBU", "Sample data loaded", "", "All earlier sample cases were cleared")
        db.commit()
        sample_cases(db)


def first_run() -> None:
    s = get_settings()
    with SessionLocal() as db:
        db.execute(text("SELECT pg_advisory_lock(7452847)"))  # two workers must not seed together
        try:
            defaults(db)
            if s.demo and s.is_mock:
                demo_users(db)
                sample_cases(db)
        finally:
            db.execute(text("SELECT pg_advisory_unlock(7452847)"))
            db.commit()


def create_admin(email: str, name: str, password: str) -> None:
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email.lower())):
            raise SystemExit("This email already has an account.")
        db.add(User(email=email.lower(), name=name, role="admin", password_hash=hash_password(password)))
        db.commit()



