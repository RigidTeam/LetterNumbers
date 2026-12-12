from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ingest_utils import chunk_text, decode_bytes


def test_decode_utf8_with_and_without_bom():
    assert decode_bytes("Привет, мир".encode("utf-8")) == "Привет, мир"
    assert decode_bytes("\ufeffПривет".encode("utf-8")) == "Привет"  # BOM из Excel не попадает в текст


def test_decode_cp1251_fallback():
    assert decode_bytes("Привет, мир".encode("cp1251")) == "Привет, мир"


def test_chunks_split_on_line_boundaries_and_lose_nothing():
    text = "".join(f"слово{i % 10}\n" for i in range(1000))
    chunks = list(chunk_text(text, max_chars=500))
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    assert "".join(chunks) == text
    assert all(c.endswith("\n") for c in chunks)  # слова не разорваны


def test_small_and_empty_text():
    assert list(chunk_text("мама мыла раму")) == ["мама мыла раму"]
    assert list(chunk_text("")) == []


def test_single_huge_line_is_split_at_delimiters():
    text = ",".join(["мама"] * 5000)  # CSV в одну строку без переводов строки
    chunks = list(chunk_text(text, max_chars=1000))
    assert len(chunks) > 1 and all(len(c) <= 1000 for c in chunks)
    assert "".join(chunks) == text
    assert all(c.split(",")[-1] in ("мама", "") for c in chunks)  # ни одно слово не разрезано


def test_line_without_any_delimiter_is_hard_cut():
    chunks = list(chunk_text("а" * 2500, max_chars=1000))
    assert [len(c) for c in chunks] == [1000, 1000, 500]
