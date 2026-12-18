import os
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import create_engine, String, Integer, Float, Boolean, JSON, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

path = Path(os.getenv("SENTINEL_DB_PATH", "data/sentinel.db")).resolve()
path.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{path.as_posix()}", connect_args={"check_same_thread": False})
Session = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class Case(Base):
    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    suite: Mapped[str] = mapped_column(String(80), index=True)
    spec: Mapped[dict] = mapped_column(JSON)

class Run(Base):
    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(100))
    suite: Mapped[str] = mapped_column(String(80), index=True)
    method: Mapped[str] = mapped_column(String(10))
    url: Mapped[str] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), index=True)
    passed: Mapped[bool] = mapped_column(Boolean)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[float] = mapped_column(Float)
    assertions: Mapped[list] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String, nullable=True)

def init_db():
    Base.metadata.create_all(engine)

def case_data(row):
    return {"id": row.id, **row.spec}

def run_data(row):
    return {key: getattr(row, key) for key in ("id","case_id","name","suite","method","url","passed","status_code","latency_ms","assertions","error")} | {"created_at": row.created_at.isoformat() + "Z"}

def history(session, limit=500, suite=None):
    query = select(Run).order_by(Run.id.desc()).limit(limit)
    if suite:
        query = query.where(Run.suite == suite)
    return [run_data(row) for row in session.scalars(query)]
