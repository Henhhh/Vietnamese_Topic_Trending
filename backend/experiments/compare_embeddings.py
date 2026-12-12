"""Comparison with a sentence-embedding representation (P4-7). Writes nothing to the database.

    pip install torch --index-url https://download.pytorch.org/whl/cpu
    pip install sentence-transformers
    python -m backend.experiments.compare_embeddings

Only the article vectors change: title and description, word-segmented with underthesea, encoded by
keepitreal/vietnamese-sbert (about 540 MB, downloaded on the first run). The clustering is the same single-pass
and agglomerative average as in compare_clustering, on the same articles, labelled pairs and 48-hour rule, so
the same warning applies: the pairs favour single-pass on TF-IDF and this is only a pre-screen.
Writes docs/labels/compare_embeddings_results.csv.
"""
from __future__ import annotations

import csv
import re
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from sentence_transformers import SentenceTransformer
from sklearn.cluster import AgglomerativeClustering
from underthesea import word_tokenize

from backend.experiments.compare_clustering import SHEETS, SPAN_HOURS, groups_of, measure
from backend.experiments.sweep_thresholds import SAMPLE
from backend.experiments.try_time_window import labelled
from backend.pipeline.clustering.algorithms import merge_close

MODEL = "keepitreal/vietnamese-sbert"
OUT = Path("docs/labels/compare_embeddings_results.csv")
JOINS = [0.55, 0.60, 0.65, 0.70, 0.75, 0.80]
MERGE_GAP = 0.15  # merge threshold above the join threshold, as with TF-IDF (0.40 and 0.55)
DISTANCES = [0.2, 0.3, 0.4, 0.5]


def segmented(title: str, description: str) -> str:
    """The text the model reads: title and description, without the Dân trí prefix, word-segmented."""
    text = f"{title}. {re.sub(r'^[(]Dân trí[)]\\s*-\\s*', '', description.strip())}"
    return word_tokenize(text, format="text")


def single_pass_dense(vectors: np.ndarray, times: np.ndarray, join: float) -> dict[int, int]:
    """{row: cluster}: each article, in time order, joins the nearest centre if close enough and in time."""
    sums = np.zeros_like(vectors)  # one row per cluster: the summed vectors of its articles
    first = np.zeros(len(vectors))
    count, assignment = 0, {}
    for i, vec in enumerate(vectors):
        best = None
        if count:
            sims = sums[:count] @ vec / np.linalg.norm(sums[:count], axis=1)
            sims[times[i] - first[:count] > SPAN_HOURS] = -1.0
            best = int(np.argmax(sims))
            if sims[best] < join:
                best = None
        if best is None:
            best, first[count] = count, times[i]
            count += 1
        sums[best] += vec
        assignment[i] = best
    return assignment


def single_pass_topics(vectors: np.ndarray, times: np.ndarray, join: float) -> list[list[int]]:
    """Single-pass, then merge topics with close centres, as the main method does; groups of rows."""
    groups = dict(enumerate(groups_of(single_pass_dense(vectors, times, join))))
    for gone, keep in merge_close(csr_matrix(vectors), groups, join + MERGE_GAP, list(times), SPAN_HOURS).items():
        groups[keep] += groups.pop(gone)
    return list(groups.values())


def main() -> None:
    """Encode the trial articles, run both clusterings at several settings and write the table."""
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = np.array([when(a).timestamp() / 3600 for a in articles])
    row_of_url = {a["url"]: i for i, a in enumerate(articles)}
    pairs = {frozenset((a, b)): y for sheet in SHEETS
             for _, a, b, y in labelled(sheet, row_of_url) if y in ("0", "1")}

    start = time.perf_counter()
    texts = [segmented(a["title"], a["description"]) for a in articles]
    vectors = SentenceTransformer(MODEL, device="cpu").encode(texts, batch_size=32, normalize_embeddings=True)
    encoding = time.perf_counter() - start
    print(f"encoded {len(texts)} articles in {encoding:.0f}s, {vectors.shape[1]} dimensions", flush=True)

    results = []

    def run(method: str, setting: str, cluster) -> None:
        """Time one method and add its result row (the encoding time is not included)."""
        began = time.perf_counter()
        groups = cluster()
        results.append(measure(method, setting, groups, time.perf_counter() - began, times, pairs))
        print(*results[-1].values(), flush=True)

    for join in JOINS:
        run("sbert single-pass", f"join {join}", lambda: single_pass_topics(vectors, times, join))
    distance = np.clip(1.0 - vectors @ vectors.T, 0.0, 2.0).astype(np.float64)
    distance[np.abs(times[:, None] - times[None, :]) > SPAN_HOURS] = 2.0
    np.fill_diagonal(distance, 0.0)
    for limit in DISTANCES:
        model = AgglomerativeClustering(n_clusters=None, metric="precomputed", linkage="average",
                                        distance_threshold=limit)
        run("sbert agglomerative average", f"distance {limit}",
            lambda: groups_of(dict(enumerate(model.fit_predict(distance)))))

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
