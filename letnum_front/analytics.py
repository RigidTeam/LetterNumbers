"""Модуль аналитики по накопленной базе слов (требование методички)."""
from __future__ import annotations

import statistics
from collections import Counter
from typing import Any

import pandas as pd


def build_words_frame(words: list[dict[str, Any]]) -> pd.DataFrame:
    if not words:
        return pd.DataFrame(columns=["id", "word", "weight", "length", "count"])
    df = pd.DataFrame(words)
    return df[["id", "word", "weight", "length", "count"]].copy()


def aggregate_metrics(df: pd.DataFrame) -> dict[str, float | int | None]:
    if df.empty:
        return {
            "unique_words": 0, "total_occurrences": 0,
            "avg_weight": None, "min_weight": None, "max_weight": None,
            "median_weight": None, "std_weight": None, "avg_length": None,
        }
    weights = df["weight"].astype(float)
    return {
        "unique_words": int(df["word"].nunique()),
        "total_occurrences": int(df["count"].sum()),
        "avg_weight": round(float(weights.mean()), 2),
        "min_weight": int(weights.min()),
        "max_weight": int(weights.max()),
        "median_weight": round(float(statistics.median(weights)), 2),
        "std_weight": round(float(weights.std(ddof=0)), 2) if len(df) > 1 else 0.0,
        "avg_length": round(float(df["length"].mean()), 2),
    }


def weight_histogram(df: pd.DataFrame, bins: int = 20) -> pd.DataFrame:
    """Гистограмма распределения весов (для st.bar_chart)."""
    if df.empty:
        return pd.DataFrame(columns=["Диапазон", "Количество слов"])

    min_w = int(df["weight"].min())
    max_w = int(df["weight"].max())
    if min_w == max_w:
        return pd.DataFrame([{"Диапазон": str(min_w), "Количество слов": int(len(df))}])

    actual_bins = max(1, min(bins, int(df["weight"].nunique()), max_w - min_w))
    cut = pd.cut(df["weight"], bins=actual_bins, include_lowest=True)
    counts = cut.value_counts().sort_index()

    rows = [
        {
            "Диапазон": (
                str(round(interval.left))
                if round(interval.left) == round(interval.right)
                else f"{int(interval.left)}–{int(interval.right)}"
            ),
            "Количество слов": int(cnt),
        }
        for interval, cnt in counts.items()
    ]
    return pd.DataFrame(rows)


def top_heavy(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return df
    return df.nlargest(n, "weight")[["word", "weight", "length", "count"]].reset_index(drop=True)


def top_light(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return df
    return df.nsmallest(n, "weight")[["word", "weight", "length", "count"]].reset_index(drop=True)


def top_frequent(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return df
    return df.nlargest(n, "count")[["word", "weight", "count"]].reset_index(drop=True)


def top_letters(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["Буква", "Частота"])
    counter: Counter[str] = Counter()
    for _, row in df.iterrows():
        cnt = int(row["count"])
        for ch in str(row["word"]).lower():
            counter[ch] += cnt
    return pd.DataFrame(
        [{"Буква": ch.upper(), "Частота": freq} for ch, freq in counter.most_common(n)]
    )


def full_report(words: list[dict[str, Any]], top_n: int = 10, bins: int = 20) -> dict[str, Any]:
    df = build_words_frame(words)
    return {
        "dataframe": df,
        "metrics": aggregate_metrics(df),
        "histogram": weight_histogram(df, bins=bins),
        "top_heavy": top_heavy(df, top_n),
        "top_light": top_light(df, top_n),
        "top_frequent": top_frequent(df, top_n),
        "top_letters": top_letters(df, top_n),
    }