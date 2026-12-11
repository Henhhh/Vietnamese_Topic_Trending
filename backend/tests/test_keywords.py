"""Keyword trends on a small hand-built world; every expected number is worked out by hand.

Data as of 2026-11-16 08:15 (+07:00). Range 7d: current period from 10 Nov 00:00 (daily buckets 10..16 Nov),
previous period the same length just before it (from 3 Nov 15:45 to 10 Nov 00:00).
"""
from __future__ import annotations

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from backend.app.db import get_session, make_session
from backend.app.main import app
from backend.app.models import Article, ArticleKeyword, Run
from backend.tests.conftest import URL


def t(text: str) -> datetime:
    return datetime.fromisoformat(f"2026-{text}:00+07:00")


@pytest.fixture()
def client(session):
    session.add(Run(started_at=t("11-16 08:15"), finished_at=t("11-16 08:28"), status="completed", data_as_of=t("11-16 08:15")))
    n = 0

    def article(when, source, *keywords):
        nonlocal n
        n += 1
        a = Article(source_code=source, url=f"https://{source}.example/{n}", title=f"Bài {n}", description="mô tả",
                    published_at=t(when), first_seen_at=t(when), last_seen_at=t(when))
        session.add(a)
        session.flush()
        session.add_all(ArticleKeyword(article_id=a.article_id, keyword=k) for k in keywords)

    # "vàng": 6 now (10, 10, 12, 12, 12, 16 Nov; 3 sources), 3 before -> +100%
    for day, source in [("11-10", "vnexpress"), ("11-10", "tuoitre"), ("11-12", "vnexpress"), ("11-12", "vnexpress"),
                        ("11-12", "dantri"), ("11-16", "vnexpress")]:
        article(f"{day} 07:00", source, "vàng")  # 16 Nov 07:00 is before the data time of 08:15
    for _ in range(3):
        article("11-05 09:00", "vnexpress", "vàng")
    # "mưa": 5 now, only 1 before -> too little baseline, no percentage
    for _ in range(5):
        article("11-14 09:00", "dantri", "mưa")
    article("11-05 09:00", "dantri", "mưa")
    # "đều": 10 now, 10 before -> 0%
    for _ in range(10):
        article("11-11 09:00", "thanhnien", "đều")
        article("11-06 09:00", "thanhnien", "đều")
    # "nhỏ": 4 now, below the minimum count
    for _ in range(4):
        article("11-13 09:00", "vnexpress", "nhỏ")
    session.commit()

    def override():
        with make_session(URL) as s:
            yield s

    app.dependency_overrides[get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def by_keyword(body):
    return {k["keyword"]: k for k in body["keywords"]}


def test_numbers_and_defaults(client):
    body = client.get("/api/keywords").json()
    assert (body["range"], body["total"]) == ("7d", 3)  # "nhỏ" has 4 articles, under the minimum of 5
    assert body["data_as_of"] == "2026-11-16T08:15:00+07:00"
    rows = by_keyword(body)
    assert rows["vàng"] == {
        "keyword": "vàng", "article_count": 6, "previous_count": 3, "source_count": 3,
        "growth_pct": 100, "sparkline": [2, 0, 3, 0, 0, 0, 1],
    }
    assert rows["mưa"]["growth_pct"] is None and rows["mưa"]["previous_count"] == 1
    assert rows["đều"]["growth_pct"] == 0


def test_sort(client):
    growth = [k["keyword"] for k in client.get("/api/keywords?sort=growth").json()["keywords"]]
    assert growth == ["vàng", "đều", "mưa"]  # unknown growth last
    articles = [k["keyword"] for k in client.get("/api/keywords?sort=articles").json()["keywords"]]
    assert articles == ["đều", "vàng", "mưa"]


def test_source_filter_and_limit(client):
    rows = by_keyword(client.get("/api/keywords?source=vnexpress").json())
    assert set(rows) == set()  # vnexpress has 4 "vàng" now, under the minimum
    assert [k["keyword"] for k in client.get("/api/keywords?limit=1").json()["keywords"]] == ["vàng"]
    assert client.get("/api/keywords?limit=1").json()["total"] == 3


@pytest.mark.parametrize("query", ["sort=score", "range=30d", "source=nope", "limit=0", "limit=51"])
def test_bad_parameters_give_422(client, query):
    assert client.get(f"/api/keywords?{query}").status_code == 422


def test_empty_database(session):
    def override():
        with make_session(URL) as s:
            yield s

    app.dependency_overrides[get_session] = override
    try:
        body = TestClient(app).get("/api/keywords").json()
    finally:
        app.dependency_overrides.clear()
    assert body == {"data_as_of": None, "range": "7d", "total": 0, "keywords": []}
