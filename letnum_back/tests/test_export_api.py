from __future__ import annotations

import csv
import io

from fastapi.testclient import TestClient

from auth_helpers import register_and_login


def test_export_requires_auth(client: TestClient):
    assert client.get("/api/v1/export/calculations.csv").status_code == 401
    assert client.get("/api/v1/export/words.csv").status_code == 401


def test_export_calculations_csv_utf8_bom_and_user_isolation(client: TestClient):
    alice = register_and_login(client, "alice", "password123")
    bob = register_and_login(client, "bob", "password123")

    client.post("/api/v1/calc/expression", json={"expression": "Саша + Маша"}, headers=alice)
    client.post("/api/v1/calc/expression", json={"expression": "Кот"}, headers=bob)

    resp = client.get("/api/v1/export/calculations.csv", headers=alice)
    assert resp.status_code == 200
    assert resp.content.startswith(b"\xef\xbb\xbf")
    assert 'filename="calculations.csv"' in resp.headers["content-disposition"]

    rows = list(csv.reader(io.StringIO(resp.content.decode("utf-8-sig"))))
    assert rows[0][0] == "ID"
    assert len(rows) == 2
    assert rows[1][2] == "Саша + Маша"
    assert rows[1][4] == "89"


def test_export_words_csv_filtered_and_utf8_bom(client: TestClient, auth_headers: dict):
    client.post("/api/v1/ingest/text", json={"text": "а саша маша"}, headers=auth_headers)

    resp = client.get(
        "/api/v1/export/words.csv",
        params={"min_weight": 40, "max_weight": 50},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.content.startswith(b"\xef\xbb\xbf")
    assert 'filename="words.csv"' in resp.headers["content-disposition"]

    rows = list(csv.reader(io.StringIO(resp.content.decode("utf-8-sig"))))
    words = {r[1] for r in rows[1:]}
    assert words == {"саша", "маша"}
