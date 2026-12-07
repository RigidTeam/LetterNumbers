from __future__ import annotations

ALPHABET = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"  # 33 буквы (Ё = 7)
LETTER_VALUE = {ch: i for i, ch in enumerate(ALPHABET, start=1)}


class ExpressionError(ValueError):
    """Понятная пользователю ошибка разбора или вычисления."""


def get_alphabet() -> list[dict[str, str | int]]:
    return [{"letter": ch, "value": i} for i, ch in enumerate(ALPHABET, start=1)]


def word_to_letter_values(word: str) -> list[int]:
    cleaned = (word or "").strip()
    if not cleaned:
        raise ExpressionError("Введите русское слово")
    values: list[int] = []
    for ch in cleaned.upper():
        if ch not in LETTER_VALUE:
            raise ExpressionError(f"Символ «{ch}» не из русского алфавита")
        values.append(LETTER_VALUE[ch])
    return values


def word_to_number(word: str) -> int:
    return sum(word_to_letter_values(word))


def word_to_breakdown(word: str) -> dict:
    cleaned = (word or "").strip()
    values = word_to_letter_values(cleaned)
    weight = sum(values)
    return {
        "word": cleaned.lower(),
        "letter_values": values,
        "weight": weight,
        "breakdown": f"{' + '.join(str(v) for v in values)} = {weight}",
    }
