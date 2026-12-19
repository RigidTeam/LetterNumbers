from __future__ import annotations

import os
from typing import Any

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
_TIMEOUT = 10.0


class ApiError(RuntimeError):
    """Ошибка обращения к API или валидации на сервере."""


class AuthError(ApiError):
    """Сервер ответил 401: нет входа, токен просрочен или неверный логин/пароль."""


def _error_text(resp: httpx.Response) -> str:
    try:
        detail = resp.json().get("detail", resp.text)
    except (ValueError, AttributeError):
        return resp.text
    if isinstance(detail, list):  # ошибки валидации FastAPI приходят списком
        return "; ".join(str(item.get("msg", item)) if isinstance(item, dict) else str(item) for item in detail)
    return str(detail)


def _request_raw(
    method: str,
    path: str,
    *,
    token: str | None = None,
    timeout: float = _TIMEOUT,
    **kwargs: Any,
) -> httpx.Response:
    # Токен передаём аргументом, а не храним в модуле: модуль общий для всех
    # пользователей Streamlit, и глобальный токен перемешал бы их сессии.
    if token:
        kwargs["headers"] = {**kwargs.get("headers", {}), "Authorization": f"Bearer {token}"}
    try:
        resp = httpx.request(method, f"{API_BASE_URL}{path}", timeout=timeout, **kwargs)
    except httpx.HTTPError as exc:
        raise ApiError(f"Не удалось связаться с сервером API ({API_BASE_URL}): {exc}") from exc

    if resp.status_code == 401:
        raise AuthError(_error_text(resp))
    if resp.status_code >= 400:
        raise ApiError(_error_text(resp))

    return resp


def _request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    timeout: float = _TIMEOUT,
    **kwargs: Any,
) -> Any:
    return _request_raw(method, path, token=token, timeout=timeout, **kwargs).json()


# --- аутентификация ---------------------------------------------------------


def register(username: str, password: str) -> dict[str, Any]:
    return _request("POST", "/auth/register", json={"username": username, "password": password})


def login(username: str, password: str) -> dict[str, Any]:
    return _request("POST", "/auth/login", json={"username": username, "password": password})


def get_me(*, token: str | None) -> dict[str, Any]:
    return _request("GET", "/auth/me", token=token)


# --- расчёты и история ------------------------------------------------------


def get_alphabet() -> list[dict[str, Any]]:
    return _request("GET", "/alphabet")


def calculate_expression(expression: str, *, token: str | None = None) -> dict[str, Any]:
    return _request("POST", "/calc/expression", token=token, json={"expression": expression})


def apply_number_operation(
    *,
    parent_id: int | None,
    value: int | float,
    operation: str,
    operand: int | float | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "parent_id": parent_id,
        "value": value,
        "operation": operation,
        "operand": operand,
    }
    return _request("POST", "/calc/number-op", token=token, json=payload)


def get_calculations(limit: int = 50, *, token: str | None = None) -> list[dict[str, Any]]:
    return _request("GET", "/history/calculations", token=token, params={"limit": limit})


def get_words(limit: int = 100, offset: int = 0, *, token: str | None = None) -> list[dict[str, Any]]:
    return _request("GET", "/history/words", token=token, params={"limit": limit, "offset": offset})


def get_all_words(batch_size: int = 1000, *, token: str | None = None) -> list[dict[str, Any]]:
    all_rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        chunk = get_words(limit=batch_size, offset=offset, token=token)
        all_rows.extend(chunk)
        if len(chunk) < batch_size:
            break
        offset += batch_size
    return all_rows

def find_words(q: str, *, token: str | None = None) -> list[dict[str, Any]]:
    return _request("GET", "/history/words/find", token=token, params={"q": q})


def search_words(
    *,
    weight_from: int | None = None,
    weight_to: int | None = None,
    length_from: int | None = None,
    length_to: int | None = None,
    sort_by: str = "weight",
    order: str = "desc",
    limit: int = 100,
    offset: int = 0,
    token: str | None = None,
) -> list[dict[str, Any]]:
    payload = {
        "weight_from": weight_from,
        "weight_to": weight_to,
        "length_from": length_from,
        "length_to": length_to,
        "sort_by": sort_by,
        "order": order,
        "limit": limit,
        "offset": offset,
    }
    return _request("POST", "/history/words/search", token=token, json=payload)

# --- загрузка данных --------------------------------------------------------


def ingest_text(text: str, *, token: str | None = None) -> dict[str, Any]:
    """Отправляет часть текста на очистку и запись слов в БД."""
    return _request("POST", "/ingest/text", token=token, json={"text": text}, timeout=60.0)


# --- экспорт в CSV ----------------------------------------------------------


def export_calculations_csv(limit: int = 500, *, token: str | None = None) -> bytes:
    return _request_raw(
        "GET", "/export/calculations.csv", token=token, params={"limit": limit}
    ).content


def export_words_csv(
    *,
    min_weight: int | None = None,
    max_weight: int | None = None,
    token: str | None = None,
) -> bytes:
    params: dict[str, int] = {}
    if min_weight is not None:
        params["min_weight"] = min_weight
    if max_weight is not None:
        params["max_weight"] = max_weight
    return _request_raw("GET", "/export/words.csv", token=token, params=params).content
