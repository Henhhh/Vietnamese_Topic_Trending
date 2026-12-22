"""Three simple baselines against the trend score, on the same evenings as the ablation (P5)

    python -m backend.experiments.compare_trend_baselines

Rankings per evening at 20:00 (+07:00):
  score        the app's trend score
  count        articles in the last 24 hours (the P5-7 baseline)
  growth       growth against the previous 24 hours alone (0 when too few articles before; ties by count)
  count x src  articles x number of sources
  decay        articles / (age in hours + 2) ^ 1.8, age since the topic was first seen (the Hacker News shape)
Gives the overlap of each top 10 with the score's top 10 over all evenings, and on the five rated evenings the
share of rated top-10 topics each rater marked 1. Top-10 topics nobody rated go to
docs/labels/trend_rating_extra.xlsx (+ key) to be rated; ratings in trend_rating_extra_rater{1,2}.xlsx are used
when present. Reads the database. Writes docs/labels/baseline_results.csv.
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from statistics import mean

from sqlalchemy import select

from backend.app.db import make_session
from backend.app.models import Topic
from backend.experiments.ablate_trend import RATERS, evenings, labels
from backend.experiments.make_trend_rating import EVENINGS, KEY, TOP, recent_titles, write_sheet
from backend.pipeline.trends.pipeline import score_topics

GRAVITY = 1.8  # decay exponent of the Hacker News ranking
OUT = Path("docs/labels/baseline_results.csv")
EXTRA_SHEET = Path("docs/labels/trend_rating_extra.xlsx")
EXTRA_KEY = Path("docs/labels/trend_rating_extra_key.csv")
EXTRA_RATERS = [Path(f"docs/labels/trend_rating_extra_rater{n}.xlsx") for n in (1, 2)]


def rankings(rows: list[dict], first_seen: dict[int, datetime], evening: datetime) -> dict[str, list[int]]:
    """The top-10 topic ids of every method for one evening."""
    def age(r: dict) -> float:
        """Hours between the first article of the topic and the evening."""
        return max((evening - first_seen[r["topic_id"]]).total_seconds() / 3600, 0.0)

    sort_keys = {
        "score": lambda r: (-r["score"], r["topic_id"]),
        "count": lambda r: (-r["count"], r["topic_id"]),
        "growth": lambda r: (-(r["growth"] or 0.0), -r["count"], r["topic_id"]),
        "count x src": lambda r: (-r["count"] * r["sources"], r["topic_id"]),
        "decay": lambda r: (-r["count"] / (age(r) + 2) ** GRAVITY, r["topic_id"]),
    }
    return {name: [r["topic_id"] for r in sorted(rows, key=key)[:TOP]] for name, key in sort_keys.items()}


def main() -> None:
    """Rank every evening with every method, print and save the comparison, write the extra rating sheet."""
    with make_session() as session:
        days = sorted(set(evenings(session)) | set(EVENINGS))
        data = {d: score_topics(session, d) for d in days}
        first_seen = {t.topic_id: t.first_seen_at for t in session.scalars(select(Topic))}
        top = {d: rankings(rows, first_seen, d) for d, rows in data.items()}
        item_of = {(r["evening"], int(r["topic_id"])): int(r["item_id"]) for r in csv.DictReader(KEY.open(encoding="utf-8"))}
        extra_of = {}
        if EXTRA_KEY.exists():
            extra_of = {(r["evening"], int(r["topic_id"])): int(r["item_id"])
                        for r in csv.DictReader(EXTRA_KEY.open(encoding="utf-8"))}
        raters = [labels(p) for p in RATERS]
        extra = [labels(p) if p.exists() else {} for p in EXTRA_RATERS]
        methods = list(next(iter(top.values())))

        results = []
        for method in methods:
            row = {"method": method,
                   "overlap_with_score": round(mean(len(set(top[d][method]) & set(top[d]["score"])) for d in days), 1)}
            for n in range(2):
                got = []
                for d in EVENINGS:
                    day = f"{d:%Y-%m-%d}"
                    for t in top[d][method]:
                        mark = raters[n].get(item_of.get((day, t)))
                        if mark is None:
                            mark = extra[n].get(extra_of.get((day, t)))
                        if mark in ("0", "1"):
                            got.append(mark)
                row[f"rater{n + 1}"] = f"{got.count('1')}/{len(got)}"
            results.append(row)
            print(*row.values(), sep="  ")

        # The topics only a new method puts in the top 10 still need a rating.
        needed = [(d, t) for d in EVENINGS for m in methods for t in top[d][m]
                  if (f"{d:%Y-%m-%d}", t) not in item_of and (f"{d:%Y-%m-%d}", t) not in extra_of]
        needed = sorted(set(needed))
        print(len(needed), "top-10 topics were never rated")
        if needed and not EXTRA_SHEET.exists():
            sheet, key = [], []
            for i, (d, t) in enumerate(needed, start=1):
                titles = recent_titles(session, t, d)
                sheet.append([i, "", "", f"{d:%d/%m %H:%M}", "\n".join(f"• {x}" for x in titles)])
                key.append([i, f"{d:%Y-%m-%d}", t])
            write_sheet(sheet, EXTRA_SHEET)
            with EXTRA_KEY.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["item_id", "evening", "topic_id"])
                w.writerows(key)
            print(len(sheet), "rows ->", EXTRA_SHEET)

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
