from __future__ import annotations

import os
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_URL = f"sqlite:///{(_REPO_ROOT / 'letnum_db' / 'letnum.db').as_posix()}"


class Base(DeclarativeBase):
    pass


class Word(Base):
    __tablename__ = "words"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    word: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    weight: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    length: Mapped[int] = mapped_column(Integer, nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class Calculation(Base):
    __tablename__ = "calculations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    parent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("calculations.id", ondelete="SET NULL"), nullable=True
    )
    expression: Mapped[str] = mapped_column(Text, nullable=False)
    breakdown: Mapped[str] = mapped_column(Text, nullable=False)
    result_value: Mapped[str] = mapped_column(String(64), nullable=False)
    result_numeric: Mapped[float | None] = mapped_column(Float, nullable=True)
    operation_type: Mapped[str] = mapped_column(String(32), default="expression", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class CalculationWord(Base):
    __tablename__ = "calculation_words"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    calculation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    word_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("words.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)


def build_engine(database_url: str | None = None) -> Engine:
    url = database_url or os.getenv("DATABASE_URL", DEFAULT_DB_URL)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    eng = create_engine(url, connect_args=connect_args)
    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_conn, _connection_record) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(target_engine: Engine | None = None) -> None:
    Base.metadata.create_all(bind=target_engine or engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def save_expression_calculation(
    db: Session,
    *,
    expression: str,
    breakdown: str,
    result: int | float,
    words: list[dict],
) -> Calculation:
    calc = Calculation(
        expression=expression,
        breakdown=breakdown,
        result_value=str(result),
        result_numeric=float(result),
        operation_type="expression",
    )
    db.add(calc)
    db.flush()

    for item in words:
        normalized = item["word"].strip().lower()
        word_row = db.scalar(select(Word).where(Word.word == normalized))
        if word_row is None:
            word_row = Word(
                word=normalized,
                weight=int(item["weight"]),
                length=len(normalized),
                count=1,
            )
            db.add(word_row)
            db.flush()
        else:
            word_row.count += 1

        db.add(
            CalculationWord(
                calculation_id=calc.id,
                word_id=word_row.id,
                position=int(item["position"]),
            )
        )

    db.commit()
    db.refresh(calc)
    return calc


def save_number_operation(
    db: Session,
    *,
    parent_id: int | None,
    expression: str,
    breakdown: str,
    operation_type: str,
    result: int | float | bool,
) -> Calculation:
    if parent_id is not None and db.get(Calculation, parent_id) is None:
        parent_id = None

    numeric = None if isinstance(result, bool) else float(result)
    calc = Calculation(
        parent_id=parent_id,
        expression=expression,
        breakdown=breakdown,
        result_value=str(result),
        result_numeric=numeric,
        operation_type=operation_type,
    )
    db.add(calc)
    db.commit()
    db.refresh(calc)
    return calc


def list_calculations(db: Session, limit: int = 50) -> list[Calculation]:
    stmt = select(Calculation).order_by(Calculation.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())


def list_words(db: Session, limit: int = 100, offset: int = 0) -> list[Word]:
    stmt = select(Word).order_by(Word.count.desc(), Word.id.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())
