from __future__ import annotations

from fastapi.testclient import TestClient


def register_and_login(client: TestClient, username: str = "ivan", password: str = "password123") -> dict:
    """Регистрирует пользователя, входит и возвращает заголовки с токеном."""
    resp = client.post("/api/v1/auth/register", json={"username": username, "password": password})
    assert resp.status_code == 201, resp.text
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}
