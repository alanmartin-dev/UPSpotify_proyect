import os

from sqlalchemy import Engine, create_engine, text

from app.infra.orm import Base


def make_engine(url: str | None = None) -> Engine:
    return create_engine(url or os.environ["DATABASE_URL"], pool_pre_ping=True)


def init_db(engine: Engine) -> None:
    """Crea la extensión pgvector y las tablas. Idempotente."""
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
