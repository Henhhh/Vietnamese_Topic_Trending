"""Sweeps the two cosine thresholds against the hand-labelled pairs (P4-4, P4-6). Writes nothing to the database.

    python -m backend.experiments.sweep_thresholds

Clusters the fixed 4,833 trial articles (docs/samples) from scratch with the main method for every
(join, merge) setting and asks, for each labelled pair, whether the two articles end up in one topic.
Writes docs/labels/sweep_results.csv.

Read with care: the pairs were sampled from the grouping made with 0.45 / 0.6, so a looser setting also
creates same-topic pairs that nobody has labelled. `same_pairs` (all pairs the setting puts together) and
`largest` show how much of that there is; precision on the labelled pairs does not see it.
"""
from __future__ import annotations

import csv
import random
from collections import Counter
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from backend.pipeline.clustering.algorithms import merge_close, single_pass
from backend.pipeline.clustering.pipeline import vectorise
from backend.pipeline.nlp.pipeline import preprocess

SAMPLE = Path("docs/samples/sample-articles_2026-11-21_2026-11-28.csv")
LABELS = Path("docs/labels/pairs_to_label.xlsx")
KEY = Path("docs/labels/pairs_key.csv")
OUT = Path("docs/labels/sweep_results.csv")
THRESHOLD, MERGE_THRESHOLD = 0.45, 0.60  # the setting the 300 pairs were sampled from (no time limit)
JOIN = [0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55]
MERGE = [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70]


def load_pairs(row_of_url: dict[str, int]) -> list[tuple[str, int, int, int]]:
    """[(stratum, row A, row B, label)] for the pairs labelled 0 or 1."""
    strata = {int(r["pair_id"]): r["stratum"] for r in csv.DictReader(KEY.open(encoding="utf-8-sig"))}
    sheet = load_workbook(LABELS, read_only=True).active.iter_rows(values_only=True)
    header = list(next(sheet))
    pairs = []
    for values in sheet:
        row = dict(zip(header, values))
        label = str(row["label"]).strip()
        if label in ("0", "1"):
            pairs.append((strata[int(row["pair_id"])], row_of_url[row["A_url"]], row_of_url[row["B_url"]], int(label)))
    return pairs


def topics_for(matrix, join: float, merge: float) -> dict[int, int]:
    """{row: topic} for a from-scratch run of the main method."""
    groups: dict[int, list[int]] = {}
    for row, c in single_pass(matrix, list(range(matrix.shape[0])), join).items():
        groups.setdefault(c, []).append(row)
    groups = {c: rows for c, rows in groups.items() if len(rows) >= 2}
    for gone, keep in merge_close(matrix, groups, merge).items():
        groups[keep] += groups.pop(gone)
    return {row: c for c, rows in groups.items() for row in rows}


def f1(outcomes: list[tuple[int, int]]) -> tuple[float, float, float]:
    """precision, recall, F1 of (predicted, label) pairs."""
    tp = sum(1 for p, y in outcomes if p and y)
    predicted, actual = sum(p for p, _ in outcomes), sum(y for _, y in outcomes)
    precision = tp / predicted if predicted else 0.0
    recall = tp / actual if actual else 0.0
    return precision, recall, 2 * precision * recall / (precision + recall) if tp else 0.0


def main() -> None:
    """Try every join and merge threshold on the labelled pairs and write the results."""
    articles = list(csv.DictReader(SAMPLE.open(encoding="utf-8")))
    articles.sort(key=lambda a: datetime.fromisoformat(a["published_at"] or a["first_seen_at"]))
    matrix = vectorise([preprocess(a["title"], a["description"]) for a in articles])
    pairs = load_pairs({a["url"]: i for i, a in enumerate(articles)})

    results, predictions = [], {}
    for join in JOIN:
        for merge in [m for m in MERGE if m >= join]:
            topic = topics_for(matrix, join, merge)
            predicted = [int(a in topic and topic.get(a) == topic.get(b)) for _, a, b, _ in pairs]
            predictions[join, merge] = predicted
            precision, recall, score = f1([(p, pair[3]) for p, pair in zip(predicted, pairs)])
            wrong = Counter()
            for p, (stratum, _, _, y) in zip(predicted, pairs):
                wrong["wrong_merge" if p and not y else "wrong_split" if y and not p else "right"] += 1
            sizes = Counter(topic.values()).values()
            results.append({
                "join": join, "merge": merge, "precision": round(precision, 3), "recall": round(recall, 3),
                "f1": round(score, 3), "wrong_merge": wrong["wrong_merge"], "wrong_split": wrong["wrong_split"],
                "topics": len(sizes), "largest": max(sizes), "unassigned": len(articles) - sum(sizes),
                "same_pairs": sum(n * (n - 1) // 2 for n in sizes),
            })

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)

    print(f"{len(pairs)} labelled pairs, {len(articles)} articles")
    current = next(r for r in results if (r["join"], r["merge"]) == (THRESHOLD, MERGE_THRESHOLD))
    print("current:", current)
    for r in sorted(results, key=lambda r: -r["f1"])[:10]:
        print(r)

    # How stable is the choice: the best setting on random halves of the pairs, and its F1 on the other half.
    rng, wins, held_out, base = random.Random(7), Counter(), [], []
    for _ in range(200):
        order = list(range(len(pairs)))
        rng.shuffle(order)
        tune, test = order[: len(order) // 2], order[len(order) // 2:]
        on = lambda key, ids: f1([(predictions[key][i], pairs[i][3]) for i in ids])[2]
        best = max(predictions, key=lambda key: on(key, tune))
        wins[best] += 1
        held_out.append(on(best, test))
        base.append(on((THRESHOLD, MERGE_THRESHOLD), test))
    print("best setting on random halves:", wins.most_common(5))
    print(f"held-out F1: chosen {sum(held_out) / 200:.3f} vs current {sum(base) / 200:.3f}")


if __name__ == "__main__":
    main()
