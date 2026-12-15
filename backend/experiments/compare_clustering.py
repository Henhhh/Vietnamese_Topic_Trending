"""Comparison of clustering methods, one change at a time (P4). Writes nothing to the database.

    python -m backend.experiments.compare_clustering

All methods get the same 4,833 trial articles, the same TF-IDF vectors (except the bigram variant) and the same
48-hour rule. The adopted method is single-pass with join 0.40, merge 0.55.

  single-pass   the main method, several join thresholds
  bigrams       single-pass on TF-IDF of tokens and neighbouring token pairs
  agglomerative average or complete linkage on cosine distance; pairs more than 48 h apart get distance 2.
                Complete linkage then never puts them together; average linkage can, see `max_span_h`.
  HDBSCAN       on the same distances, leaf or eom cluster selection
  DBSCAN        on the same distances, min_samples 2, several radii (eps); it can chain past 48 h
  KMeans        run separately on consecutive 48-hour blocks, K = articles in the block / `size`

This is a PRE-SCREEN. precision, recall and f1 use the pairs already labelled on these articles (rater 1),
which were sampled from single-pass groupings, so they favour methods like single-pass. A method is only
adopted or rejected after new pairs are drawn from its own topics and labelled.
  precision  share labelled 1 of the labelled pairs the method puts together; `n` is how many
  recall     share of the pairs labelled 1 that the method puts together
  same_pairs all same-topic pairs the method creates, labelled or not (how much it groups)
Writes docs/labels/compare_results.csv.
"""
from __future__ import annotations

import csv
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.cluster import DBSCAN, HDBSCAN, AgglomerativeClustering, KMeans

from backend.experiments.sweep_thresholds import LABELS, SAMPLE
from backend.experiments.try_stricter import WINDOW, with_bigrams
from backend.experiments.try_time_window import PRECISION, labelled, topics_for
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

SHEETS = [LABELS, PRECISION, WINDOW, Path("docs/labels/stricter_pairs.xlsx")]
OUT = Path("docs/labels/compare_results.csv")
SPAN_HOURS = 48
MERGE = 0.55
JOINS = [0.30, 0.35, 0.40, 0.45, 0.50]
DISTANCES = [0.5, 0.6, 0.7, 0.8]  # agglomerative: stop merging above this cosine distance
RADII = [0.4, 0.5, 0.6, 0.7]  # DBSCAN: eps, a cosine distance
SIZES = [2, 3, 5, 8]  # KMeans: wanted articles per cluster, which sets K


def kmeans_groups(matrix, times: np.ndarray, size: int) -> list[list[int]]:
    """KMeans inside consecutive 48-hour blocks, so no cluster covers more than 48 hours."""
    block = ((times - times.min()) // SPAN_HOURS).astype(int)
    groups = []
    for b in np.unique(block):
        rows = np.flatnonzero(block == b)
        model = KMeans(n_clusters=max(1, len(rows) // size), n_init=3, random_state=0)
        labels = model.fit_predict(matrix[rows])
        groups += groups_of({int(r): int(label) for r, label in zip(rows, labels)})
    return groups


def groups_of(topic: dict[int, int]) -> list[list[int]]:
    """{row: topic} as a list of row lists, dropping groups of one (noise label -1 is never a topic)."""
    groups: dict[int, list[int]] = {}
    for row, t in topic.items():
        if t != -1:
            groups.setdefault(t, []).append(row)
    return [rows for rows in groups.values() if len(rows) >= 2]


def measure(method: str, setting: str, groups: list[list[int]], seconds: float, times: np.ndarray,
            pairs: dict[frozenset, str]) -> dict:
    """One result row: agreement with the labelled pairs and the shape of the grouping."""
    topic = {row: i for i, rows in enumerate(groups) for row in rows}
    together = [y for pair, y in pairs.items() if len({topic.get(r, -1 - r) for r in pair}) == 1]
    good, positives = together.count("1"), sum(y == "1" for y in pairs.values())
    precision = good / len(together) if together else 0.0
    recall = good / positives
    return {
        "method": method, "setting": setting,
        "precision": round(precision, 2), "n": len(together), "recall": round(recall, 2),
        "f1": round(2 * precision * recall / (precision + recall), 2) if good else 0.0,
        "same_pairs": sum(len(g) * (len(g) - 1) // 2 for g in groups), "topics": len(groups),
        "largest": max(map(len, groups)), "assigned": round(len(topic) / len(times), 2),
        "max_span_h": round(max(np.ptp(times[g]) for g in groups)), "seconds": round(seconds, 1),
    }


def main() -> None:
    """Run every method and setting on the trial articles and write the table."""
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = np.array([when(a).timestamp() / 3600 for a in articles])
    docs = [preprocess(a["title"], a["description"]) for a in articles]
    matrix = vectorise(docs)
    row_of_url = {a["url"]: i for i, a in enumerate(articles)}
    pairs = {frozenset((a, b)): y for sheet in SHEETS
             for _, a, b, y in labelled(sheet, row_of_url) if y in ("0", "1")}

    results = []

    def run(method: str, setting: str, cluster) -> None:
        """Time one method and add its result row."""
        start = time.perf_counter()
        groups = cluster()
        results.append(measure(method, setting, groups, time.perf_counter() - start, times, pairs))
        print(*results[-1].values(), flush=True)

    print("labelled pairs:", len(pairs))
    for join in JOINS:
        run("single-pass", f"join {join}",
            lambda: groups_of(topics_for(matrix, list(times), join, MERGE, "span", SPAN_HOURS)))
    grams = with_bigrams(docs)
    for join in JOINS:
        run("bigrams", f"join {join}",
            lambda: groups_of(topics_for(grams, list(times), join, MERGE, "span", SPAN_HOURS)))

    distance = np.clip(1.0 - (matrix @ matrix.T).toarray(), 0.0, 1.0)
    distance[np.abs(times[:, None] - times[None, :]) > SPAN_HOURS] = 2.0
    np.fill_diagonal(distance, 0.0)
    for linkage in ("average", "complete"):
        for limit in DISTANCES:
            model = AgglomerativeClustering(n_clusters=None, metric="precomputed", linkage=linkage,
                                            distance_threshold=limit)
            run(f"agglomerative {linkage}", f"distance {limit}",
                lambda: groups_of(dict(enumerate(model.fit_predict(distance)))))
    for selection in ("leaf", "eom"):
        model = HDBSCAN(metric="precomputed", min_cluster_size=2, min_samples=1,
                        cluster_selection_method=selection, copy=True)
        run("HDBSCAN", selection, lambda: groups_of(dict(enumerate(model.fit_predict(distance)))))
    for eps in RADII:
        model = DBSCAN(metric="precomputed", eps=eps, min_samples=2)
        run("DBSCAN", f"eps {eps}", lambda: groups_of(dict(enumerate(model.fit_predict(distance)))))
    for size in SIZES:
        run("KMeans", f"size {size}", lambda: kmeans_groups(matrix, times, size))

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
