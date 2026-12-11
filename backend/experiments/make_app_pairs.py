"""50 pairs to label from the app's OWN topics, on articles collected after the trial (P4-4).

    python -m backend.experiments.make_app_pairs

The share labelled 1 estimates the pairwise precision of the grouping the app really shows (join 0.40, merge
0.55, 48 hours), which the 4,833-article experiments could not. Pairs are drawn uniformly from ALL same-topic
pairs whose two articles were first seen after the trial (TRIAL_END), so no article was used to choose the
setting. The rows are shuffled; do not open the key before labelling.
Reads the database. Writes docs/labels/app_pairs.xlsx and app_pairs_key.csv.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

from sqlalchemy import select

from backend.app.db import make_session
from backend.app.models import Article, TopicArticle
from backend.experiments.export_trial_articles import TRIAL_END
from backend.experiments.make_precision_pairs import sample_pairs
from backend.experiments.pairs_to_xlsx import write_sheet

PAIRS = 50
SHEET = Path("docs/labels/app_pairs.xlsx")
KEY = Path("docs/labels/app_pairs_key.csv")
SEED = 47


def main() -> None:
    """Draw the pairs from the topics in the database and write the sheet and the key."""
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists: delete it first if you really want to start over.")
    with make_session() as session:
        articles = session.scalars(
            select(Article).join(TopicArticle, TopicArticle.article_id == Article.article_id)
            .where(Article.first_seen_at >= TRIAL_END).order_by(Article.article_id)
        ).all()
        topic_of = dict(session.execute(select(TopicArticle.article_id, TopicArticle.topic_id)).all())
    topic = {row: topic_of[a.article_id] for row, a in enumerate(articles)}  # row -> topic id
    chosen = sample_pairs(topic, PAIRS, random.Random(SEED), set())
    random.Random(SEED).shuffle(chosen)

    def side(prefix: str, row: int) -> dict:
        """One article of a pair as the sheet columns."""
        a = articles[row]
        return {f"{prefix}_source": a.source_code, f"{prefix}_published_at": a.effective_at.isoformat(timespec="minutes"),
                f"{prefix}_title": a.title, f"{prefix}_description": a.description.strip()[:250],
                f"{prefix}_url": a.url}

    write_sheet([{"pair_id": i, "label": "", "note": "", **side("A", a), **side("B", b)}
                 for i, (a, b) in enumerate(chosen, start=1)], SHEET)
    with KEY.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair_id", "topic_id"])
        w.writerows([i, topic[a]] for i, (a, b) in enumerate(chosen, start=1))
    print(len(articles), "articles after the trial in topics;", len({topic[a] for a, _ in chosen}), "topics in the sample")


if __name__ == "__main__":
    main()
