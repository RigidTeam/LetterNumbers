"""
Буквоцифры — интерфейс на Streamlit (задача #5).

Запуск: streamlit run letnum_front/app.py
"""

from __future__ import annotations
from analytics import full_report
import pandas as pd
import streamlit as st

from api_client import (
    ApiError,
    AuthError,
    apply_number_operation,
    calculate_expression,
    find_words,
    get_all_words,
    get_alphabet,
    get_calculations,
    get_me,
    get_words,
    search_words,
    ingest_text,
    login,
    register,
)
from ingest_utils import chunk_text, decode_bytes

st.set_page_config(page_title="Буквоцифры", page_icon="🔤", layout="wide")

st.title("🔤 Буквоцифры")
st.caption(
    "Каждая буква — это её номер в алфавите (А=1 … Ё=7 … Я=33). "
    "Слово превращается в число, а с числами можно считать."
)



# ------------------------------ Аутентификация -----------------------------
def logout(notice: str | None = None) -> None:
    """Сбрасывает сессию (токен и всё остальное). notice покажется на странице входа."""
    st.session_state.clear()
    if notice:
        st.session_state["auth_notice"] = notice


def start_session(username: str, password: str) -> None:
    data = login(username, password)
    st.session_state.token = data["access_token"]
    st.rerun()


def render_login() -> None:
    notice = st.session_state.pop("auth_notice", None)
    if notice:
        st.warning(notice)
    st.info("Войдите или зарегистрируйтесь, чтобы пользоваться калькулятором. История у каждого пользователя своя.")

    tab_in, tab_up = st.tabs(["Вход", "Регистрация"])

    with tab_in:
        with st.form("login_form"):
            username = st.text_input("Логин")
            password = st.text_input("Пароль", type="password")
            submitted = st.form_submit_button("Войти", type="primary", use_container_width=True)
        if submitted:
            try:
                start_session(username, password)
            except ApiError as err:
                st.error(str(err))

    with tab_up:
        with st.form("register_form"):
            new_username = st.text_input("Логин", help="3-32 символа: буквы, цифры, точка, дефис, подчёркивание")
            new_password = st.text_input("Пароль", type="password", help="Не короче 8 символов")
            repeat = st.text_input("Повторите пароль", type="password")
            created = st.form_submit_button("Зарегистрироваться", type="primary", use_container_width=True)
        if created:
            if new_password != repeat:
                st.error("Пароли не совпадают")
            else:
                try:
                    register(new_username, new_password)
                    start_session(new_username, new_password)
                except ApiError as err:
                    st.error(str(err))


token = st.session_state.get("token")
if not token:
    render_login()
    st.stop()

try:
    me = get_me(token=token)
except AuthError:
    logout("Сессия истекла. Войдите снова.")
    st.rerun()
except ApiError as err:
    st.error(str(err))
    st.stop()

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
if "ingest_summary" not in st.session_state:
    st.session_state.ingest_summary = None


def set_example(text: str) -> None:
    st.session_state.expr = text


# ---------------------------- Боковая панель -------------------------------
with st.sidebar:
    st.markdown(f"👤 **{me['username']}**")
    if st.button("Выйти", use_container_width=True):
        logout()
        st.rerun()
    st.divider()
    st.header("Алфавит")
    st.caption("33 буквы и их значения")
    try:
        alphabet = get_alphabet()
        alphabet_df = pd.DataFrame(alphabet).rename(columns={"letter": "Буква", "value": "Число"})
        st.dataframe(alphabet_df, hide_index=True, height=520, use_container_width=True)
    except ApiError as err:
        st.warning(str(err))

# ------------------------------ Загрузка данных ----------------------------
def run_ingest(source_text: str) -> None:
    """Режет текст на части, отправляет их по очереди и показывает прогресс."""
    chunks = list(chunk_text(source_text))
    progress = st.progress(0.0, text="Загрузка…")
    summary = {"total": 0, "new": 0, "skipped": 0, "done": 0, "parts": len(chunks), "error": None}
    try:
        for chunk in chunks:
            result = ingest_text(chunk, token=token)
            summary["total"] += result["total_words"]
            summary["new"] += result["new_words"]
            summary["skipped"] += result["skipped_tokens"]
            summary["done"] += 1
            progress.progress(summary["done"] / len(chunks), text=f"Обработано частей: {summary['done']} из {len(chunks)}")
    except AuthError:
        logout("Сессия истекла. Войдите снова.")
        st.rerun()
    except ApiError as err:
        summary["error"] = str(err)
    st.session_state.ingest_summary = summary
    st.rerun()  # перерисовать вкладки «База слов» и «Аналитика» с новыми данными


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
            st.session_state.last = calculate_expression(st.session_state.expr, token=token)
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
                    token=token,
                )
            except ApiError as err:
                st.session_state.last_op = None
                st.error(f"Ошибка операции: {err}")

        last_op = st.session_state.last_op
        if last_op:
            st.success(f"{last_op['breakdown']}")

with right:
    tab_calc, tab_words, tab_search, tab_analytics, tab_upload = st.tabs(
        ["История вычислений", "База слов", "Поиск слов","Аналитика", "Загрузка данных"]
    )

    with tab_calc:
        try:
            history = get_calculations(token=token)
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
            st.download_button(
                "Скачать историю (CSV)",
                data=df.to_csv(index=False).encode("utf-8-sig"),
                file_name="calculations.csv",
                mime="text/csv",
                use_container_width=True,
            )
        else:
            st.info("Пока пусто. Посчитайте что-нибудь слева, и запись появится здесь.")

    with tab_words:
        try:
            words = get_all_words(token=token)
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
            f1, f2 = st.columns(2)
            min_w = int(wdf["Вес"].min())
            max_w = int(wdf["Вес"].max())
            w_from = f1.number_input("Вес от", min_value=0, value=min_w, step=1)
            w_to = f2.number_input("Вес до", min_value=0, value=max_w, step=1)
            filtered_wdf = wdf[(wdf["Вес"] >= w_from) & (wdf["Вес"] <= w_to)]

            st.dataframe(filtered_wdf, hide_index=True, use_container_width=True, height=420)
            st.caption(f"Показано слов: {len(filtered_wdf)} из {len(wdf)}")
            st.download_button(
                "Скачать выборку слов (CSV)",
                data=filtered_wdf.to_csv(index=False).encode("utf-8-sig"),
                file_name="words.csv",
                mime="text/csv",
                use_container_width=True,
            )
        else:
            st.info("Слова появятся здесь после первого вычисления.")

    with tab_search:
        st.subheader("🔍 Поиск слов с одинаковым числовым весом")

        # --- Поиск по слову или числу ---
        st.caption(
            "Введите число (например, 47) или слово (например, Саша) — "
            "найдём все слова с таким же весом."
        )
        q = st.text_input("Слово или число", key="search_q", placeholder="47 или Саша")
        if st.button("Найти", key="btn_find", use_container_width=True):
            if q.strip():
                try:
                    found = find_words(q.strip(), token=token)
                    if found:
                        fdf = pd.DataFrame(found).rename(columns={
                            "id": "ID", "word": "Слово", "weight": "Вес",
                            "length": "Длина", "count": "Встречаемость",
                            "created_at": "Добавлено",
                        })
                        st.success(f"Найдено слов: {len(found)}")
                        st.dataframe(fdf, hide_index=True, use_container_width=True)
                    else:
                        st.info("Совпадений не найдено.")
                except ApiError as err:
                    st.error(f"Ошибка поиска: {err}")

        st.divider()

        # --- Гибкая выборка ---
        st.subheader("Гибкая выборка")

        f1, f2 = st.columns(2)
        weight_from = f1.number_input("Вес от", min_value=1, value=1, step=1, key="wf")
        weight_to = f2.number_input("Вес до", min_value=1, value=100, step=1, key="wt")

        f3, f4 = st.columns(2)
        length_from = f3.number_input("Длина от", min_value=1, value=1, step=1, key="lf")
        length_to = f4.number_input("Длина до", min_value=1, value=20, step=1, key="lt")

        sort_options = {
            "weight": "По весу",
            "word": "По алфавиту",
            "count": "По частоте",
        }
        sort_by = st.selectbox(
            "Сортировка",
            options=list(sort_options.keys()),
            format_func=lambda k: sort_options[k],
            key="sort_by",
        )
        order = st.radio(
            "Порядок",
            options=["desc", "asc"],
            format_func=lambda v: "По убыванию" if v == "desc" else "По возрастанию",
            horizontal=True,
            key="order",
        )

        if st.button("Применить фильтр", key="btn_search", use_container_width=True):
            try:
                rows = search_words(
                    weight_from=int(weight_from),
                    weight_to=int(weight_to),
                    length_from=int(length_from),
                    length_to=int(length_to),
                    sort_by=sort_by,
                    order=order,
                    token=token,
                )
                if rows:
                    sdf = pd.DataFrame(rows).rename(columns={
                        "id": "ID", "word": "Слово", "weight": "Вес",
                        "length": "Длина", "count": "Встречаемость",
                        "created_at": "Добавлено",
                    })
                    st.success(f"Найдено слов: {len(rows)}")
                    st.dataframe(sdf, hide_index=True, use_container_width=True)
                else:
                    st.info("По заданным фильтрам ничего не найдено.")
            except ApiError as err:
                st.error(f"Ошибка выборки: {err}")

    with tab_analytics:
        st.subheader("Аналитика по базе слов")
        st.caption("Метрики весов считаются по уникальным словам, частоты букв — с учётом повторений.")

        try:
            words_raw = get_all_words(token=token)
        except ApiError as err:
            words_raw = []
            st.warning(str(err))

        if not words_raw:
            st.info("Нет данных для анализа. Сначала посчитайте несколько выражений.")
        else:
            report = full_report(words_raw, top_n=10, bins=20)
            m = report["metrics"]

            # --- KPI-метрики ---
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Уникальных слов", m["unique_words"])
            c2.metric("Всего вхождений", m["total_occurrences"])
            c3.metric("Средний вес", m["avg_weight"])
            c4.metric("Медиана веса", m["median_weight"])
            c5.metric("Ст. отклонение", m["std_weight"])

            c6, c7, c8 = st.columns(3)
            c6.metric("Мин. вес", m["min_weight"])
            c7.metric("Макс. вес", m["max_weight"])
            c8.metric("Средняя длина", m["avg_length"])

            st.divider()
            # --- Гистограмма распределения весов ---
            st.subheader("Распределение весов слов")
            hist = report["histogram"]
            if not hist.empty:
                st.bar_chart(hist.set_index("Диапазон")["Количество слов"], height=320)
                st.caption("Количество уникальных слов в каждом диапазоне весов")

            st.divider()

            # --- Рейтинги ---
            r1, r2 = st.columns(2)

            with r1:
                st.subheader("🏋️ Топ-10 самых «тяжёлых»")
                st.dataframe(
                    report["top_heavy"].rename(
                        columns={"word": "Слово", "weight": "Вес",
                                 "length": "Длина", "count": "Встречаемость"}
                    ),
                    hide_index=True, use_container_width=True,
                )

                st.subheader("🔥 Топ-10 частых слов")
                st.dataframe(
                    report["top_frequent"].rename(
                        columns={"word": "Слово", "weight": "Вес", "count": "Встречаемость"}
                    ),
                    hide_index=True, use_container_width=True,
                )
            with r2:
                st.subheader("🪶 Топ-10 самых «лёгких»")
                st.dataframe(
                    report["top_light"].rename(
                        columns={"word": "Слово", "weight": "Вес",
                                 "length": "Длина", "count": "Встречаемость"}
                    ),
                    hide_index=True, use_container_width=True,
                )

                st.subheader("🔤 Топ-10 частых букв")
                letters = report["top_letters"]
                if not letters.empty:
                    st.bar_chart(letters.set_index("Буква")["Частота"], height=300)
                    st.dataframe(letters, hide_index=True, use_container_width=True)

    with tab_upload:
        st.subheader("Загрузка слов в базу")
        st.caption(
            "Текст очищается от знаков препинания, остаются только русские слова "
            "(числа и латиница отбрасываются). Для каждого слова считается вес, слова записываются в базу "
            "пакетами. Повторы не создают дубликатов, а увеличивают счётчик встречаемости."
        )
        uploaded = st.file_uploader("Файл .txt или .csv", type=["txt", "csv"])
        pasted = st.text_area(
            "…или вставьте текст",
            height=160,
            placeholder="Вставьте большой текст сюда",
            help="Если выбран файл, этот текст не используется.",
        )

        if st.button("Загрузить в базу", type="primary", use_container_width=True):
            source_text = decode_bytes(uploaded.getvalue()) if uploaded is not None else pasted
            if source_text.strip():
                run_ingest(source_text)
            else:
                st.warning("Выберите файл или вставьте текст.")

        summary = st.session_state.ingest_summary
        if summary:
            if summary["error"]:
                st.error(
                    f"Загрузка прервана: {summary['error']}. "
                    f"Успели обработаться части: {summary['done']} из {summary['parts']}, они уже в базе."
                )
            else:
                st.success("Загрузка завершена")
            m1, m2, m3 = st.columns(3)
            m1.metric("Слов обработано", summary["total"])
            m2.metric("Новых слов в базе", summary["new"])
            m3.metric("Отброшено при очистке", summary["skipped"])
