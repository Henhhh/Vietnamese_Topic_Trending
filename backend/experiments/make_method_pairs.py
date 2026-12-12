"""Pairs to measure the precision of the clustering methods that were only pre-screened (P4).

    python -m backend.experiments.make_method_pairs

One setting per method, on the 4,833 trial articles with the same vectors and data as compare_clustering:
TF-IDF bigrams (single-pass, join 0.40), agglomerative average (distance 0.8), agglomerative complete
(distance 0.8) and HDBSCAN (eom). 50 pairs are drawn uniformly from ALL same-topic pairs of each, so the share
labelled 1 estimates that method's pairwise precision. A pair drawn by two methods is one row, counted for
both. The rows are shuffled; do not open the key before labelling.
Writes docs/labels/method_pairs.xlsx and method_pairs_key.csv.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.cluster import HDBSCAN, AgglomerativeClustering

from backend.experiments.compare_clustering import MERGE, SPAN_HOURS, groups_of
from backend.experiments.make_precision_pairs import sample_pairs
from backend.experiments.pairs_to_xlsx import write_sheet
from backend.experiments.sweep_thresholds import SAMPLE
from backend.experiments.try_stricter import with_bigrams
from backend.experiments.try_time_window import topics_for
from backend.pipeline.nlp.pipeline import preprocess
from backend.pipeline.clustering.pipeline import vectorise

PER_METHOD = 50
SHEET = Path("docs/labels/method_pairs.xlsx")
KEY = Path("docs/labels/method_pairs_key.csv")
SEED = 83


def main() -> None:
    """Group the trial articles four ways, draw the pairs and write the sheet and the key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = np.array([when(a).timestamp() / 3600 for a in articles])
    docs = [preprocess(a["title"], a["description"]) for a in articles]

    distance = np.clip(1.0 - (vectorise(docs) @ vectorise(docs).T).toarray(), 0.0, 1.0)
    distance[np.abs(times[:, None] - times[None, :]) > SPAN_HOURS] = 2.0
    np.fill_diagonal(distance, 0.0)

    def agglomerative(linkage: str) -> list[list[int]]:
        """Groups of rows from agglomerative clustering at cosine distance 0.8."""
        model = AgglomerativeClustering(n_clusters=None, metric="precomputed", linkage=linkage,
                                        distance_threshold=0.8)
        return groups_of(dict(enumerate(model.fit_predict(distance))))

    hdbscan = HDBSCAN(metric="precomputed", min_cluster_size=2, min_samples=1, cluster_selection_method="eom",
                      copy=True)
    methods = {
        "bigrams join 0.40": groups_of(topics_for(with_bigrams(docs), list(times), 0.40, MERGE, "span", SPAN_HOURS)),
        "agglomerative average 0.8": agglomerative("average"),
        "agglomerative complete 0.8": agglomerative("complete"),
        "HDBSCAN eom": groups_of(dict(enumerate(hdbscan.fit_predict(distance)))),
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
    print(len(order), "rows;", sum(len(v) > 1 for v in methods_of.values()), "drawn by two or more methods")


if __name__ == "__main__":
    main()
