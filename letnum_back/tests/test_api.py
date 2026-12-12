from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import build_engine, get_db, init_db
from app.main import app


@pytest.fixture()
def client(tmp_path):
    eng = build_engine(f"sqlite:///{(tmp_path / 'api_test.db').as_posix()}")
    init_db(eng)
    TestSession = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)

    def _override_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_full_sprint1_flow(client: TestClient):
    alpha = client.get("/api/v1/alphabet")
    assert alpha.status_code == 200
    assert len(alpha.json()) == 33

    word_resp = client.post("/api/v1/calc/word", json={"word": "Саша"})
    assert word_resp.status_code == 200
    assert word_resp.json()["weight"] == 47
    assert word_resp.json()["letter_values"] == [19, 1, 26, 1]

    expr_resp = client.post("/api/v1/calc/expression", json={"expression": "Саша + Маша"})
    assert expr_resp.status_code == 200
    body = expr_resp.json()
    assert body["result"] == 89
    assert body["breakdown"] == "(19 + 1 + 26 + 1) + (14 + 1 + 26 + 1) = 47 + 42 = 89"

    op_resp = client.post(
        "/api/v1/calc/number-op",
        json={"parent_id": body["calculation_id"], "value": 89, "operation": "is_prime"},
    )
    assert op_resp.status_code == 200
    assert op_resp.json()["result"] is True
    assert op_resp.json()["parent_id"] == body["calculation_id"]

    calcs = client.get("/api/v1/history/calculations").json()
    assert len(calcs) == 2
    assert calcs[0]["operation_type"] == "is_prime"
    assert calcs[1]["expression"] == "Саша + Маша"

    words = client.get("/api/v1/history/words").json()
    assert {w["word"] for w in words} == {"саша", "маша"}
    words_page2 = client.get("/api/v1/history/words", params={"limit": 1, "offset": 1}).json()
    assert len(words_page2) == 1
    assert words_page2[0]["word"] != words[0]["word"]


def test_invalid_expression_returns_422(client: TestClient):
    resp = client.post("/api/v1/calc/expression", json={"expression": "Саша / 0"})
    assert resp.status_code == 422
    assert "Деление на ноль" in resp.json()["detail"]


def test_mock_mode_returns_versioned_mocks(monkeypatch):
    monkeypatch.setenv("USE_MOCKS", "true")
    with TestClient(app) as c:
        resp = c.post("/api/v1/calc/expression", json={"expression": "любая строка"})
        assert resp.status_code == 200
        assert resp.json()["result"] == 89
        assert len(c.get("/api/v1/history/words").json()) == 2
