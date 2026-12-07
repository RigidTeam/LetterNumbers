from __future__ import annotations

import math
import re

ALPHABET = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"  # 33 буквы (Ё = 7)
LETTER_VALUE = {ch: i for i, ch in enumerate(ALPHABET, start=1)}

_TOKEN_RE = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([A-Za-zА-Яа-яЁё]+)|(.))")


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


def _normalize_number(value: int | float) -> int | float:
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        return round(value, 6)
    return value


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:
            break
        num, word, other = m.groups()
        if num:
            tokens.append(("num", num))
        elif word:
            tokens.append(("word", word))
        elif other and not other.isspace():
            if other not in "+-*/()":
                raise ExpressionError(f"Недопустимый символ «{other}»")
            tokens.append(("op", other))
        pos = m.end()
    return tokens


class _Parser:
    """Рекурсивный спуск: выражение -> слагаемые -> множители -> атомы."""

    def __init__(self, tokens: list[tuple[str, str]]):
        self.tokens = tokens
        self.i = 0
        self.words: list[dict] = []

    def _peek(self) -> tuple[str | None, str | None]:
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def _next(self) -> tuple[str | None, str | None]:
        tok = self._peek()
        self.i += 1
        return tok

    def parse(self) -> int | float:
        if not self.tokens:
            raise ExpressionError("Введите выражение")
        value = self._expr()
        if self.i != len(self.tokens):
            raise ExpressionError("Лишние символы в конце выражения")
        return value

    def _expr(self) -> int | float:
        value = self._term()
        while self._peek() in (("op", "+"), ("op", "-")):
            op = self._next()[1]
            rhs = self._term()
            value = value + rhs if op == "+" else value - rhs
        return value

    def _term(self) -> int | float:
        value = self._atom()
        while self._peek() in (("op", "*"), ("op", "/")):
            op = self._next()[1]
            rhs = self._atom()
            if op == "*":
                value *= rhs
            else:
                if rhs == 0:
                    raise ExpressionError("Деление на ноль")
                value /= rhs
        return value

    def _atom(self) -> int | float:
        kind, val = self._next()
        if kind == "num" and val is not None:
            return float(val) if "." in val else int(val)
        if kind == "word" and val is not None:
            letter_values = word_to_letter_values(val)
            weight = sum(letter_values)
            self.words.append(
                {
                    "word": val.lower(),
                    "raw": val,
                    "letter_values": letter_values,
                    "weight": weight,
                    "position": len(self.words),
                }
            )
            return weight
        if (kind, val) == ("op", "-"):
            return -self._atom()
        if (kind, val) == ("op", "+"):
            return self._atom()
        if (kind, val) == ("op", "("):
            value = self._expr()
            if self._next() != ("op", ")"):
                raise ExpressionError("Не закрыта скобка")
            return value
        raise ExpressionError("Ожидалось слово, число или скобка")


def _format_tokens(tokens: list[tuple[str, str]], words: list[dict], *, as_letters: bool) -> str:
    parts: list[str] = []
    word_idx = 0
    prev_kind: str | None = None
    prev_val: str | None = None

    for kind, val in tokens:
        if kind == "word":
            item = words[word_idx]
            word_idx += 1
            rendered = (
                f"({' + '.join(str(v) for v in item['letter_values'])})"
                if as_letters
                else str(item["weight"])
            )
            parts.append(rendered)
        elif kind == "num":
            parts.append(val)
        elif val == "(":
            parts.append("(")
        elif val == ")":
            parts.append(")")
        else:
            is_unary = prev_kind is None or (prev_kind == "op" and prev_val != ")")
            if is_unary:
                parts.append(val)
            else:
                parts.append(f" {val} ")
        prev_kind, prev_val = kind, val

    return "".join(parts)


def evaluate_expression(text: str) -> dict:
    cleaned = (text or "").strip()
    tokens = _tokenize(cleaned)
    parser = _Parser(tokens)
    result = _normalize_number(parser.parse())

    if parser.words:
        letters_expr = _format_tokens(tokens, parser.words, as_letters=True)
        weights_expr = _format_tokens(tokens, parser.words, as_letters=False)
        breakdown = (
            f"{letters_expr} = {result}"
            if weights_expr == str(result)
            else f"{letters_expr} = {weights_expr} = {result}"
        )
    else:
        weights_expr = _format_tokens(tokens, parser.words, as_letters=False)
        breakdown = f"{weights_expr} = {result}"

    return {
        "expression": cleaned,
        "breakdown": breakdown,
        "result": result,
        "words": parser.words,
    }


def _require_int(value: int | float, label: str) -> int:
    normalized = _normalize_number(value)
    if not isinstance(normalized, int):
        raise ExpressionError(f"Операция «{label}» доступна только для целых чисел")
    return normalized


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0:
        return False
    for d in range(3, math.isqrt(n) + 1, 2):
        if n % d == 0:
            return False
    return True


def apply_number_operation(
    value: int | float,
    operation: str,
    operand: int | float | None = None,
) -> dict:
    base = _normalize_number(value)

    if operation in ("add", "sub", "mul", "div", "pow", "mod"):
        if operand is None:
            raise ExpressionError("Для этой операции нужно указать второе число")
        op_val = _normalize_number(operand)

        if operation == "add":
            res = _normalize_number(base + op_val)
            sym = "+"
        elif operation == "sub":
            res = _normalize_number(base - op_val)
            sym = "-"
        elif operation == "mul":
            res = _normalize_number(base * op_val)
            sym = "*"
        elif operation == "div":
            if op_val == 0:
                raise ExpressionError("Деление на ноль")
            res = _normalize_number(base / op_val)
            sym = "/"
        elif operation == "pow":
            if abs(op_val) > 100:
                raise ExpressionError("Степень должна быть в диапазоне от -100 до 100")
            res = _normalize_number(base**op_val)
            sym = "**"
        else:
            if op_val == 0:
                raise ExpressionError("Деление на ноль")
            res = _normalize_number(base % op_val)
            sym = "%"

        expr = f"{base} {sym} {op_val}"
        return {"expression": expr, "breakdown": f"{expr} = {res}", "operation_type": operation, "result": res}

    if operation == "digit_sum":
        n = _require_int(base, "сумма цифр")
        digits = [int(ch) for ch in str(abs(n))]
        res = sum(digits)
        return {
            "expression": f"digit_sum({n})",
            "breakdown": f"{' + '.join(str(d) for d in digits)} = {res}",
            "operation_type": operation,
            "result": res,
        }

    if operation == "is_even":
        n = _require_int(base, "четность")
        res = n % 2 == 0
        verdict = "четное" if res else "нечетное"
        return {
            "expression": f"is_even({n})",
            "breakdown": f"{n}: {verdict}",
            "operation_type": operation,
            "result": res,
        }

    if operation == "is_prime":
        n = _require_int(base, "простота")
        res = _is_prime(n)
        verdict = "простое" if res else "не простое"
        return {
            "expression": f"is_prime({n})",
            "breakdown": f"{n}: {verdict}",
            "operation_type": operation,
            "result": res,
        }

    raise ExpressionError(f"Неизвестная операция «{operation}»")
