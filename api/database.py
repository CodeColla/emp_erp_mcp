from contextlib import contextmanager
from contextvars import ContextVar
from typing import Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from api.config import settings

DATABASE_URL = settings.database_url

# check_same_thread only applies to SQLite; Postgres needs no connect_args.
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=_connect_args,
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


# ── Multi-tenant context ─────────────────────────────────────────────────────
# The active organization for the current request. Set by get_current_user
# (auth) after resolving the caller's membership. The ORM event listeners in
# api/models.py read this to (a) filter every SELECT on org-scoped models and
# (b) stamp org_id on new rows — so tenant isolation needs no per-query code.
current_org: ContextVar[Optional[int]] = ContextVar("current_org", default=None)


def set_current_org(org_id: Optional[int]) -> None:
    current_org.set(org_id)


def get_current_org() -> Optional[int]:
    return current_org.get()


@contextmanager
def org_context(org_id: Optional[int]):
    """Run a block scoped to an org (used by background jobs / scripts)."""
    token = current_org.set(org_id)
    try:
        yield
    finally:
        current_org.reset(token)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
