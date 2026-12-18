"""
Поток данных: текст -> слова -> очистка -> вес -> пакетная запись.

Модуль не знает про БД: запись в неё передаётся функцией `flush`. Поэтому
весь пайплайн проверяется обычными тестами без базы.

Этапы:
1. Ввод. Текст читается построчно, без разбиения всего текста на список строк.
2. Очистка. Знаки препинания, кавычки, тире и пробелы служат разделителями.
   Дефисные слова разбиваются на части: «кто-то» -> «кто», «то».
3. Фильтр. Остаются только слова из русских букв (а-я, ё). Латиница, цифры,
   смеси вроде «abc», «123», «Привет2» и слишком длинные токены отбрасываются.
4. Вес. Для каждого слова считается число (сумма номеров букв).
5. Пакетная запись. Слова накапливаются со счётчиком и пишутся в БД пачками.
"""

from __future__ import annotations

import io
import re
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from app.services.core_service import word_to_number

BATCH_SIZE = 500  # слов в одной записи (меньше лимита SQLite на параметры запроса)
MAX_WORD_LENGTH = 64

# Серия букв и цифр. Подчёркивание исключено: это тоже «символ слова» для \w.
_TOKEN_RE = re.compile(r"[^\W_]+")
_RU_WORD_RE = re.compile(r"[а-яё]+")

# Принимает пачку [{"word", "weight", "count"}], возвращает, сколько слов оказалось новыми.
FlushFn = Callable[[list[dict]], int]


@dataclass
class IngestResult:
    total_words: int      # русских слов обработано (с повторами)
    new_words: int        # уникальных слов, которых раньше не было в базе
    skipped_tokens: int   # отброшено при очистке (латиница, числа, мусор)


def iter_tokens(text: str) -> Iterator[str]:
    """Лениво отдаёт «сырые» токены: серии букв и цифр между знаками препинания."""
    for line in io.StringIO(text):
        yield from _TOKEN_RE.findall(line)


def ingest_text(text: str, flush: FlushFn, batch_size: int = BATCH_SIZE) -> IngestResult:
    batch: Counter[str] = Counter()
    total = skipped = new = 0

    def flush_batch() -> None:
        nonlocal new
        if not batch:
            return
        items = [
            {"word": word, "weight": word_to_number(word), "count": count}
            for word, count in batch.items()
        ]
        new += flush(items)
        batch.clear()

    for token in iter_tokens(text):
        word = token.lower()
        if len(word) > MAX_WORD_LENGTH or not _RU_WORD_RE.fullmatch(word):
            skipped += 1
            continue
        total += 1
        batch[word] += 1
        if len(batch) >= batch_size:
            flush_batch()

    flush_batch()
    return IngestResult(total_words=total, new_words=new, skipped_tokens=skipped)
