"""Blind rating sheet: does the trend score pick better topics than counting articles? (P5-7)

    python -m backend.experiments.make_trend_rating

For five evenings at 20:00 (+07:00) the topics of the database are ranked twice as of that time: by the trend
score (backend/pipeline/trends) and by the number of articles in the last 24 hours alone. The two top 10 lists
are merged and shuffled per evening. The rater sees only the evening and up to two recent titles of each topic;
the criteria are in docs/labels/README.md. Topics are the ones in the database now, grouped with later
articles too, but the ranking uses only articles up to the evening.
Reads the database. Writes docs/labels/trend_rating.xlsx and trend_rating_key.csv.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from sqlalchemy import select

from backend.app.db import make_session
from backend.app.models import Article, TopicArticle
from backend.pipeline.trends.pipeline import score_topics

# Evenings whose own day and the day before were collected (almost) without a break.
EVENINGS = [datetime.fromisoformat(f"2026-{d}T20:00:00+07:00") for d in ("11-27", "12-01", "12-02", "12-05", "12-08")]
TOP = 10
TITLES = 2  # the same for every topic, so the number shown says little about its size
SHEET = Path("docs/labels/trend_rating.xlsx")
KEY = Path("docs/labels/trend_rating_key.csv")
SEED = 71


def recent_titles(session, topic_id: int, as_of: datetime) -> list[str]:
    """The titles of the topic's latest articles in the 24 hours before `as_of`."""
    return list(session.scalars(
        select(Article.title).join(TopicArticle, TopicArticle.article_id == Article.article_id)
        .where(TopicArticle.topic_id == topic_id, Article.effective_at <= as_of,
               Article.effective_at > as_of - timedelta(hours=24))
        .order_by(Article.effective_at.desc(), Article.article_id).limit(TITLES)
    ))


def write_sheet(rows: list[list], path: Path = SHEET) -> None:
    """The rating sheet: label and note next to the item number, then the evening and the titles."""
    wb = Workbook()
    ws = wb.active
    ws.title = "trend_rating"
    ws.append(["item_id", "label", "note", "evening", "titles"])
    for row in rows:
        ws.append(row)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="305496")
    for letter, width in zip("ABCDE", (8, 8, 20, 14, 110)):
        ws.column_dimensions[letter].width = width
    for n in range(2, len(rows) + 2):
        for cell in ws[n]:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        ws.row_dimensions[n].height = 36
    ws.freeze_panes = "C2"
    check = DataValidation(type="list", formula1='"1,0,u"', allow_blank=True, showErrorMessage=True)
    ws.add_data_validation(check)
    check.add(f"B2:B{len(rows) + 1}")
    wb.save(path)


def main() -> None:
    """Rank each evening both ways, merge and shuffle the top lists, write the sheet and the key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    rng = random.Random(SEED)
    rows, key = [], []
    with make_session() as session:
        for evening in EVENINGS:
            scored = score_topics(session, evening)  # already sorted by score
            by_count = sorted(scored, key=lambda r: (-r["count"], r["topic_id"]))
            ranks = {name: {r["topic_id"]: i for i, r in enumerate(ranking[:TOP], start=1)}
                     for name, ranking in (("score", scored), ("count", by_count))}
            of_id = {r["topic_id"]: r for r in scored}
            chosen = sorted(set(ranks["score"]) | set(ranks["count"]))
            rng.shuffle(chosen)
            for topic_id in chosen:
                item = len(rows) + 1
                titles = recent_titles(session, topic_id, evening)
                rows.append([item, "", "", f"{evening:%d/%m %H:%M}", "\n".join(f"• {t}" for t in titles)])
                r = of_id[topic_id]
                key.append([item, f"{evening:%Y-%m-%d}", topic_id, ranks["score"].get(topic_id, ""),
                            ranks["count"].get(topic_id, ""), r["count"], round(r["score"], 1)])
            print(f"{evening:%d/%m}: {len(scored)} active topics, {len(set(ranks['score']) & set(ranks['count']))} "
                  f"of {TOP} in both top lists")
    write_sheet(rows)
    with KEY.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "evening", "topic_id", "score_rank", "count_rank", "count", "score"])
        w.writerows(key)
    print(len(rows), "rows ->", SHEET)


if __name__ == "__main__":
    main()
