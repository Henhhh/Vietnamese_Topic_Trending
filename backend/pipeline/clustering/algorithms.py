"""Step 2: single-pass clustering. An article joins the nearest cluster if cosine >= threshold."""
from __future__ import annotations

from collections import defaultdict
from math import sqrt

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.preprocessing import normalize


def _row(matrix: csr_matrix, i: int) -> dict[int, float]:
    """One matrix row as {term index: weight}."""
    start, end = matrix.indptr[i], matrix.indptr[i + 1]
    return dict(zip(matrix.indices[start:end].tolist(), matrix.data[start:end].tolist()))


class _Centroids:
    """Cluster sums kept as an inverted index, so an article is only compared with clusters sharing a term."""

    def __init__(self) -> None:
        """Empty set of cluster centres."""
        self.postings: dict[int, dict[int, float]] = defaultdict(dict)  # term -> {cluster: summed weight}
        self.norm2: list[float] = []

    def new_cluster(self) -> int:
        """Start an empty cluster and return its number."""
        self.norm2.append(0.0)
        return len(self.norm2) - 1

    def dots(self, vec: dict[int, float]) -> dict[int, float]:
        """Dot product of a vector with every cluster centre that shares a term with it."""
        dots: dict[int, float] = defaultdict(float)
        for term, w in vec.items():
            for c, s in self.postings.get(term, {}).items():
                dots[c] += w * s
        return dots

    def add(self, c: int, vec: dict[int, float], dot: float) -> None:
        """Add a vector to a cluster; `dot` is its dot product with the centre before adding."""
        self.norm2[c] += 2 * dot + sum(w * w for w in vec.values())
        for term, w in vec.items():
            self.postings[term][c] = self.postings[term].get(c, 0.0) + w


def _span(rows: list[int], times: list[float]) -> tuple[float, float]:
    """First and last time of the given rows."""
    return min(times[r] for r in rows), max(times[r] for r in rows)


def _joined(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    """The first and last time of two time spans taken together."""
    return min(a[0], b[0]), max(a[1], b[1])


def merge_close(
    matrix: csr_matrix,
    groups: dict[int, list[int]],
    threshold: float,
    times: list[float] | None = None,
    max_span: float | None = None,
) -> dict[int, int]:
    """Topics whose centroids have cosine >= threshold are one event: returns {absorbed: survivor}.

    The lowest topic_id survives, so the oldest URL stays valid. Chains merge (A~B, B~C -> A, B, C).
    With `max_span` (and `times`, hours per row) a merge that would cover more than that is skipped.
    """
    ids = sorted(groups)
    topic_of_row = [(k, r) for k, t in enumerate(ids) for r in groups[t]]
    k_idx, r_idx = zip(*topic_of_row)
    member = csr_matrix((np.ones(len(r_idx)), (k_idx, r_idx)), shape=(len(ids), matrix.shape[0]))
    centres = normalize(member @ matrix)
    sim = (centres @ centres.T).tocoo()

    parent = {t: t for t in ids}

    def find(t: int) -> int:
        """The topic a topic has been merged into (union-find with path halving)."""
        while parent[t] != t:
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t

    span = {t: _span(groups[t], times) for t in ids} if max_span is not None else {}
    for i, j, v in zip(sim.row, sim.col, sim.data):
        if i < j and v >= threshold:
            a, b = find(ids[i]), find(ids[j])
            if a == b:
                continue
            if max_span is not None:
                union = _joined(span[a], span[b])
                if union[1] - union[0] > max_span:
                    continue
                span[min(a, b)] = union
            parent[max(a, b)] = min(a, b)
    return {t: find(t) for t in ids if find(t) != t}


def single_pass(
    matrix: csr_matrix,
    order: list[int],
    threshold: float,
    seeds: list[list[int]] | None = None,
    times: list[float] | None = None,
    max_span: float | None = None,
) -> dict[int, int]:
    """Assign the rows in `order` (time order) to clusters; returns {row: cluster}.

    `matrix` has L2-normalised rows. `seeds[k]` lists the rows already in cluster k (an existing
    topic); those rows are not reassigned. New clusters are numbered after the seeds.
    With `max_span` (and `times`, hours per row) a row only joins a cluster whose first to last
    article would still cover at most that many hours.
    """
    cents = _Centroids()
    spans: list[tuple[float, float]] = []  # only filled when max_span is set
    for members in seeds or []:
        c = cents.new_cluster()
        if max_span is not None:
            spans.append(_span(members, times))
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
                if max_span is not None:
                    first, last = _joined(spans[c], (times[i], times[i]))
                    if last - first > max_span:
                        continue
                best, best_cos = c, cos
        if best is None or best_cos < threshold:
            best = cents.new_cluster()
            if max_span is not None:
                spans.append((times[i], times[i]))
        elif max_span is not None:
            spans[best] = _joined(spans[best], (times[i], times[i]))
        cents.add(best, vec, dots.get(best, 0.0))
        assignment[i] = best
    return assignment
