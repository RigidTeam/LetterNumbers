"""Подготовка загружаемых файлов: расшифровка байтов и нарезка на части."""

from __future__ import annotations

from collections.abc import Iterator

# Меньше лимита сервера (2 млн символов на запрос) с большим запасом: часть по
# 200 тысяч символов обрабатывается быстро, а по ним строится индикатор прогресса.
DEFAULT_CHUNK_CHARS = 200_000

_BREAK_CHARS = " \t\r\n,;.!?"


def decode_bytes(raw: bytes) -> str:
    """UTF-8 (в том числе с BOM), а если не вышло, то cp1251: так часто сохраняют русские CSV в Excel."""
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _split_long_line(line: str, max_chars: int) -> Iterator[str]:
    """Строка длиннее лимита (например, CSV в одну строку) режется по ближайшему разделителю."""
    while len(line) > max_chars:
        cut = max(line.rfind(ch, 0, max_chars) for ch in _BREAK_CHARS)
        cut = cut + 1 if cut > 0 else max_chars  # нет разделителя: режем жёстко
        yield line[:cut]
        line = line[cut:]
    if line:
        yield line


def chunk_text(text: str, max_chars: int = DEFAULT_CHUNK_CHARS) -> Iterator[str]:
    """Делит текст на части не длиннее max_chars по границам строк (слова не разрываются)."""
    buffer: list[str] = []
    size = 0
    for line in text.splitlines(keepends=True):
        for piece in _split_long_line(line, max_chars):
            if buffer and size + len(piece) > max_chars:
                yield "".join(buffer)
                buffer, size = [], 0
            buffer.append(piece)
            size += len(piece)
    if buffer:
        yield "".join(buffer)
