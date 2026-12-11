"""Experiment: does a time window reduce wrong merges? Writes nothing to the database.

    python -m backend.experiments.try_time_window

Same clustering as the main method on the 4,833 trial articles, but an article may only join (and two
topics may only merge) if the time rule holds:
  gap  W   the topic's latest article is at most W hours old (a story that goes quiet is closed)
  span W   the topic's first article is at most W hours old (a topic never covers more than W hours)

Measured on the hand labels:
  precision  of the uniform same-topic sample (precision pairs of the same join/merge) that the rule keeps
             together, the share labelled 1. `n` is how many it keeps.
  inside     share of the rule's same-topic pairs that the no-window run also puts together: the
             precision estimate only speaks for those.
  recall     of all pairs labelled 1 (both label files), the share put together.
Writes docs/labels/window_results.csv.
"""
from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from math import sqrt
from pathlib import Path

from openpyxl import load_workbook

from backend.experiments.sweep_thresholds import LABELS, SAMPLE
from backend.pipeline.clustering.algorithms import _Centroids, _row, merge_close
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

PRECISION = Path("docs/labels/precision_pairs.xlsx")
PRECISION_KEY = Path("docs/labels/precision_pairs_key.csv")
OUT = Path("docs/labels/window_results.csv")
SETTINGS = [(0.45, 0.60), (0.30, 0.55)]
RULES = [(None, 0), ("gap", 12), ("gap", 24), ("gap", 48), ("span", 24), ("span", 48), ("span", 72)]


def allowed(rule: str | None, hours: float, a: tuple[float, float], b: tuple[float, float]) -> bool:
    """a, b = (first, last) time in hours of two groups of articles."""
    if rule == "gap":
        return max(a[0], b[0]) - min(a[1], b[1]) <= hours
    if rule == "span":
        return max(a[1], b[1]) - min(a[0], b[0]) <= hours
    return True


def topics_for(matrix, times: list[float], join: float, merge: float, rule: str | None, hours: float) -> dict[int, int]:
    """{row: topic}. Rows must be in time order."""
    cents, spans, assignment = _Centroids(), [], {}
    for i in range(matrix.shape[0]):
        vec = _row(matrix, i)
        if not vec:
            continue
        now = (times[i], times[i])
        dots = cents.dots(vec)
        best, best_cos = None, 0.0
        for c, d in dots.items():
            cos = d / sqrt(cents.norm2[c]) if cents.norm2[c] > 0 else 0.0
            if cos > best_cos and allowed(rule, hours, spans[c], now):
                best, best_cos = c, cos
        if best is None or best_cos < join:
            best = cents.new_cluster()
            spans.append(now)
        spans[best] = (spans[best][0], times[i])
        cents.add(best, vec, dots.get(best, 0.0))
        assignment[i] = best

    groups: dict[int, list[int]] = {}
    for row, c in assignment.items():
        groups.setdefault(c, []).append(row)
    groups = {c: rows for c, rows in groups.items() if len(rows) >= 2}
    # merge_close chains blindly, so apply its pairs one by one and re-check the time rule on the union.
    survivor = {c: c for c in groups}
    for gone, keep in sorted(merge_close(matrix, groups, merge).items()):
        keep = survivor[keep]
        a, b = (times[min(groups[keep])], times[max(groups[keep])]), (times[min(groups[gone])], times[max(groups[gone])])
        if allowed(rule, hours, a, b):
            groups[keep] += groups.pop(gone)
            survivor[gone] = keep
    return {row: c for c, rows in groups.items() for row in rows}


def labelled(path: Path, row_of_url: dict[str, int]) -> list[tuple[int, int, int, str]]:
    """[(pair_id, row A, row B, label)]"""
    sheet = load_workbook(path, read_only=True).active.iter_rows(values_only=True)
    header = list(next(sheet))
    out = []
    for values in sheet:
        r = dict(zip(header, values))
        out.append((int(r["pair_id"]), row_of_url[r["A_url"]], row_of_url[r["B_url"]], str(r["label"]).strip()))
    return out


def main() -> None:
    """Try each time rule on the labelled pairs and write the results."""
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    when = lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"])
    articles.sort(key=when)
    times = [when(a).timestamp() / 3600 for a in articles]
    matrix = vectorise([preprocess(a["title"], a["description"]) for a in articles])
    row_of_url = {a["url"]: i for i, a in enumerate(articles)}
    precision_pairs = labelled(PRECISION, row_of_url)
    all_pairs = labelled(LABELS, row_of_url) + precision_pairs
    positives = {frozenset((a, b)) for _, a, b, y in all_pairs if y == "1"}
    key = {int(r["pair_id"]): (float(r["join"]), float(r["merge"]))
           for r in csv.DictReader(PRECISION_KEY.open(encoding="utf-8"))}

    together = lambda topic, a, b: a in topic and topic.get(a) == topic.get(b)
    results = []
    for join, merge in SETTINGS:
        base = None
        for rule, hours in RULES:
            topic = topics_for(matrix, times, join, merge, rule, hours)
            base = base or topic
            groups: dict[int, list[int]] = {}
            for row, t in topic.items():
                groups.setdefault(t, []).append(row)
            same = sum(len(g) * (len(g) - 1) // 2 for g in groups.values())
            inside = 0
            for g in groups.values():
                counts = Counter(base.get(r, -1 - r) for r in g)
                inside += sum(n * (n - 1) // 2 for n in counts.values())
            kept = [y for i, a, b, y in precision_pairs
                    if key[i] == (join, merge) and y in ("0", "1") and together(topic, a, b)]
            found = sum(together(topic, *sorted(p)) for p in positives)
            results.append({
                "join": join, "merge": merge, "rule": f"{rule} {hours}h" if rule else "none",
                "precision": round(kept.count("1") / len(kept), 2) if kept else "", "n": len(kept),
                "good_kept": kept.count("1"), "bad_kept": kept.count("0"),
                "inside": round(inside / same, 2), "recall": round(found / len(positives), 2),
                "topics": len(groups), "largest": max(map(len, groups.values())),
                "unassigned": len(articles) - len(topic),
            })

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    print(" ".join(results[0]))
    for r in results:
        print(*r.values())


if __name__ == "__main__":
    main()
