from __future__ import annotations

from fastapi.testclient import TestClient

from auth_helpers import register_and_login


def _words(client: TestClient, headers: dict) -> dict:
    # Эндпоинт отдает не более 1000 слов за запрос, поэтому читаем все страницы через offset
    rows: list[dict] = []
    offset = 0
    while True:
        chunk = client.get(
            "/api/v1/history/words", headers=headers, params={"limit": 1000, "offset": offset}
        ).json()
        rows.extend(chunk)
        if len(chunk) < 1000:
            break
        offset += 1000
    return {r["word"]: r for r in rows}


def test_ingest_cleans_counts_and_stores_words(client: TestClient, auth_headers: dict):
    text = "Саша и Маша! Саша — это «Саша». Hello 123 abc2"
    resp = client.post("/api/v1/ingest/text", json={"text": text}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == {"total_words": 6, "new_words": 4, "skipped_tokens": 3}

    words = _words(client, auth_headers)
    assert set(words) == {"саша", "и", "маша", "это"}
    assert words["саша"]["count"] == 3 and words["саша"]["weight"] == 47
    assert words["маша"]["weight"] == 42 and words["и"]["length"] == 1


def test_repeated_ingest_increments_count_without_duplicates(client: TestClient, auth_headers: dict):
    client.post("/api/v1/ingest/text", json={"text": "мама мама папа"}, headers=auth_headers)
    resp = client.post("/api/v1/ingest/text", json={"text": "мама сын"}, headers=auth_headers)
    assert resp.json() == {"total_words": 2, "new_words": 1, "skipped_tokens": 0}

    words = _words(client, auth_headers)
    assert set(words) == {"мама", "папа", "сын"}
    assert words["мама"]["count"] == 3


def test_ingest_shares_word_dictionary_between_users(client: TestClient):
    alice = register_and_login(client, "alice", "password123")
    bob = register_and_login(client, "bob", "password123")
    client.post("/api/v1/ingest/text", json={"text": "мама"}, headers=alice)
    resp = client.post("/api/v1/ingest/text", json={"text": "мама"}, headers=bob)
    assert resp.json()["new_words"] == 0
    assert _words(client, bob)["мама"]["count"] == 2


def test_ingest_text_without_russian_words(client: TestClient, auth_headers: dict):
    resp = client.post("/api/v1/ingest/text", json={"text": "hello 123 !!!"}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == {"total_words": 0, "new_words": 0, "skipped_tokens": 2}


def test_ingest_validation(client: TestClient, auth_headers: dict):
    assert client.post("/api/v1/ingest/text", json={"text": ""}, headers=auth_headers).status_code == 422
    too_big = "а " * 1_000_001
    assert client.post("/api/v1/ingest/text", json={"text": too_big}, headers=auth_headers).status_code == 422


def test_ingest_large_text_in_batches(client: TestClient, auth_headers: dict):
    # 1200 разных слов — больше, чем один пакет (500), чтобы проверить несколько записей подряд
    letters = "абвгдежз"
    vocab = sorted(a + b + c + d for a in letters for b in letters for c in letters for d in letters[:3])[:1200]
    assert len(vocab) == 1200
    resp = client.post("/api/v1/ingest/text", json={"text": " ".join(vocab + vocab)}, headers=auth_headers)
    assert resp.json() == {"total_words": 2400, "new_words": 1200, "skipped_tokens": 0}
    words = _words(client, auth_headers)
    assert len(words) == 1200 and all(w["count"] == 2 for w in words.values())
