"""
Буквоцифры — интерфейс на Streamlit (задача #5).

Запуск: streamlit run letnum_front/app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from api_client import (
    ApiError,
    apply_number_operation,
    calculate_expression,
    get_alphabet,
    get_calculations,
    get_words,
)

st.set_page_config(page_title="Буквоцифры", page_icon="🔤", layout="wide")

st.title("🔤 Буквоцифры")
st.caption(
    "Каждая буква — это её номер в алфавите (А=1 … Ё=7 … Я=33). "
    "Слово превращается в число, а с числами можно считать."
)

EXAMPLES = ["Саша + Маша", "Мама * 2", "(Кот + Пёс) / 3", "Дом - 10"]

NUMBER_OPS: dict[str, tuple[str, bool]] = {
    "add": ("+ N (сложение)", True),
    "sub": ("- N (вычитание)", True),
    "mul": ("* N (умножение)", True),
    "div": ("/ N (деление)", True),
    "pow": ("** N (степень)", True),
    "mod": ("% N (остаток)", True),
    "digit_sum": ("Сумма цифр числа", False),
    "is_even": ("Проверка на четность", False),
    "is_prime": ("Проверка на простоту", False),
}

if "expr" not in st.session_state:
    st.session_state.expr = ""
if "last" not in st.session_state:
    st.session_state.last = None
if "last_op" not in st.session_state:
    st.session_state.last_op = None


def set_example(text: str) -> None:
    st.session_state.expr = text


# ---------------------------- Боковая панель -------------------------------
with st.sidebar:
    st.header("Алфавит")
    st.caption("33 буквы и их значения")
    try:
        alphabet = get_alphabet()
        alphabet_df = pd.DataFrame(alphabet).rename(columns={"letter": "Буква", "value": "Число"})
        st.dataframe(alphabet_df, hide_index=True, height=520, use_container_width=True)
    except ApiError as err:
        st.warning(str(err))

# ------------------------------ Основной экран -----------------------------
left, right = st.columns([1, 1.2], gap="large")

with left:
    st.subheader("Калькулятор")

    st.text_input(
        "Выражение",
        key="expr",
        placeholder="Например: Саша + Маша",
        help="Русские слова, числа, + - * / и скобки",
    )

    calc_clicked = st.button("Вычислить", type="primary", use_container_width=True)

    st.caption("Примеры:")
    cols = st.columns(len(EXAMPLES))
    for col, ex in zip(cols, EXAMPLES):
        col.button(ex, on_click=set_example, args=(ex,), key=f"ex_{ex}", use_container_width=True)

    if calc_clicked:
        try:
            st.session_state.last = calculate_expression(st.session_state.expr)
            st.session_state.last_op = None
        except ApiError as err:
            st.session_state.last = None
            st.session_state.last_op = None
            st.error(f"Не получилось посчитать: {err}")

    last = st.session_state.last
    if last:
        st.metric(label=last["expression"], value=last["result"])
        st.code(last["breakdown"], language=None)

        if last.get("words"):
            st.caption("Как посчитали слова:")
            words_df = pd.DataFrame(
                [
                    {
                        "Слово": w["raw"],
                        "По буквам": " + ".join(str(v) for v in w["letter_values"]),
                        "Вес": w["weight"],
                    }
                    for w in last["words"]
                ]
            )
            st.dataframe(words_df, hide_index=True, use_container_width=True)

        st.divider()
        st.subheader("Операции над итоговым числом")
        op_code = st.selectbox(
            "Операция",
            options=list(NUMBER_OPS.keys()),
            format_func=lambda k: NUMBER_OPS[k][0],
        )
        needs_operand = NUMBER_OPS[op_code][1]
        operand = (
            st.number_input("Второе число (N)", value=2.0, step=1.0)
            if needs_operand
            else None
        )
        if st.button("Применить к числу", use_container_width=True):
            try:
                st.session_state.last_op = apply_number_operation(
                    parent_id=last["calculation_id"],
                    value=last["result"],
                    operation=op_code,
                    operand=operand,
                )
            except ApiError as err:
                st.session_state.last_op = None
                st.error(f"Ошибка операции: {err}")

        last_op = st.session_state.last_op
        if last_op:
            st.success(f"{last_op['breakdown']}")

with right:
    tab_calc, tab_words = st.tabs(["История вычислений", "База слов"])

    with tab_calc:
        try:
            history = get_calculations()
        except ApiError as err:
            history = []
            st.warning(str(err))

        if history:
            df = pd.DataFrame(history).rename(
                columns={
                    "id": "ID",
                    "parent_id": "Родитель",
                    "expression": "Выражение",
                    "breakdown": "Расшифровка",
                    "result": "Результат",
                    "operation_type": "Тип",
                    "created_at": "Дата и время",
                }
            )
            st.dataframe(df, hide_index=True, use_container_width=True, height=460)
            st.caption(f"Записей: {len(df)}")
        else:
            st.info("Пока пусто. Посчитайте что-нибудь слева, и запись появится здесь.")

    with tab_words:
        try:
            words = get_words()
        except ApiError as err:
            words = []
            st.warning(str(err))

        if words:
            wdf = pd.DataFrame(words).rename(
                columns={
                    "id": "ID",
                    "word": "Слово",
                    "weight": "Вес",
                    "length": "Длина",
                    "count": "Встречаемость",
                    "created_at": "Добавлено",
                }
            )
            st.dataframe(wdf, hide_index=True, use_container_width=True, height=460)
            st.caption(f"Уникальных слов: {len(wdf)}")
        else:
            st.info("Слова появятся здесь после первого вычисления.")
