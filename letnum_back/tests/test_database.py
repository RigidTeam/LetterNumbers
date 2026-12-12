from __future__ import annotations

import sqlite3

from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker

from app.database import (
    CalculationWord,
    add_word_batch,
    build_engine,
    create_user,
    get_user_by_username,
    init_db,
    list_calculations,
    list_words,
    save_expression_calculation,
    save_number_operation,
)


def _make_session(tmp_path):
    eng = build_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    init_db(eng)
    return sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)()


def test_save_expression_and_word_case_normalization(tmp_path):
    db = _make_session(tmp_path)
    calc1 = save_expression_calculation(
        db,
        expression="Саша + Маша",
        breakdown="(19 + 1 + 26 + 1) + (14 + 1 + 26 + 1) = 47 + 42 = 89",
        result=89,
        words=[
            {"word": "Саша", "weight": 47, "position": 0},
            {"word": "Маша", "weight": 42, "position": 1},
        ],
    )
    save_expression_calculation(
        db,
        expression="саша * 2",
        breakdown="(19 + 1 + 26 + 1) * 2 = 47 * 2 = 94",
        result=94,
        words=[{"word": "САША", "weight": 47, "position": 0}],
    )

    words = list_words(db)
    by_word = {w.word: w for w in words}
    assert set(by_word) == {"саша", "маша"}
    assert by_word["саша"].count == 2
    assert by_word["саша"].weight == 47
    assert by_word["саша"].length == 4
    assert by_word["маша"].count == 1

    links = db.scalars(select(CalculationWord).where(CalculationWord.calculation_id == calc1.id)).all()
    assert len(links) == 2
    assert [link.position for link in links] == [0, 1]
    db.close()


def test_save_number_operation_with_parent(tmp_path):
    db = _make_session(tmp_path)
    parent = save_expression_calculation(
        db,
        expression="Саша + Маша",
        breakdown="(19 + 1 + 26 + 1) + (14 + 1 + 26 + 1) = 47 + 42 = 89",
        result=89,
        words=[
            {"word": "Саша", "weight": 47, "position": 0},
            {"word": "Маша", "weight": 42, "position": 1},
        ],
    )
    child = save_number_operation(
        db,
        parent_id=parent.id,
        expression="89 + 11",
        breakdown="89 + 11 = 100",
        operation_type="add",
        result=100,
    )
    prime_check = save_number_operation(
        db,
        parent_id=parent.id,
        expression="is_prime(89)",
        breakdown="89 -> простое число: Да",
        operation_type="is_prime",
        result=True,
    )

    history = list_calculations(db)
    assert [c.id for c in history] == [prime_check.id, child.id, parent.id]
    assert child.parent_id == parent.id
    assert prime_check.result_value == "True"
    assert prime_check.result_numeric is None
    db.close()


def test_calculations_are_filtered_by_user(tmp_path):
    db = _make_session(tmp_path)
    alice = create_user(db, username="alice", password_hash="x")
    bob = create_user(db, username="bob", password_hash="x")
    a = save_expression_calculation(
        db, expression="Саша", breakdown="b", result=47, user_id=alice.id,
        words=[{"word": "Саша", "weight": 47, "position": 0}],
    )
    b = save_expression_calculation(
        db, expression="Маша", breakdown="b", result=42, user_id=bob.id,
        words=[{"word": "Маша", "weight": 42, "position": 0}],
    )

    assert [c.id for c in list_calculations(db, user_id=alice.id)] == [a.id]
    assert [c.id for c in list_calculations(db, user_id=bob.id)] == [b.id]
    assert {c.id for c in list_calculations(db)} == {a.id, b.id}  # без фильтра видны все
    db.close()


def test_number_operation_ignores_foreign_parent(tmp_path):
    db = _make_session(tmp_path)
    alice = create_user(db, username="alice", password_hash="x")
    bob = create_user(db, username="bob", password_hash="x")
    parent = save_expression_calculation(
        db, expression="Саша", breakdown="b", result=47, user_id=alice.id,
        words=[{"word": "Саша", "weight": 47, "position": 0}],
    )
    own = save_number_operation(
        db, parent_id=parent.id, expression="e", breakdown="b",
        operation_type="add", result=48, user_id=alice.id,
    )
    foreign = save_number_operation(
        db, parent_id=parent.id, expression="e", breakdown="b",
        operation_type="add", result=48, user_id=bob.id,
    )
    assert own.parent_id == parent.id
    assert foreign.parent_id is None
    db.close()


def test_user_lookup(tmp_path):
    db = _make_session(tmp_path)
    created = create_user(db, username="ivan", password_hash="hash")
    assert get_user_by_username(db, "ivan").id == created.id
    assert get_user_by_username(db, "nobody") is None
    db.close()


def test_add_word_batch_inserts_and_increments(tmp_path):
    db = _make_session(tmp_path)
    assert add_word_batch(db, []) == 0

    new = add_word_batch(db, [
        {"word": "саша", "weight": 47, "count": 2},
        {"word": "маша", "weight": 42, "count": 1},
    ])
    assert new == 2

    new = add_word_batch(db, [
        {"word": "саша", "weight": 47, "count": 3},
        {"word": "мама", "weight": 30, "count": 1},
    ])
    assert new == 1  # «саша» уже была, дубликат не создан

    by_word = {w.word: w for w in list_words(db)}
    assert set(by_word) == {"саша", "маша", "мама"}
    assert by_word["саша"].count == 5
    assert by_word["саша"].length == 4 and by_word["саша"].weight == 47
    db.close()


def test_init_db_migrates_database_created_before_auth(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE calculations (id INTEGER PRIMARY KEY AUTOINCREMENT, parent_id INTEGER, "
        "expression TEXT NOT NULL, breakdown TEXT NOT NULL, result_value VARCHAR(64) NOT NULL, "
        "result_numeric FLOAT, operation_type VARCHAR(32) NOT NULL, created_at DATETIME NOT NULL)"
    )
    conn.execute(
        "INSERT INTO calculations (expression, breakdown, result_value, operation_type, created_at) "
        "VALUES ('Саша', 'b', '47', 'expression', '2026-12-01 10:00:00')"
    )
    conn.commit()
    conn.close()

    eng = build_engine(f"sqlite:///{path.as_posix()}")
    init_db(eng)
    init_db(eng)  # повторный запуск ничего не ломает
    assert "user_id" in {col["name"] for col in inspect(eng).get_columns("calculations")}

    db = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)()
    user = create_user(db, username="ivan", password_hash="x")
    assert [c.expression for c in list_calculations(db)] == ["Саша"]  # старая запись читается
    assert list_calculations(db, user_id=user.id) == []               # но ничьей истории не принадлежит
    db.close()
