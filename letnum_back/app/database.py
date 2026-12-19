from __future__ import annotations

import os
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    asc,
    create_engine,
    desc,
    event,
    inspect,
    select,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_URL = f"sqlite:///{(_REPO_ROOT / 'letnum_db' / 'letnum.db').as_posix()}"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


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
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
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


def _migrate_calculations_user_id(eng: Engine) -> None:
    """
    `create_all` не меняет уже существующие таблицы. Если локальный файл БД создан
    до появления аутентификации, добавляем в `calculations` колонку `user_id`.
    Старые записи останутся без владельца и в чьей-либо истории не появятся.
    """
    if eng.dialect.name != "sqlite":
        return
    insp = inspect(eng)
    if "calculations" not in insp.get_table_names():
        return
    if "user_id" in {col["name"] for col in insp.get_columns("calculations")}:
        return
    with eng.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE calculations "
                "ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"
            )
        )
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS ix_calculations_user_id ON calculations (user_id)")
        )


def init_db(target_engine: Engine | None = None) -> None:
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    _migrate_calculations_user_id(eng)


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
    user_id: int | None = None,
) -> Calculation:
    calc = Calculation(
        user_id=user_id,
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
    user_id: int | None = None,
) -> Calculation:
    if parent_id is not None:
        parent = db.get(Calculation, parent_id)
        # чужое или несуществующее вычисление родителем быть не может
        if parent is None or (user_id is not None and parent.user_id != user_id):
            parent_id = None

    numeric = None if isinstance(result, bool) else float(result)
    calc = Calculation(
        user_id=user_id,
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


def list_calculations(db: Session, limit: int = 50, user_id: int | None = None) -> list[Calculation]:
    """История вычислений, новые сверху. С `user_id` возвращает только записи этого пользователя."""
    stmt = select(Calculation)
    if user_id is not None:
        stmt = stmt.where(Calculation.user_id == user_id)
    stmt = stmt.order_by(Calculation.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())


def list_words(
    db: Session,
    limit: int | None = 100,
    offset: int = 0,
    *,
    min_weight: int | None = None,
    max_weight: int | None = None,
    min_length: int | None = None,
    max_length: int | None = None,
) -> list[Word]:
    stmt = select(Word)
    if min_weight is not None:
        stmt = stmt.where(Word.weight >= min_weight)
    if max_weight is not None:
        stmt = stmt.where(Word.weight <= max_weight)
    if min_length is not None:
        stmt = stmt.where(Word.length >= min_length)
    if max_length is not None:
        stmt = stmt.where(Word.length <= max_length)
    stmt = stmt.order_by(Word.count.desc(), Word.id.desc()).offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())


# --------------------------------------------------------------------------- #
# Пользователи
# --------------------------------------------------------------------------- #

def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def create_user(db: Session, *, username: str, password_hash: str) -> User:
    user = User(username=username, password_hash=password_hash)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# --------------------------------------------------------------------------- #
# Пакетная запись слов (поток данных)
# --------------------------------------------------------------------------- #

def add_word_batch(db: Session, items: list[dict]) -> int:
    """
    Записывает пачку слов [{"word", "weight", "count"}] в таблицу `words` одной транзакцией.
    Слово, которое уже есть в базе, дубликат не создаёт: у него растёт `count`.
    Слова в пачке должны быть уникальными и в нижнем регистре.
    Возвращает, сколько слов оказалось новыми.
    """
    if not items:
        return 0

    existing = {
        row.word: row
        for row in db.scalars(select(Word).where(Word.word.in_([i["word"] for i in items])))
    }
    new_words = 0
    for item in items:
        row = existing.get(item["word"])
        if row is None:
            db.add(
                Word(
                    word=item["word"],
                    weight=int(item["weight"]),
                    length=len(item["word"]),
                    count=int(item["count"]),
                )
            )
            new_words += 1
        else:
            row.count += int(item["count"])

    db.commit()
    return new_words

def find_words_by_weight(db: Session, weight: int) -> list[Word]:
    """Все слова с точно заданным числовым весом (SQL-запрос)."""
    stmt = (
        select(Word)
        .where(Word.weight == weight)
        .order_by(Word.word.asc())
    )
    return list(db.scalars(stmt).all())

def find_words_by_number_or_word(db: Session, query: str) -> list[Word]:
    """
    Если query — число, ищем слова с таким весом.
    Если query — слово, ищем слова с таким же весом, что и у этого слова.
    """
    q = (query or "").strip()
    if not q:
        return []

    # 1) Число -> поиск по весу (isascii защищает от символов вроде '²', где int() падает)
    if q.isascii() and q.isdigit():
        return find_words_by_weight(db, int(q))

    # 2) Слово -> найти его вес, затем все слова с таким же весом
    normalized = q.lower()
    row = db.scalar(select(Word).where(Word.word == normalized))
    if row is None:
        # слова ещё нет в базе — посчитаем вес «на лету» через core_service
        from app.services import core_service
        try:
            weight = core_service.word_to_number(q)
        except core_service.ExpressionError:
            return []
        return find_words_by_weight(db, weight)
    return find_words_by_weight(db, row.weight)
def search_words(
    db: Session,
    *,
    weight_from: int | None = None,
    weight_to: int | None = None,
    length_from: int | None = None,
    length_to: int | None = None,
    sort_by: str = "weight",
    order: str = "desc",
    limit: int = 100,
    offset: int = 0,
) -> list[Word]:
    """Гибкая выборка слов с фильтрами и сортировкой."""
    stmt = select(Word)

    if weight_from is not None:
        stmt = stmt.where(Word.weight >= weight_from)
    if weight_to is not None:
        stmt = stmt.where(Word.weight <= weight_to)
    if length_from is not None:
        stmt = stmt.where(Word.length >= length_from)
    if length_to is not None:
        stmt = stmt.where(Word.length <= length_to)

    sort_map = {
        "word": Word.word,
        "weight": Word.weight,
        "count": Word.count,
    }
    column = sort_map.get(sort_by, Word.weight)
    stmt = stmt.order_by(desc(column) if order == "desc" else asc(column))
    stmt = stmt.offset(offset).limit(limit)
    return list(db.scalars(stmt).all())
