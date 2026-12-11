"""Exports the fixed shared sample dataset (P1-2): the 4,833 articles of the 7-day trial.

    python -m backend.experiments.export_trial_articles

Writes docs/samples/sample-articles_2026-11-21_2026-11-28.csv from the database. The set is every
article first seen before TRIAL_END, so later collection never changes it. Same columns as the
collector's own sample export.
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from backend.app.db import make_session
from backend.app.models import Article

TRIAL_END = datetime.fromisoformat("2026-11-28T08:47:06.139155+00:00")  # 28 Nov 15:47 (+07:00)
OUT = Path("docs/samples/sample-articles_2026-11-21_2026-11-28.csv")
EXPECTED = 4833


def main() -> None:
    """Write the trial articles (first seen before the cut-off) to the sample CSV."""
    with make_session() as session:
        rows = session.scalars(
            select(Article).where(Article.first_seen_at < TRIAL_END).order_by(Article.first_seen_at, Article.article_id)
        ).all()
        if len(rows) != EXPECTED:
            raise SystemExit(f"expected {EXPECTED} articles, found {len(rows)}: wrong database?")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["source", "url", "title", "description", "published_at", "first_seen_at"])
            for a in rows:
                w.writerow([
                    a.source_code, a.url, a.title, a.description,
                    a.published_at.isoformat() if a.published_at else "", a.first_seen_at.isoformat(),
                ])
    print(f"{len(rows)} articles -> {OUT}")


if __name__ == "__main__":
    main()
