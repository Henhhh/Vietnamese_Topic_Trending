"""Ablation of the trend score: what changes when one part is left out? (P5)

    python -m backend.experiments.ablate_trend

For every evening at 20:00 (+07:00) with 48 hours of unbroken collection, the topics are scored with all four
parts, with each part left out in turn, and with equal weights. Compared with the full score:
  overlap   how many of the full score's top 10 stay in the top 10 (mean over evenings)
  spearman  rank correlation over all topics active that evening (mean over evenings)
On the five evenings already rated for P5-7 it also gives the share of rated top-10 topics each rater marked 1.
Topics that only a variant puts in the top 10 were never rated; `unrated` counts them.
Reads the database. Writes docs/labels/ablation_results.csv.
"""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean

from openpyxl import load_workbook
from scipy.stats import spearmanr
from sqlalchemy import select

from backend.app.db import make_session
from backend.app.models import Run
from backend.app.queries import DONE, list_sources
from backend.experiments.make_trend_rating import EVENINGS, KEY, TOP
from backend.pipeline.trends import scoring
from backend.pipeline.trends.pipeline import score_topics

MAX_BREAK = timedelta(hours=2)  # a longer pause between collections spoils the evening
RATERS = [Path(f"docs/labels/trend_rating_rater{n}.xlsx") for n in (1, 2)]
OUT = Path("docs/labels/ablation_results.csv")
FULL = dict(scoring.WEIGHTS)
VARIANTS = {"full score": FULL} | {f"without {part}": FULL | {part: 0.0} for part in FULL} | {
    "equal weights": {part: 0.25 for part in FULL}}


def evenings(session) -> list[datetime]:
    """Every 20:00 whose previous 48 hours were collected without a long break."""
    times = sorted(session.scalars(select(Run.started_at).where(Run.status.in_(DONE))))
    day = times[0].astimezone(EVENINGS[0].tzinfo).replace(hour=20, minute=0, second=0, microsecond=0)
    found = []
    while day <= times[-1]:
        start = day - timedelta(hours=48)
        inside = [start] + [t for t in times if start <= t <= day] + [day]
        if start >= times[0] and max(b - a for a, b in zip(inside, inside[1:])) <= MAX_BREAK:
            found.append(day)
        day += timedelta(days=1)
    return found


def scores(rows: list[dict], weights: dict, source_total: int) -> dict[int, float]:
    """{topic: score} with other weights, through the scoring function of the app."""
    scoring.WEIGHTS = weights
    top = max(r["count"] for r in rows)
    try:
        return {r["topic_id"]: scoring.trend_score(r["count"], top, r["sources"], source_total, r["growth"],
                                                   r["status"] == "new") for r in rows}
    finally:
        scoring.WEIGHTS = FULL


def top_of(score: dict[int, float]) -> list[int]:
    """The TOP topics by score, ties by topic id as in the app."""
    return sorted(score, key=lambda t: (-score[t], t))[:TOP]


def labels(path: Path) -> dict[int, str]:
    """{item_id: label} of one rater."""
    rows = load_workbook(path, read_only=True).active.iter_rows(min_row=2, values_only=True)
    return {int(r[0]): str(r[1]).strip().removesuffix(".0") for r in rows}


def main() -> None:
    """Score every evening with every variant and write the table."""
    with make_session() as session:
        total = len(list_sources(session))
        days = sorted(set(evenings(session)) | set(EVENINGS))
        data = {day: score_topics(session, day) for day in days}

    active = [r for rows in data.values() for r in rows]
    print(len(days), "evenings,", days[0].date(), "to", days[-1].date(), "| active topics per evening",
          round(len(active) / len(days)), "| with growth above 0:",
          f"{sum((r['growth'] or 0) > 0 for r in active) / len(active):.0%}",
          "| new:", f"{sum(r['status'] == 'new' for r in active) / len(active):.0%}")

    key = list(csv.DictReader(KEY.open(encoding="utf-8")))
    item_of = {(r["evening"], int(r["topic_id"])): int(r["item_id"]) for r in key}
    given = [labels(path) for path in RATERS]
    full = {day: scores(rows, FULL, total) for day, rows in data.items()}
    # The topics have changed a little since the rating; say how much of the rated top 10 is still found.
    kept = sum(len({t for t in top_of(full[d])} &
                   {int(r["topic_id"]) for r in key if r["evening"] == f"{d:%Y-%m-%d}" and r["score_rank"]})
               for d in EVENINGS)
    print(f"rated top 10 of the score reproduced: {kept} of {TOP * len(EVENINGS)}")

    results = []
    for name, weights in VARIANTS.items():
        score = {day: scores(rows, weights, total) for day, rows in data.items()}
        row = {
            "variant": name,
            "overlap_top10": round(mean(len(set(top_of(score[d])) & set(top_of(full[d]))) for d in days), 1),
            "spearman": round(mean(spearmanr([full[d][t] for t in full[d]],
                                             [score[d][t] for t in full[d]]).statistic for d in days), 2),
        }
        items = [item_of.get((f"{d:%Y-%m-%d}", t)) for d in EVENINGS for t in top_of(score[d])]
        row["unrated"] = items.count(None)
        for n, rating in enumerate(given, start=1):
            marks = [rating[i] for i in items if i is not None and rating.get(i) in ("0", "1")]
            row[f"rater{n}"] = f"{marks.count('1')}/{len(marks)}"
        results.append(row)
        print(*row.values(), sep="  ")

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
