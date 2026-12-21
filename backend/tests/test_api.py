"""API tests on a small hand-built world; every expected number is worked out by hand.

Data as of 2026-11-16 08:15 (+07:00). Last 24h bucket = 08:00-10:00, window starts 15 Nov 10:00.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.db import get_session, make_session
from backend.app.main import app
from backend.app.models import (
    Article, ArticleKeyword, FeedRunResult, Run, RunStep, Topic, TopicArticle, TopicScore,
)
from backend.app.queries import status
from backend.tests.conftest import URL

SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "api-samples"


def t(text: str) -> datetime:
    return datetime.fromisoformat(f"2026-{text}:00+07:00")


class World:
    def __init__(self, session):
        self.s = session
        self.n = 0

    def article(self, topic_id, when, source, keywords=(), description="mô tả"):
        self.n += 1
        a = Article(
            source_code=source, url=f"https://{source}.example/{self.n}", title=f"Bài {self.n}",
            description=description, published_at=t(when), first_seen_at=t(when), last_seen_at=t(when),
        )
        self.s.add(a)
        self.s.flush()
        if topic_id:
            self.s.add(TopicArticle(article_id=a.article_id, topic_id=topic_id))
        for k in keywords:
            self.s.add(ArticleKeyword(article_id=a.article_id, keyword=k))
        return a


@pytest.fixture()
def client(session):
    w = World(session)
    r0 = Run(started_at=t("11-16 07:15"), finished_at=t("11-16 07:25"), status="completed", data_as_of=t("11-16 07:15"),
             new_article_count=100, duplicate_count=10)
    r1 = Run(started_at=t("11-16 08:15"), finished_at=t("11-16 08:28"), status="partial", data_as_of=t("11-16 08:15"),
             new_article_count=214, duplicate_count=37, failed_feed_count=1)
    r2 = Run(started_at=t("11-16 08:30"), status="running", new_article_count=178, duplicate_count=29, failed_feed_count=1)
    # Finished after r1 but only collected articles (no scores): must not replace r1 in the rankings
    r3 = Run(started_at=t("11-16 08:20"), finished_at=t("11-16 08:22"), status="completed", data_as_of=t("11-16 08:20"),
             new_article_count=40, duplicate_count=3)
    session.add_all([r0, r1, r2, r3])
    session.flush()
    session.add_all([
        RunStep(run_id=r2.run_id, step="collect", status="completed", started_at=t("11-16 08:30"), finished_at=t("11-16 08:34")),
        RunStep(run_id=r2.run_id, step="nlp", status="completed", started_at=t("11-16 08:34"), finished_at=t("11-16 08:38")),
        RunStep(run_id=r2.run_id, step="cluster", status="running", started_at=t("11-16 08:38")),
    ])
    for feed_id in range(1, 20):
        session.add(FeedRunResult(run_id=r1.run_id, feed_id=feed_id, status="ok", fetched_at=t("11-16 08:20"), new_article_count=2))
    session.add(FeedRunResult(run_id=r1.run_id, feed_id=20, status="error", error_message="Kết nối quá thời gian"))
    session.add(FeedRunResult(run_id=r0.run_id, feed_id=20, status="ok", fetched_at=t("11-16 07:20"), new_article_count=1))
    session.add(FeedRunResult(run_id=r2.run_id, feed_id=1, status="ok", fetched_at=t("11-16 08:32"), new_article_count=5))

    def topic(title, keywords, first="11-14 06:15"):
        row = Topic(title=title, keywords=keywords, first_seen_at=t(first), updated_at=t("11-16 08:15"))
        session.add(row)
        session.flush()
        return row.topic_id

    t1 = topic("Giá vàng trong nước biến động", ["giá vàng", "SJC", "thị trường"])
    t2 = topic("Mưa lớn tại miền Trung", ["mưa lớn", "miền Trung", "cảnh báo"])
    t3 = topic("Thị trường xe điện Việt Nam", ["xe điện", "hạ tầng sạc", "Đồng Nai"])
    t4 = topic("Điều chỉnh lịch thi", ["kỳ thi"], first="11-01 06:00")  # cooled: no score in the latest run
    session.add_all([
        TopicScore(topic_id=t1, run_id=r1.run_id, score=92, status="rising"),
        TopicScore(topic_id=t2, run_id=r1.run_id, score=87, status="new"),
        TopicScore(topic_id=t3, run_id=r1.run_id, score=61, status="stable"),
        TopicScore(topic_id=t4, run_id=r0.run_id, score=48, status="falling"),
    ])
    # Topic 1: 6 articles in the 24h window, 8 in the previous period (growth -25%)
    a1 = w.article(t1, "11-16 08:05", "vnexpress", ["giá vàng", "SJC"], description="x" * 300)
    w.article(t1, "11-16 08:10", "tuoitre", ["giá vàng"])
    w.article(t1, "11-16 08:12", "thanhnien", ["giá vàng", "thị trường"])
    w.article(t1, "11-16 07:00", "vnexpress", ["SJC"])
    w.article(t1, "11-16 06:10", "vnexpress", ["giá vàng"])
    w.article(t1, "11-15 10:30", "dantri", ["giá vàng"])
    w.article(t1, "11-15 09:00", "vnexpress", ["giá vàng"])  # previous period
    w.article(t1, "11-15 00:30", "tuoitre")  # previous period
    for _ in range(6):
        w.article(t1, "11-15 08:00", "vnexpress")  # previous period
    # Topic 2: 3 articles, new
    w.article(t2, "11-16 07:30", "dantri")
    w.article(t2, "11-16 07:31", "dantri")
    w.article(t2, "11-16 07:32", "tuoitre")
    # Topic 3: 12 now, 10 in the previous period (also yesterday at the same hours)
    for i in range(12):
        w.article(t3, "11-16 06:00", "vnexpress" if i % 2 else "thanhnien")
    for _ in range(10):
        w.article(t3, "11-15 05:00", "vnexpress")
    # Topic 4: old
    w.article(t4, "11-01 06:00", "dantri")
    # An article that belongs to no topic
    w.article(None, "11-16 07:00", "tuoitre")
    t1_row = session.get(Topic, t1)
    t1_row.representative_article_id = a1.article_id
    session.commit()

    def override():
        with make_session(URL) as s:
            yield s

    app.dependency_overrides[get_session] = override
    c = TestClient(app)
    c.ids = {"gold": t1, "rain": t2, "ev": t3, "cooled": t4}
    yield c
    app.dependency_overrides.clear()


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [shape(value[0])] if value else []
    return "leaf"


# ------------------------------------------------------------------ contract

@pytest.mark.parametrize("path, sample", [
    ("/api/topics", "overview"),
    ("/api/status", "status"),
])
def test_response_has_the_same_fields_as_the_sample(client, path, sample):
    expected = json.loads((SAMPLES / f"{sample}.json").read_text(encoding="utf-8"))
    assert shape(client.get(path).json()) == shape(expected)


def test_topic_detail_has_the_same_fields_as_the_sample(client):
    expected = json.loads((SAMPLES / "topic-detail.json").read_text(encoding="utf-8"))
    assert shape(client.get(f"/api/topics/{client.ids['gold']}").json()) == shape(expected)


# ------------------------------------------------------------------ overview

def test_overview_default_ranking_and_numbers(client):
    body = client.get("/api/topics").json()
    assert body["data_as_of"] == "2026-11-16T08:15:00+07:00"
    assert [s["code"] for s in body["sources"]] == ["vnexpress", "tuoitre", "thanhnien", "dantri"]
    assert body["total"] == 3 and body["limit"] == 10 and body["offset"] == 0
    gold, rain, ev = body["topics"]
    assert [x["rank"] for x in body["topics"]] == [1, 2, 3]
    assert gold == {
        "topic_id": client.ids["gold"], "rank": 1, "title": "Giá vàng trong nước biến động",
        "keywords": ["giá vàng", "SJC", "thị trường"], "status": "rising", "score": 92,
        "article_count": 6, "source_count": 4, "growth_pct": -25,  # (6-8)/8
        "sparkline": [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 3],
    }
    assert rain["status"] == "new" and rain["growth_pct"] is None and rain["article_count"] == 3
    assert ev["article_count"] == 12 and ev["growth_pct"] == 20 and ev["source_count"] == 2  # (12-10)/10
    assert body["summary"] == {
        "article_count": 22, "topic_count": 3, "rising_topic_count": 1, "feeds_ok": 19, "feeds_total": 20,
    }


def test_overview_ranges(client):
    six = {x["title"]: x for x in client.get("/api/topics?range=6h").json()["topics"]}
    assert six["Giá vàng trong nước biến động"]["sparkline"] == [0, 0, 0, 1, 1, 3]
    assert six["Giá vàng trong nước biến động"]["article_count"] == 5
    assert six["Thị trường xe điện Việt Nam"]["growth_pct"] == 20  # same hours yesterday
    seven = {x["title"]: x for x in client.get("/api/topics?range=7d").json()["topics"]}
    assert seven["Giá vàng trong nước biến động"]["sparkline"] == [0, 0, 0, 0, 0, 9, 5]
    assert seven["Giá vàng trong nước biến động"]["article_count"] == 14


def test_overview_source_filter(client):
    body = client.get("/api/topics?source=dantri").json()
    assert [(x["title"], x["article_count"], x["source_count"]) for x in body["topics"]] == [
        ("Giá vàng trong nước biến động", 1, 1), ("Mưa lớn tại miền Trung", 2, 1),
    ]
    assert body["total"] == 2 and body["summary"]["article_count"] == 3
    assert [s["code"] for s in body["sources"]] == ["vnexpress", "tuoitre", "thanhnien", "dantri"]  # filter keeps all


def test_overview_sort(client):
    def titles(sort):
        return [x["topic_id"] for x in client.get(f"/api/topics?sort={sort}").json()["topics"]]
    ids = client.ids
    assert titles("score") == [ids["gold"], ids["rain"], ids["ev"]]
    assert titles("articles") == [ids["ev"], ids["gold"], ids["rain"]]
    assert titles("growth") == [ids["ev"], ids["gold"], ids["rain"]]  # +20, -25, then topics without growth


@pytest.mark.parametrize("q, expected", [
    ("gia vang", ["Giá vàng trong nước biến động"]),
    ("GIÁ VÀNG", ["Giá vàng trong nước biến động"]),
    ("sjc", ["Giá vàng trong nước biến động"]),       # matches a keyword
    ("dong nai", ["Thị trường xe điện Việt Nam"]),    # đ -> d
    ("mien trung", ["Mưa lớn tại miền Trung"]),
    ("thi truong", ["Giá vàng trong nước biến động", "Thị trường xe điện Việt Nam"]),
    ("zzz", []),
    ("100%", []),                                      # % is literal, not a wildcard
])
def test_overview_search(client, q, expected):
    assert [x["title"] for x in client.get("/api/topics", params={"q": q}).json()["topics"]] == expected


def test_overview_pagination(client):
    page = client.get("/api/topics?limit=2&offset=1").json()
    assert page["total"] == 3 and [x["rank"] for x in page["topics"]] == [2, 3]
    assert client.get("/api/topics?offset=5").json()["topics"] == []


def test_rankings_come_from_the_latest_scored_run(client):
    # r3 finished later (08:20) but has no scores, so the topics still come from r1 (08:15)
    body = client.get("/api/topics").json()
    assert body["data_as_of"] == "2026-11-16T08:15:00+07:00" and body["total"] == 3


def test_no_scored_run_gives_empty_list_with_a_time(session):
    session.add(Run(started_at=t("11-16 08:15"), finished_at=t("11-16 08:20"), status="completed", data_as_of=t("11-16 08:15")))
    session.commit()

    def override():
        with make_session(URL) as s:
            yield s
    app.dependency_overrides[get_session] = override
    try:
        body = TestClient(app).get("/api/topics").json()
        assert body["data_as_of"] == "2026-11-16T08:15:00+07:00" and body["topics"] == [] and body["total"] == 0
    finally:
        app.dependency_overrides.clear()


def test_cooled_topic_is_listed_last_without_a_score(client, session):
    World(session).article(client.ids["cooled"], "11-12 06:00", "dantri")
    session.commit()
    topics = client.get("/api/topics?range=7d&limit=50").json()["topics"]
    last = topics[-1]
    assert (last["topic_id"], last["score"], last["status"]) == (client.ids["cooled"], None, None)
    assert client.ids["cooled"] not in [x["topic_id"] for x in client.get("/api/topics").json()["topics"]]


@pytest.mark.parametrize("query", [
    "range=1h", "sort=name", "source=bbc", "limit=0", "limit=51", "offset=-1", "limit=abc",
])
def test_bad_parameters_give_422(client, query):
    response = client.get(f"/api/topics?{query}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_parameter"


def test_empty_database(session):
    def override():
        with make_session(URL) as s:
            yield s
    app.dependency_overrides[get_session] = override
    try:
        c = TestClient(app)
        body = c.get("/api/topics").json()
        assert body["data_as_of"] is None and body["topics"] == [] and body["total"] == 0
        assert len(body["sources"]) == 4
        status = c.get("/api/status").json()
        assert status["latest_run"] is None and status["last_completed_run"] is None and status["recent_runs"] == []
        assert status["summary"]["feeds_no_data"] == 20
        assert c.get("/api/topics/1").status_code == 404
    finally:
        app.dependency_overrides.clear()


# -------------------------------------------------------------------- detail

def test_topic_detail(client):
    body = client.get(f"/api/topics/{client.ids['gold']}").json()
    assert body["topic"] == {
        "topic_id": client.ids["gold"], "title": "Giá vàng trong nước biến động",
        "keywords": ["giá vàng", "SJC", "thị trường"], "status": "rising",
        "first_seen_at": "2026-11-14T06:15:00+07:00", "updated_at": "2026-11-16T08:15:00+07:00",
        "score": 92, "article_count": 6, "source_count": 4, "source_total": 4,
        "growth_pct": -25, "growth_baseline": "previous_period",
    }
    points = body["timeline"]["points"]
    assert body["timeline"]["bucket"] == "2h" and len(points) == 12
    assert points[0] == {"start": "2026-11-15T10:00:00+07:00", "count": 1, "complete": True}
    assert points[-1] == {"start": "2026-11-16T08:00:00+07:00", "count": 3, "complete": False}
    assert body["related_keywords"] == [
        {"keyword": "giá vàng", "count": 5}, {"keyword": "SJC", "count": 2}, {"keyword": "thị trường", "count": 1},
    ]
    assert {d["source"]["code"]: d["article_count"] for d in body["source_distribution"]} == {
        "vnexpress": 3, "tuoitre": 1, "thanhnien": 1, "dantri": 1,
    }
    assert len(body["representative_article"]["excerpt"]) == 200
    assert body["articles"]["total"] == 6 and len(body["articles"]["items"]) == 6
    assert body["articles"]["items"][0]["published_at"] == "2026-11-16T08:12:00+07:00"  # newest first


def test_topic_detail_range_and_baseline_label(client):
    body = client.get(f"/api/topics/{client.ids['ev']}?range=6h").json()
    assert body["topic"]["growth_baseline"] == "same_hours_yesterday"
    assert body["topic"]["growth_pct"] == 20 and body["timeline"]["bucket"] == "1h"
    assert len(body["timeline"]["points"]) == 6


def test_cooled_topic_still_opens(client):
    body = client.get(f"/api/topics/{client.ids['cooled']}").json()
    assert body["topic"]["status"] is None and body["topic"]["score"] is None  # its old score is not shown
    assert body["topic"]["article_count"] == 0 and body["representative_article"] is None


@pytest.mark.parametrize("topic_id", ["999999", "abc", "-1", "1.5", "9" * 30, "٣"])
def test_unknown_topic_is_404(client, topic_id):
    for suffix in ("", "/articles"):
        response = client.get(f"/api/topics/{topic_id}{suffix}")
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "topic_not_found", "message": "Không tìm thấy chủ đề"}}


def test_unknown_route_uses_the_same_error_shape(client):
    response = client.get("/api/nothing")
    assert response.status_code == 404 and response.json()["error"]["code"] == "not_found"


# ------------------------------------------------------------------ articles

def test_topic_articles_paging_and_source_filter(client):
    base = f"/api/topics/{client.ids['gold']}/articles"
    page1 = client.get(base, params={"limit": 4}).json()
    page2 = client.get(base, params={"limit": 4, "offset": 4}).json()
    assert page1["total"] == page2["total"] == 6 and len(page1["items"]) == 4 and len(page2["items"]) == 2
    times = [a["published_at"] for a in page1["items"] + page2["items"]]
    assert times == sorted(times, reverse=True)
    only = client.get(base, params={"source": "vnexpress"}).json()
    assert only["total"] == 3 and {a["source"]["code"] for a in only["items"]} == {"vnexpress"}
    assert client.get(base, params={"range": "6h"}).json()["total"] == 5
    assert client.get(base, params={"source": "bbc"}).status_code == 422


# -------------------------------------------------------------------- status

def test_status(client):
    body = client.get("/api/status").json()
    assert body["data_as_of"] == "2026-11-16T08:20:00+07:00"  # latest finished run, scored or not
    assert body["summary"] == {"feeds_total": 20, "feeds_ok": 19, "feeds_error": 1, "feeds_no_data": 0}
    feeds = {f["feed_id"]: f for f in body["feeds"]}
    assert len(feeds) == 20
    assert feeds[1]["new_article_count"] == 5 and feeds[1]["last_fetched_at"] == "2026-11-16T08:32:00+07:00"  # newest run
    assert feeds[2]["last_fetched_at"] == "2026-11-16T08:20:00+07:00"
    assert feeds[20]["status"] == "error" and feeds[20]["error_message"] == "Kết nối quá thời gian"
    assert feeds[20]["last_fetched_at"] == "2026-11-16T07:20:00+07:00"  # last success, from the earlier run
    assert [w["feed_id"] for w in body["warnings"]] == [20]
    assert body["warnings"][0]["last_success_at"] == "2026-11-16T07:20:00+07:00"
    latest = body["latest_run"]
    assert latest["status"] == "running" and latest["finished_at"] is None
    assert [(s["step"], s["status"]) for s in latest["steps"]] == [
        ("collect", "completed"), ("nlp", "completed"), ("cluster", "running"), ("score", "pending"),
    ]
    assert body["last_completed_run"]["status"] == "completed" and "steps" not in body["last_completed_run"]
    assert [r["status"] for r in body["recent_runs"]] == ["running", "completed", "partial", "completed"]


def test_status_with_only_imported_polls_still_shows_them(session):
    poll = Run(started_at=t("11-16 08:45"), finished_at=t("11-16 08:46"), status="completed", data_as_of=t("11-16 08:45"))
    session.add(poll)
    session.flush()
    session.add(RunStep(run_id=poll.run_id, step="collect", status="completed", started_at=poll.started_at))
    session.commit()
    body = status(session)
    assert body["latest_run"]["run_id"] == body["last_completed_run"]["run_id"] == poll.run_id
    assert [r["run_id"] for r in body["recent_runs"]] == [poll.run_id]


def test_status_log_leaves_out_imported_collector_polls(client, session):
    before = client.get("/api/status").json()
    poll = Run(started_at=t("11-16 08:45"), finished_at=t("11-16 08:46"), status="completed", data_as_of=t("11-16 08:45"),
               new_article_count=3, duplicate_count=1)
    session.add(poll)
    session.flush()
    session.add(RunStep(run_id=poll.run_id, step="collect", status="completed", started_at=poll.started_at))
    session.commit()
    after = client.get("/api/status").json()
    assert after["data_as_of"] == "2026-11-16T08:45:00+07:00"  # the data is newer
    assert [after[k] for k in ("latest_run", "last_completed_run", "recent_runs")] == [
        before[k] for k in ("latest_run", "last_completed_run", "recent_runs")
    ]
