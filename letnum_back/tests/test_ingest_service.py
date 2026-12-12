from __future__ import annotations

from app.services.ingest_service import ingest_text, iter_tokens


class FakeWords:
    """Имитация таблицы `words`: тот же контракт, что у add_word_batch."""

    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}
        self.batch_sizes: list[int] = []

    def flush(self, items: list[dict]) -> int:
        self.batch_sizes.append(len(items))
        new = 0
        for item in items:
            if item["word"] in self.rows:
                self.rows[item["word"]]["count"] += item["count"]
            else:
                self.rows[item["word"]] = dict(item)
                new += 1
        return new


def test_cleaning_filtering_and_weights():
    store = FakeWords()
    text = "Саша и Маша! Саша — это «Саша»; ёж, ЁЖ... Hello world 123 abc2 Привет2 a_b"
    result = ingest_text(text, store.flush)

    assert result.total_words == 8      # Саша x3, и, Маша, это, ёж x2
    assert result.new_words == 5        # саша, и, маша, это, ёж
    assert result.skipped_tokens == 7   # hello, world, 123, abc2, привет2, a, b
    assert set(store.rows) == {"саша", "и", "маша", "это", "ёж"}
    assert store.rows["саша"] == {"word": "саша", "weight": 47, "count": 3}
    assert store.rows["маша"]["weight"] == 42
    assert store.rows["ёж"]["weight"] == 15 and store.rows["ёж"]["count"] == 2  # Ё = 7, Ж = 8
    assert not any(w in store.rows for w in ("hello", "123", "abc2", "привет2"))


def test_hyphenated_words_are_split():
    store = FakeWords()
    ingest_text("кто-то", store.flush)
    assert set(store.rows) == {"кто", "то"}


def test_repeated_load_increments_count_without_new_words():
    store = FakeWords()
    first = ingest_text("мама мама папа", store.flush)
    second = ingest_text("мама сын", store.flush)
    assert (first.total_words, first.new_words) == (3, 2)
    assert (second.total_words, second.new_words) == (2, 1)
    assert {w: r["count"] for w, r in store.rows.items()} == {"мама": 3, "папа": 1, "сын": 1}


def test_small_batches_give_same_result_and_no_duplicates():
    store = FakeWords()
    result = ingest_text("а б в а б в а б в г д е", store.flush, batch_size=2)
    assert max(store.batch_sizes) <= 2 and len(store.batch_sizes) > 1
    assert result.total_words == 12 and result.new_words == 6
    assert len(store.rows) == 6 and store.rows["а"]["count"] == 3 and store.rows["г"]["count"] == 1


def test_empty_garbage_and_too_long_tokens():
    store = FakeWords()
    assert ingest_text("", store.flush).total_words == 0
    garbage = ingest_text("123 !!! hello", store.flush)
    assert (garbage.total_words, garbage.new_words, garbage.skipped_tokens) == (0, 0, 2)
    assert ingest_text("а" * 65, store.flush).skipped_tokens == 1
    assert ingest_text("а" * 64, store.flush).total_words == 1
    assert store.batch_sizes == [1]  # пустые пачки в БД не отправляются


def test_windows_and_mixed_line_endings_and_csv_delimiters():
    tokens = list(iter_tokens("мама\r\nпапа\rсын\tдочь;брат,сестра\n"))
    assert tokens == ["мама", "папа", "сын", "дочь", "брат", "сестра"]


def test_large_text_is_flushed_in_batches():
    store = FakeWords()
    vocab = [f"{a}{b}{c}" for a in "абвгдежз" for b in "абвгдежз" for c in "абвгдежз"]  # 512
    text = " ".join(vocab * 3)
    result = ingest_text(text, store.flush)
    assert result.total_words == 1536 and result.new_words == 512
    assert max(store.batch_sizes) <= 500 and len(store.batch_sizes) >= 3
    assert all(r["count"] == 3 for r in store.rows.values())
