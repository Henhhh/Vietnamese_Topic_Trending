from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app import queries
from backend.app.db import get_session

router = APIRouter(prefix="/api")

Range = Literal["6h", "24h", "7d"]
Sort = Literal["score", "articles", "growth"]
KeywordSort = Literal["growth", "articles"]


class ApiError(Exception):
    """An error with an HTTP status and a code, turned into the JSON error body."""
    def __init__(self, status_code: int, code: str, message: str) -> None:
        """Keep the status, code and message for the error handler."""
        self.status_code, self.code, self.message = status_code, code, message


def check_source(session: Session, source: str | None) -> None:
    """Reject an unknown source code with a 422."""
    if source is not None and source not in {s.code for s in queries.list_sources(session)}:
        raise ApiError(422, "invalid_parameter", f"Unknown source: {source}")


def find_topic(session: Session, topic_id: str):
    """Unknown, non-numeric or out-of-range ids all give the same 404."""
    topic = queries.get_topic(session, int(topic_id)) if topic_id.isascii() and topic_id.isdigit() and int(topic_id) < 2**63 else None
    run = queries.latest_published_run(session) if topic else None
    if topic is None or run is None:
        raise ApiError(404, "topic_not_found", "Không tìm thấy chủ đề")
    return topic, run


@router.get("/topics")
def list_topics(
    range: Range = "24h",
    source: str | None = None,
    sort: Sort = "score",
    q: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    """GET /api/topics: the ranked topics of the Overview page."""
    check_source(session, source)
    return queries.overview(session, range, source, sort, q, limit, offset)


@router.get("/keywords")
def keyword_trends(
    range: Range = "7d",
    source: str | None = None,
    sort: KeywordSort = "growth",
    limit: int = Query(10, ge=1, le=50),
    session: Session = Depends(get_session),
):
    """GET /api/keywords: keywords ranked by growth or article count."""
    check_source(session, source)
    return queries.keyword_trends(session, range, source, sort, limit)


@router.get("/topics/{topic_id}")
def topic_detail(topic_id: str, range: Range = "24h", session: Session = Depends(get_session)):
    """GET /api/topics/{id}: one topic with its chart and first articles."""
    topic, run = find_topic(session, topic_id)
    # the first page of articles is embedded; the full list is /articles
    return queries.topic_detail(session, topic, range, run, limit=10)


@router.get("/topics/{topic_id}/articles")
def topic_articles(
    topic_id: str,
    range: Range = "24h",
    source: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    """GET /api/topics/{id}/articles: a page of the topic's articles, newest first."""
    topic, run = find_topic(session, topic_id)
    check_source(session, source)
    return queries.topic_articles(session, topic.topic_id, range, source, limit, offset, run.data_as_of)


@router.get("/status")
def status(session: Session = Depends(get_session)):
    """GET /api/status: feed health and the latest pipeline runs."""
    return queries.status(session)
