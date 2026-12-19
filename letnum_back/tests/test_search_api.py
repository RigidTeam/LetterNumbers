from __future__ import annotations

from fastapi.testclient import TestClient


def test_search_endpoints_require_auth(client: TestClient):
    assert client.get("/api/v1/history/words/find", params={"q": "47"}).status_code == 401
    assert client.post("/api/v1/history/words/search", json={}).status_code == 401


def test_find_words_by_number_word_and_unicode_digit(client: TestClient, auth_headers: dict):
    # "саша" = 47, "шаса" = 47, "маша" = 42
    client.post("/api/v1/ingest/text", json={"text": "Саша шаса Маша"}, headers=auth_headers)

    by_num = client.get("/api/v1/history/words/find", params={"q": "47"}, headers=auth_headers)
    assert by_num.status_code == 200
    assert [w["word"] for w in by_num.json()] == ["саша", "шаса"]

    by_word = client.get("/api/v1/history/words/find", params={"q": "Саша"}, headers=auth_headers)
    assert by_word.status_code == 200
    assert [w["word"] for w in by_word.json()] == ["саша", "шаса"]

    # Unicode-цифра не должна вызывать 500
    by_unicode_digit = client.get("/api/v1/history/words/find", params={"q": "²"}, headers=auth_headers)
    assert by_unicode_digit.status_code == 200
    assert by_unicode_digit.json() == []


def test_search_words_filters_and_sorting(client: TestClient, auth_headers: dict):
    client.post("/api/v1/ingest/text", json={"text": "а саша маша саша"}, headers=auth_headers)

    resp = client.post(
        "/api/v1/history/words/search",
        json={"weight_from": 40, "weight_to": 50, "length_from": 4, "sort_by": "word", "order": "asc"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert [w["word"] for w in resp.json()] == ["маша", "саша"]
