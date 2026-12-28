from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    url = settings.caif_database_url
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False, "timeout": 15}
    engine = create_engine(url, connect_args=connect_args, future=True)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.close()

    return engine


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)


def init_db() -> None:
    # Import models so metadata is populated before create_all
    from app.database import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    # Safe additive SQLite migration for existing databases
    if str(engine.url).startswith("sqlite"):
        with engine.begin() as conn:
            for tbl, col, ddl in [
                ("content_ideas", "channel_key", "VARCHAR(60) NOT NULL DEFAULT 'tech_data_eng'"),
                ("content_projects", "channel_key", "VARCHAR(60) NOT NULL DEFAULT 'tech_data_eng'"),
        ("content_projects", "screenplay_text", "TEXT NOT NULL DEFAULT ''"),
        ("media_assets", "job_id", "VARCHAR(36)"),
        ("media_assets", "version_id", "VARCHAR(40) NOT NULL DEFAULT 'v1'"),
        ("media_assets", "asset_role", "VARCHAR(30) NOT NULL DEFAULT 'intermediate'"),
                ("workspaces", "autonomous_production_enabled", "BOOLEAN NOT NULL DEFAULT 1"),
                ("workspaces", "autonomous_public_publish_authorized", "BOOLEAN NOT NULL DEFAULT 0"),
                ("workspaces", "default_publish_privacy", "VARCHAR(20) NOT NULL DEFAULT 'private'"),
                ("workspaces", "primary_channel_mode", "BOOLEAN NOT NULL DEFAULT 1"),
                ("channels", "playlist_name", "VARCHAR(160) NOT NULL DEFAULT ''"),
                ("channels", "playlist_id_ext", "VARCHAR(120) NOT NULL DEFAULT ''"),
                ("channels", "is_playlist_section", "BOOLEAN NOT NULL DEFAULT 1"),
            ]:
                cols = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({tbl})").fetchall()}
                if cols and col not in cols:
                    conn.exec_driver_sql(f"ALTER TABLE {tbl} ADD COLUMN {col} {ddl}")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
