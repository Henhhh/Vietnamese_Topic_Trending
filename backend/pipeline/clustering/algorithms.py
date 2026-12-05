"""Step 2: single-pass clustering. An article joins the nearest cluster if cosine >= threshold."""
from __future__ import annotations

from collections import defaultdict
from math import sqrt

from scipy.sparse import csr_matrix


def _row(matrix: csr_matrix, i: int) -> dict[int, float]:
    start, end = matrix.indptr[i], matrix.indptr[i + 1]
    return dict(zip(matrix.indices[start:end].tolist(), matrix.data[start:end].tolist()))


class _Centroids:
    """Cluster sums kept as an inverted index, so an article is only compared with clusters sharing a term."""

    def __init__(self) -> None:
        self.postings: dict[int, dict[int, float]] = defaultdict(dict)  # term -> {cluster: summed weight}
        self.norm2: list[float] = []

    def new_cluster(self) -> int:
        self.norm2.append(0.0)
        return len(self.norm2) - 1

    def dots(self, vec: dict[int, float]) -> dict[int, float]:
        dots: dict[int, float] = defaultdict(float)
        for term, w in vec.items():
            for c, s in self.postings.get(term, {}).items():
                dots[c] += w * s
        return dots

    def add(self, c: int, vec: dict[int, float], dot: float) -> None:
        self.norm2[c] += 2 * dot + sum(w * w for w in vec.values())
        for term, w in vec.items():
            self.postings[term][c] = self.postings[term].get(c, 0.0) + w


def single_pass(
    matrix: csr_matrix,
    order: list[int],
    threshold: float,
    seeds: list[list[int]] | None = None,
) -> dict[int, int]:
    """Assign the rows in `order` (time order) to clusters; returns {row: cluster}.

    `matrix` has L2-normalised rows. `seeds[k]` lists the rows already in cluster k (an existing
    topic); those rows are not reassigned. New clusters are numbered after the seeds.
    """
    cents = _Centroids()
    for members in seeds or []:
        c = cents.new_cluster()
        for i in members:
            vec = _row(matrix, i)
            cents.add(c, vec, cents.dots(vec).get(c, 0.0))

    assignment: dict[int, int] = {}
    for i in order:
        vec = _row(matrix, i)
        if not vec:
            continue
        dots = cents.dots(vec)
        best, best_cos = None, 0.0
        for c, d in dots.items():
            cos = d / sqrt(cents.norm2[c]) if cents.norm2[c] > 0 else 0.0
            if cos > best_cos:
                best, best_cos = c, cos
        if best is None or best_cos < threshold:
            best = cents.new_cluster()
        cents.add(best, vec, dots.get(best, 0.0))
        assignment[i] = best
    return assignment
