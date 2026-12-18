from __future__ import annotations

import os
from typing import Any

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
_TIMEOUT = 10.0


class ApiError(RuntimeError):
    """Ошибка обращения к API или валидации на сервере."""


def _request(method: str, path: str, **kwargs: Any) -> Any:
    try:
        resp = httpx.request(method, f"{API_BASE_URL}{path}", timeout=_TIMEOUT, **kwargs)
    except httpx.HTTPError as exc:
        raise ApiError(f"Не удалось связаться с сервером API ({API_BASE_URL}): {exc}") from exc

    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except ValueError:
            detail = resp.text
        raise ApiError(str(detail))

    return resp.json()


def get_alphabet() -> list[dict[str, Any]]:
    return _request("GET", "/alphabet")


def calculate_expression(expression: str) -> dict[str, Any]:
    return _request("POST", "/calc/expression", json={"expression": expression})


def apply_number_operation(
    *,
    parent_id: int | None,
    value: int | float,
    operation: str,
    operand: int | float | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "parent_id": parent_id,
        "value": value,
        "operation": operation,
        "operand": operand,
    }
    return _request("POST", "/calc/number-op", json=payload)


def get_calculations(limit: int = 50) -> list[dict[str, Any]]:
    return _request("GET", "/history/calculations", params={"limit": limit})


def get_words(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    return _request("GET", "/history/words", params={"limit": limit, "offset": offset})


def get_all_words(batch_size: int = 1000) -> list[dict[str, Any]]:
    all_rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        chunk = get_words(limit=batch_size, offset=offset)
        all_rows.extend(chunk)
        if len(chunk) < batch_size:
            break
        offset += batch_size
    return all_rows

def find_words(q: str) -> list[dict[str, Any]]:
    return _request("GET", "/history/words/find", params={"q": q})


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
    return _request("POST", "/history/words/search", json=payload)