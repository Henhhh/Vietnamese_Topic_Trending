"""P1-5: the whole flow with the real collector, a fake network, and one feed that fails.

collector (fake fetcher, one feed raises) -> SQLite -> backend.pipeline.run (nlp, cluster, score) -> API.
Needs TEST_DATABASE_URL like backend/tests (see backend/tests/conftest.py).
"""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.db import get_session, make_session
from backend.app.main import app
from backend.app.models import Article, ArticleKeyword, Run, Topic, TopicArticle, TopicHourlyCount, TopicScore
from backend.pipeline.run import default_steps, run_pipeline
from backend.tests.conftest import URL, schema, session  # noqa: F401  (fixtures)
from collector.config import FEEDS
from collector.service import Collector
from collector.storage import SQLiteStore

T1 = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)  # 17:00 in Vietnam
FAILING_FEED = 2  # VnExpress, Thế giới

# feed_id -> (title, description) of what that feed publishes. The gold story is in four sources.
GOLD = {
    1: ("Giá vàng SJC tăng mạnh phá đỉnh lịch sử", "Giá vàng miếng SJC tăng mạnh trong phiên sáng, vượt đỉnh lịch sử."),
    6: ("Giá vàng SJC phá đỉnh lịch sử, tăng mạnh phiên sáng", "Vàng miếng SJC lập đỉnh lịch sử mới sau phiên tăng mạnh."),
    11: ("Vàng SJC tăng mạnh, lập đỉnh lịch sử mới", "Giá vàng SJC tăng mạnh, vượt đỉnh lịch sử của năm."),
    16: ("Giá vàng miếng SJC lập đỉnh lịch sử, tăng mạnh", "Vàng SJC tăng mạnh phiên sáng và phá đỉnh lịch sử."),
}
STORM = {
    3: ("Bão số 9 đổ bộ miền Trung, hàng nghìn người sơ tán", "Bão số 9 đổ bộ miền Trung, hàng nghìn người dân phải sơ tán."),
    7: ("Hàng nghìn người sơ tán khi bão số 9 đổ bộ miền Trung", "Bão số 9 gây mưa lớn, hàng nghìn người sơ tán ở miền Trung."),
}
# Appears only after the failing feed recovers: a fifth gold article that must join the existing topic.
GOLD_LATE = (FAILING_FEED, ("Vàng SJC tăng mạnh, phá đỉnh lịch sử", "Giá vàng SJC tăng mạnh và phá đỉnh lịch sử trong phiên chiều."))


def rss(items):
    body = "".join(
        f"<item><title>{t}</title><link>https://example.vn/{abs(hash(t)) % 10**9}</link>"
        f"<pubDate>{(T1 - timedelta(hours=2)).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate>"
        f"<description>{d}</description></item>"
        for t, d in items
    )
    return f"<rss><channel>{body}</channel></rss>".encode()


class FakeNetwork:
    def __init__(self):
        self.recovered = False
        self.now = T1

    def fetch(self, feed, timeout):
        if feed.feed_id == FAILING_FEED and not self.recovered:
            raise ConnectionError("feed unreachable")
        items = [v for k, v in {**GOLD, **STORM}.items() if k == feed.feed_id]
        if self.recovered and feed.feed_id == GOLD_LATE[0]:
            items.append(GOLD_LATE[1])
        return rss(items)


def test_the_flow_survives_a_failed_feed_and_recovers(session, tmp_path):
    network = FakeNetwork()
    path = tmp_path / "collector.sqlite3"
    collector = Collector(store=SQLiteStore(path), fetcher=network.fetch, clock=lambda: network.now)
    factory = lambda: make_session(URL)

    def override():
        with make_session(URL) as s:
            yield s

    app.dependency_overrides[get_session] = override
    try:
        client = TestClient(app)

        # --- a poll in which one feed fails
        poll = collector.collect_once()
        assert (poll.status, poll.failed_feed_count) == ("partial", 1)
        first = run_pipeline(factory, default_steps(str(path)))

        session.expire_all()
        run = session.get(Run, first)
        assert run.status == "partial" and run.failed_feed_count == 1  # "Hoàn thành một phần"
        assert run.data_as_of == T1
        assert session.scalar(select(func.count()).select_from(Article)) == 6  # the other feeds were processed
        assert session.scalar(select(func.count(func.distinct(ArticleKeyword.article_id)))) == 6
        topics = session.scalars(select(Topic)).all()
        assert len(topics) == 2  # the gold story and the storm story
        gold = next(t for t in topics if "vàng" in t.keywords or "vàng" in t.title.lower())
        assert session.scalar(select(func.count()).select_from(TopicArticle).where(TopicArticle.topic_id == gold.topic_id)) == 4
        assert session.scalar(select(func.count()).select_from(TopicScore).where(TopicScore.run_id == first)) == 2

        listing = client.get("/api/topics").json()
        assert listing["total"] == 2 and {t["topic_id"] for t in listing["topics"]} == {t.topic_id for t in topics}
        status = client.get("/api/status").json()
        assert status["latest_run"]["status"] == "partial"
        assert [s["status"] for s in status["latest_run"]["steps"]] == ["completed"] * 4
        assert [w["feed_id"] for w in status["warnings"]] == [FAILING_FEED]  # the page names the broken feed

        # --- the feed recovers 15 minutes later
        network.recovered, network.now = True, T1 + timedelta(minutes=15)
        assert collector.collect_once().status == "completed"
        second = run_pipeline(factory, default_steps(str(path)))

        session.expire_all()
        run = session.get(Run, second)
        assert run.status == "completed" and run.failed_feed_count == 0 and run.data_as_of == T1 + timedelta(minutes=15)
        assert session.scalar(select(func.count()).select_from(Article)) == 7  # nothing counted twice
        assert session.scalar(select(func.count()).select_from(Topic)) == 2
        late = session.scalar(select(Article.article_id).where(Article.title == GOLD_LATE[1][0]))
        assert session.scalar(select(TopicArticle.topic_id).where(TopicArticle.article_id == late)) == gold.topic_id
        counted = select(func.sum(TopicHourlyCount.article_count)).where(TopicHourlyCount.topic_id == gold.topic_id)
        assert session.scalar(counted) == 5  # rebuilt every run, not added to
        assert client.get("/api/status").json()["warnings"] == []
        assert client.get(f"/api/topics/{gold.topic_id}").status_code == 200  # the link kept working
    finally:
        app.dependency_overrides.clear()
