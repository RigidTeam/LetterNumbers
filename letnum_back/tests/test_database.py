from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.database import (
    CalculationWord,
    build_engine,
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
