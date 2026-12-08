"""Import from the collector into PostgreSQL (see conftest.py for the database it needs)."""
from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import func, select, text

from backend.app.import_collector import import_articles, import_runs
from backend.app.models import Article, ArticleFeed, Feed, FeedRunResult, Run, RunStep
from backend.app.seed import seed
from collector.models import Article as CollectedArticle
from collector.models import FeedPollMetric, PollReport
from collector.storage import SQLiteStore


@pytest.fixture()
def collector_db(tmp_path):
    path = tmp_path / "collector.sqlite3"
    store = SQLiteStore(path)
    articles = (
        CollectedArticle("vnexpress", "VnExpress", ("thoi-su",), (1,), "https://vnexpress.net/a",
                         "Bài A", "2026-11-21T04:55:56+00:00", "Mô tả A",
                         "2026-11-21T05:00:00+00:00", "2026-11-21T05:00:00+00:00"),
        # Same article seen in two feeds; no publish date.
        CollectedArticle("tuoitre", "Tuổi Trẻ", ("thoi-su", "the-gioi"), (6, 7), "https://tuoitre.vn/b",
                         "Bài B", None, "",
                         "2026-11-21T05:00:00+00:00", "2026-11-21T05:00:00+00:00"),
    )
    report = PollReport(
        started_at="2026-11-21T05:00:00+00:00", finished_at="2026-11-21T05:03:00+00:00",
        status="partial", feed_count=2, failed_feed_count=1, new_article_count=2,
        duplicate_within_source_count=3, cross_source_duplicate_candidate_count=0,
        articles=articles,
        feed_metrics=(
            FeedPollMetric(feed_id=1, polled_at="2026-11-21T05:01:00+00:00", new_article_count=1),
            FeedPollMetric(feed_id=16, polled_at="2026-11-21T05:02:00+00:00", error_count=1,
                           error_message="Kết nối quá thời gian"),
        ),
    )
    store.upsert_articles(articles, "2026-11-21T05:00:00+00:00")
    store.save_poll(report)
    return path, store


def test_seed_has_4_sources_5_categories_20_feeds(session):
    assert session.scalar(select(func.count()).select_from(Feed)) == 20
    seed(session)  # running twice changes nothing
    assert session.scalar(select(func.count()).select_from(Feed)) == 20


def test_import_articles_and_runs(session, collector_db):
    path, store = collector_db
    assert import_articles(session, store) == 2
    assert import_runs(session, str(path)) == 1
    session.commit()

    assert session.scalar(select(func.count()).select_from(Article)) == 2
    assert session.scalar(select(func.count()).select_from(ArticleFeed)) == 3

    dated, undated = (
        session.scalars(select(Article).where(Article.url == u)).one()
        for u in ("https://vnexpress.net/a", "https://tuoitre.vn/b")
    )
    assert dated.effective_at == dated.published_at
    assert undated.published_at is None and undated.effective_at == undated.first_seen_at
    # The offset is kept, not stripped: the same instant whatever time zone the database server uses.
    assert dated.published_at == datetime.fromisoformat("2026-11-21T04:55:56+00:00")

    run = session.scalars(select(Run)).one()
    assert (run.status, run.failed_feed_count, run.duplicate_count) == ("partial", 1, 3)
    assert run.data_as_of == run.started_at
    assert session.scalars(select(RunStep.step)).all() == ["collect"]
    results = {r.feed_id: r for r in session.scalars(select(FeedRunResult))}
    assert results[1].status == "ok" and results[1].fetched_at is not None
    assert results[16].status == "error" and results[16].fetched_at is None


def test_import_twice_adds_nothing(session, collector_db):
    path, store = collector_db
    for _ in range(2):
        import_articles(session, store)
        import_runs(session, str(path))
        session.commit()
    assert session.scalar(select(func.count()).select_from(Article)) == 2
    assert session.scalar(select(func.count()).select_from(ArticleFeed)) == 3
    assert session.scalar(select(func.count()).select_from(Run)) == 1


def test_unaccent_is_available(session):
    assert session.scalar(text("SELECT unaccent('Giá vàng')")) == "Gia vang"
