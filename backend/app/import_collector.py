"""Copy articles and poll history from the collector's SQLite file into PostgreSQL.

Run from the repository root:
    python -m backend.app.import_collector path/to/collector.sqlite3

Safe to run again: articles are upserted by (source_code, url); polls whose
start time is already in `runs` are skipped.
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timezone
from itertools import islice
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.db import make_session
from backend.app.models import Article, ArticleFeed, FeedRunResult, Run, RunStep
from collector.storage import SQLiteStore

CHUNK = 1000


def parse_time(value: str | None) -> datetime | None:
    """ISO 8601 text -> aware datetime; a value without an offset is read as UTC."""
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def chunks(items: list, size: int = CHUNK):
    """Yield the items in lists of at most `size`."""
    iterator = iter(items)
    while batch := list(islice(iterator, size)):
        yield batch


def import_articles(session: Session, store: SQLiteStore) -> int:
    """Copy the collector articles into `articles`, skipping the ones already there; returns how many it read."""
    articles = store.get_articles()
    for batch in chunks(articles):
        stmt = insert(Article).values(
            [
                {
                    "source_code": a.source_code,
                    "url": a.url,
                    "title": a.title,
                    "description": a.description,
                    "published_at": parse_time(a.published_at),
                    "first_seen_at": parse_time(a.first_seen_at),
                    "last_seen_at": parse_time(a.last_seen_at),
                }
                for a in batch
            ]
        )
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=["source_code", "url"],
                set_={
                    "title": stmt.excluded.title,
                    "description": stmt.excluded.description,
                    "published_at": stmt.excluded.published_at,
                    "last_seen_at": stmt.excluded.last_seen_at,
                },
            )
        )
    ids = {
        (source, url): article_id
        for article_id, source, url in session.execute(
            select(Article.article_id, Article.source_code, Article.url)
        )
    }
    links = [
        {"article_id": ids[(a.source_code, a.url)], "feed_id": feed_id}
        for a in articles
        for feed_id in a.feed_ids
    ]
    for batch in chunks(links):
        session.execute(insert(ArticleFeed).values(batch).on_conflict_do_nothing())
    return len(articles)


def import_runs(session: Session, path: str) -> int:
    """polls -> runs (+ one 'collect' step), feed_poll_metrics -> feed_run_results."""
    known = set(session.scalars(select(Run.started_at)))
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        polls = connection.execute("SELECT * FROM polls ORDER BY poll_id").fetchall()
        metrics = connection.execute("SELECT * FROM feed_poll_metrics ORDER BY metric_id").fetchall()
    finally:
        connection.close()
    metrics_by_poll: dict[int, list[sqlite3.Row]] = {}
    for metric in metrics:
        metrics_by_poll.setdefault(metric["poll_id"], []).append(metric)

    imported = 0
    for poll in polls:
        started = parse_time(poll["started_at"])
        if started in known:
            continue
        status = poll["status"]  # collector writes completed / partial / failed
        run = Run(
            started_at=started,
            finished_at=parse_time(poll["finished_at"]),
            status=status,
            data_as_of=None if status == "failed" else started,
            new_article_count=poll["new_article_count"],
            duplicate_count=poll["duplicate_within_source_count"],
            failed_feed_count=poll["failed_feed_count"],
        )
        session.add(run)
        session.flush()
        session.add(
            RunStep(
                run_id=run.run_id,
                step="collect",
                status="failed" if status == "failed" else "completed",
                started_at=run.started_at,
                finished_at=run.finished_at,
            )
        )
        for metric in metrics_by_poll.get(poll["poll_id"], []):
            failed = metric["error_count"] > 0
            session.add(
                FeedRunResult(
                    run_id=run.run_id,
                    feed_id=metric["feed_id"],
                    status="error" if failed else "ok",
                    fetched_at=None if failed else parse_time(metric["polled_at"]),
                    new_article_count=metric["new_article_count"],
                    error_message=metric["error_message"],
                )
            )
        imported += 1
    return imported


def main(path: str) -> None:
    """Command line: import one collector SQLite file."""
    if not Path(path).is_file():
        sys.exit(f"File not found: {path}")
    store = SQLiteStore(path)
    with make_session() as session:
        articles = import_articles(session, store)
        runs = import_runs(session, path)
        session.commit()
    print(f"Imported {articles} articles and {runs} new runs.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m backend.app.import_collector <collector.sqlite3>")
    main(sys.argv[1])
