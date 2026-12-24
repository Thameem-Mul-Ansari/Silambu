from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=10)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

# True when the pgvector extension is present. Without it, similarity runs in Python.
has_pgvector = False


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


def init_db() -> None:
    global has_pgvector
    from . import models  # noqa: F401  (registers the tables)

    try:
        with engine.begin() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    except Exception:  # not installed, or no permission: both are fine
        pass
    with engine.connect() as c:
        has_pgvector = bool(c.scalar(text("SELECT 1 FROM pg_extension WHERE extname='vector'")))
    Base.metadata.create_all(engine)
