from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.core.demo import current_slug
from app.db.models import Base

engine = None
SessionLocal: sessionmaker | None = None
_demo_sessions: dict[str, sessionmaker] = {}      # Aditya: one read-only session factory per demo site database, keyed by file path


def init_db(db_path: Path | str) -> None:
    """(Re)bind the global engine to a SQLite file and create the tables."""
    global engine, SessionLocal
    if engine is not None:
        engine.dispose()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    _drop_retired_columns()
    SessionLocal = sessionmaker(engine, expire_on_commit=False)


def _drop_retired_columns() -> None:
    """Databases created before the Quick option was removed still have a NOT NULL `site.profile` column; drop it."""
    if "profile" in {c["name"] for c in inspect(engine).get_columns("site")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE site DROP COLUMN profile"))


def _session_factory() -> sessionmaker:
    """The global database, or in the multi-site demo the database of the site this request asked for."""
    slug = current_slug.get()
    if slug is None:
        return SessionLocal
    db_path = str(settings.data_dir / "sites" / slug / "windkraft.db")
    if db_path not in _demo_sessions:
        _demo_sessions[db_path] = sessionmaker(create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False}), expire_on_commit=False)
    return _demo_sessions[db_path]


@contextmanager
def session_scope() -> Iterator[Session]:
    if SessionLocal is None:
        raise RuntimeError("Database not initialised")
    s = _session_factory()()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency."""
    with session_scope() as s:
        yield s
