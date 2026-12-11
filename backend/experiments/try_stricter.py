"""Experiment: can a stricter grouping beat the 68% of the adopted setting? Writes nothing to the database.

    python -m backend.experiments.try_stricter

The 50 pairs of window_pairs.xlsx were drawn uniformly from the same-topic pairs of the adopted setting
(join 0.30, merge 0.55, topic at most 48 hours). A stricter setting puts together only some of those pairs, so
the labelled pairs it still puts together estimate its precision. Columns:
  precision  share labelled 1 among the labelled pairs the setting keeps together; `n` is how many
  low, high  95% Wilson interval of that share
  inside     share of the setting's same-topic pairs that the adopted setting also puts together. Near 1.0 the
             precision is trustworthy; far below 1.0 it says nothing about the pairs the setting added.
  pairs      same-topic pairs relative to the adopted setting (a drop is lost recall)
  recall     of all pairs labelled 1 in the label files, the share put together (the old labels came from other
             settings, so use it only to compare rows)
Writes docs/labels/stricter_results.csv.
"""
from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from math import sqrt
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

from backend.experiments.sweep_thresholds import LABELS, SAMPLE
from backend.experiments.try_time_window import PRECISION, labelled, topics_for
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

WINDOW =Path("docs/labels/window_pairs.xlsx")
OUT = Path("docs/labels/stricter_results.csv")
BASE = ("base", 0.30, 0.55, 48, False)
# name, join, merge, span hours, bigrams
SETTINGS = [
    BASE,
    ("span 36 h", 0.30, 0.55, 36, False),
    ("span 24 h", 0.30, 0.55, 24, False),
    ("join 0.35", 0.35, 0.55, 48, False),
    ("join 0.40", 0.40, 0.55, 48, False),
    ("join 0.45, merge 0.60", 0.45, 0.60, 48, False),
    ("join 0.40, span 24 h", 0.40, 0.55, 24, False),
    ("bigrams", 0.30, 0.55, 48, True),
    ("bigrams, join 0.40", 0.40, 0.55, 48, True),
]


def wilson(good: int, n: int) -> tuple[float, float]:
    """95% Wilson interval of good out of n."""
    if n == 0:
        return 0.0, 0.0
    p, z = good / n, 1.96
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def with_bigrams(docs: list[list[str]]):
    """TF-IDF over the tokens and the neighbouring pairs of tokens."""
    grams = [tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])] for tokens in docs]
    return TfidfVectorizer(analyzer=lambda t: t, min_df=2).fit_transform(grams).tocsr()


def pair_count(topic: dict[int, int]) -> int:
    """Number of same-topic pairs."""
    sizes = Counter(topic.values())
    return sum(n * (n - 1) // 2 for n in sizes.values())


def main() -> None:
    """Estimate precision, pairs kept and recall of each setting and write the results."""
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = [when(a).timestamp() / 3600 for a in articles]
    docs = [preprocess(a["title"], a["description"]) for a in articles]
    matrices = {False: vectorise(docs), True: with_bigrams(docs)}
    row_of_url = {a["url"]: i for i, a in enumerate(articles)}
    window = [p for p in labelled(WINDOW, row_of_url) if p[3] in ("0", "1")]
    positives = {frozenset((a, b)) for path in (LABELS, PRECISION)
                 for _, a, b, y in labelled(path, row_of_url) if y == "1"}

    base_topic = topics_for(matrices[False], times, 0.30, 0.55, "span", 48)
    base_pairs = pair_count(base_topic)
    together = lambda topic, a, b: a in topic and topic.get(a) == topic.get(b)

    results = []
    for name, join, merge, span, bigrams in SETTINGS:
        topic = topics_for(matrices[bigrams], times, join, merge, "span", span)
        groups: dict[int, list[int]] = {}
        for row, t in topic.items():
            groups.setdefault(t, []).append(row)
        inside = sum(sum(n * (n - 1) // 2 for n in Counter(base_topic.get(r, -1 - r) for r in g).values())
                     for g in groups.values())
        kept = [y for _, a, b, y in window if together(topic, a, b)]
        good = kept.count("1")
        low, high = wilson(good, len(kept))
        results.append({
            "setting": name, "precision": round(good / len(kept), 2) if kept else "", "n": len(kept),
            "low": round(low, 2), "high": round(high, 2),
            "inside": round(inside / pair_count(topic), 2), "pairs": round(pair_count(topic) / base_pairs, 2),
            "recall": round(sum(together(topic, *sorted(p)) for p in positives) / len(positives), 2),
            "topics": len(groups), "largest": max(map(len, groups.values())),
            "unassigned": len(articles) - len(topic),
        })

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    print(*results[0])
    for r in results:
        print(*r.values())


if __name__ == "__main__":
    main()
