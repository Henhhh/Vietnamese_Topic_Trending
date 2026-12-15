"""Pairs to measure the precision of DBSCAN and KMeans, two widely used methods (P4).

    python -m backend.experiments.make_common_pairs

Same data, vectors and drawing as make_method_pairs, so the figures can be set side by side. The setting of each
is the one with the most recall among those at 0.80 precision or more in the pre-screen of compare_clustering:
DBSCAN eps 0.5 and KMeans with 8 articles per cluster. 50 pairs are drawn uniformly from all same-topic pairs
of each. The rows are shuffled; do not open the key before labelling.
Writes docs/labels/common_pairs.xlsx and common_pairs_key.csv.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.cluster import DBSCAN

from backend.experiments.compare_clustering import SPAN_HOURS, groups_of, kmeans_groups
from backend.experiments.make_precision_pairs import sample_pairs
from backend.experiments.pairs_to_xlsx import write_sheet
from backend.experiments.sweep_thresholds import SAMPLE
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

PER_METHOD = 50
SHEET = Path("docs/labels/common_pairs.xlsx")
KEY = Path("docs/labels/common_pairs_key.csv")
SEED = 89


def main() -> None:
    """Group the trial articles both ways, draw the pairs and write the sheet and the key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = np.array([when(a).timestamp() / 3600 for a in articles])
    matrix = vectorise([preprocess(a["title"], a["description"]) for a in articles])

    distance = np.clip(1.0 - (matrix @ matrix.T).toarray(), 0.0, 1.0)
    distance[np.abs(times[:, None] - times[None, :]) > SPAN_HOURS] = 2.0
    np.fill_diagonal(distance, 0.0)
    dbscan = DBSCAN(metric="precomputed", eps=0.5, min_samples=2)
    methods = {
        "DBSCAN eps 0.5": groups_of(dict(enumerate(dbscan.fit_predict(distance)))),
        "KMeans size 8": kmeans_groups(matrix, times, 8),
    }

    rng = random.Random(SEED)
    methods_of: dict[frozenset, list[str]] = {}
    order: list[tuple[int, int]] = []
    for name, groups in methods.items():
        topic = {row: i for i, rows in enumerate(groups) for row in rows}
        for a, b in sample_pairs(topic, PER_METHOD, rng, set()):
            pair = frozenset((a, b))
            if pair not in methods_of:
                order.append((a, b))
            methods_of.setdefault(pair, []).append(name)
    rng.shuffle(order)

    def side(prefix: str, row: int) -> dict:
        """One article of a pair as the sheet columns."""
        a = articles[row]
        return {f"{prefix}_source": a["source"], f"{prefix}_published_at": a["published_at"] or a["first_seen_at"],
                f"{prefix}_title": a["title"], f"{prefix}_description": a["description"].strip()[:250],
                f"{prefix}_url": a["url"]}

    write_sheet([{"pair_id": i, "label": "", "note": "", **side("A", a), **side("B", b)}
                 for i, (a, b) in enumerate(order, start=1)], SHEET)
    with KEY.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair_id", "methods"])
        w.writerows([i, "|".join(methods_of[frozenset(p)])] for i, p in enumerate(order, start=1))
    print(len(order), "rows;", sum(len(v) > 1 for v in methods_of.values()), "drawn by both")


if __name__ == "__main__":
    main()
