from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analytics import aggregate_metrics, build_words_frame, full_report, top_letters, weight_histogram


def test_empty_analytics_report():
    report = full_report([])
    assert report["metrics"]["unique_words"] == 0
    assert report["metrics"]["total_occurrences"] == 0
    assert report["metrics"]["avg_weight"] is None
    assert report["histogram"].empty
    assert report["top_letters"].empty


def test_uniform_weights_histogram_has_single_bucket():
    df = build_words_frame(
        [
            {"id": 1, "word": "саша", "weight": 47, "length": 4, "count": 2},
            {"id": 2, "word": "шаса", "weight": 47, "length": 4, "count": 1},
        ]
    )
    hist = weight_histogram(df, bins=20)
    assert len(hist) == 1
    assert hist.iloc[0]["Диапазон"] == "47"
    assert hist.iloc[0]["Количество слов"] == 2


def test_metrics_and_top_letters():
    words = [
        {"id": 1, "word": "саша", "weight": 47, "length": 4, "count": 2},
        {"id": 2, "word": "маша", "weight": 42, "length": 4, "count": 1},
        {"id": 3, "word": "а", "weight": 1, "length": 1, "count": 3},
    ]
    df = build_words_frame(words)
    metrics = aggregate_metrics(df)
    assert metrics["unique_words"] == 3
    assert metrics["total_occurrences"] == 6
    assert metrics["min_weight"] == 1
    assert metrics["max_weight"] == 47
    assert metrics["median_weight"] == 42.0

    letters = top_letters(df, n=2)
    # 'а': 2*2 + 1*2 + 3*1 = 9
    assert letters.iloc[0]["Буква"] == "А"
    assert letters.iloc[0]["Частота"] == 9
