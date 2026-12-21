"""All reads behind the API. Counts come straight from articles + topic_articles."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, literal, or_, select
from sqlalchemy.orm import Session

from backend.app.config import KEYWORD_MIN_COUNT, MIN_BASELINE
from backend.app.models import (
    Article,
    ArticleKeyword,
    Category,
    Feed,
    FeedRunResult,
    Run,
    RunStep,
    Source,
    Topic,
    TopicArticle,
    TopicScore,
)

VN = timezone(timedelta(hours=7))
DONE = ("completed", "partial")
EXCERPT_CHARS = 200
STEPS = ("collect", "nlp", "cluster", "score")
# range -> (number of buckets, bucket size, label shown to the client)
RANGES = {
    "6h": (6, timedelta(hours=1), "1h"),
    "24h": (12, timedelta(hours=2), "2h"),
    "7d": (7, timedelta(days=1), "1d"),
}


def iso(value: datetime | None) -> str | None:
    """An ISO 8601 string in Vietnam time (None stays None)."""
    return value.astimezone(VN).isoformat() if value else None


def excerpt(text: str) -> str:
    """The description cut to EXCERPT_CHARS characters."""
    text = text.strip()
    return text if len(text) <= EXCERPT_CHARS else text[: EXCERPT_CHARS - 1].rstrip() + "…"


def round_half_up(value: float) -> int:
    """Round .5 upwards (Python's round() goes to the even number)."""
    return math.floor(value + 0.5)


# ---------------------------------------------------------------- time windows

@dataclass(frozen=True)
class Window:
    """Buckets sit on round Vietnam clock times; the last one is cut off at `end`."""

    label: str
    step: timedelta
    starts: list[datetime]
    end: datetime  # data_as_of
    prev_start: datetime
    prev_end: datetime  # exclusive
    baseline: str

    def bucket_index(self, moment: datetime) -> int | None:
        """The chart bucket a moment falls in, or None if outside the range."""
        index = (moment - self.starts[0]) // self.step
        return index if 0 <= index < len(self.starts) else None


def make_window(range_code: str, as_of: datetime) -> Window:
    """The chart buckets, the current period and the baseline period of a range, for a data time."""
    count, step, label = RANGES[range_code]
    local = as_of.astimezone(VN)
    if step == timedelta(days=1):
        last = local.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        hours = step // timedelta(hours=1)
        last = local.replace(hour=local.hour - local.hour % hours, minute=0, second=0, microsecond=0)
    first = last - (count - 1) * step
    if range_code == "6h":  # same hours on the previous day
        prev_start, prev_end = first - timedelta(days=1), as_of - timedelta(days=1)
        baseline = "same_hours_yesterday"
    else:  # the period of the same length just before
        length = as_of - first
        prev_start, prev_end = first - length, first
        baseline = "previous_period"
    return Window(label, step, [first + i * step for i in range(count)], as_of, prev_start, prev_end, baseline)


# ------------------------------------------------------------------- reference

def latest_done_run(session: Session) -> Run | None:
    """The latest completed or partial run that has a data time."""
    return session.scalars(
        select(Run).where(Run.status.in_(DONE), Run.data_as_of.is_not(None)).order_by(Run.started_at.desc()).limit(1)
    ).first()


def latest_published_run(session: Session) -> Run | None:
    """The run the rankings come from: the latest finished run that has topic scores.

    A run that only collected articles (for example one imported from the collector) has no
    scores, so it must not replace the last full run. Before any run has scores, fall back to
    the latest finished run so the page still shows a time and an empty list.
    """
    scored = session.scalars(
        select(Run)
        .where(Run.status.in_(DONE), Run.data_as_of.is_not(None), Run.run_id.in_(select(TopicScore.run_id)))
        .order_by(Run.started_at.desc())
        .limit(1)
    ).first()
    return scored or latest_done_run(session)


def list_sources(session: Session) -> list[Source]:
    """All sources, in the order of their first feed."""
    first_feed = select(func.min(Feed.feed_id)).where(Feed.source_code == Source.code).scalar_subquery()
    return list(session.scalars(select(Source).order_by(first_feed, Source.code)))


def source_dict(source: Source) -> dict:
    """A source as the API shows it."""
    return {"code": source.code, "name": source.name}


# ------------------------------------------------------------------ topic stats

@dataclass
class Stats:
    """Article counts of one topic or keyword: per bucket, in the period, in the baseline, and its sources."""
    buckets: list[int]
    count: int = 0
    prev: int = 0
    sources: set[str] = field(default_factory=set)


def load_stats(session: Session, window: Window, source: str | None, topic_ids: list[int] | None) -> dict[int, Stats]:
    """Count each topic's articles per bucket, in the period and in the baseline period."""
    lo = min(window.starts[0], window.prev_start)
    stmt = (
        select(TopicArticle.topic_id, Article.effective_at, Article.source_code)
        .join(Article, Article.article_id == TopicArticle.article_id)
        .where(Article.effective_at >= lo, Article.effective_at <= window.end)
    )
    if source:
        stmt = stmt.where(Article.source_code == source)
    if topic_ids is not None:
        stmt = stmt.where(TopicArticle.topic_id.in_(topic_ids))
    stats: dict[int, Stats] = defaultdict(lambda: Stats([0] * len(window.starts)))
    for topic_id, moment, source_code in session.execute(stmt):
        item = stats[topic_id]
        if moment >= window.starts[0]:
            item.count += 1
            item.sources.add(source_code)
            index = window.bucket_index(moment)
            if index is not None:
                item.buckets[index] += 1
        elif window.prev_start <= moment < window.prev_end:
            item.prev += 1
    return stats


def growth_pct(stats: Stats, status: str | None) -> int | None:
    """Percent change against the baseline; None for a new topic or a baseline under MIN_BASELINE."""
    if status == "new" or stats.prev < MIN_BASELINE:
        return None
    return round_half_up((stats.count - stats.prev) * 100 / stats.prev)


def like_pattern(text: str) -> str:
    """A LIKE pattern that matches the text as a substring, with %, _ and backslash taken literally."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# --------------------------------------------------------------------- overview

def overview(session: Session, range_code: str, source: str | None, sort: str, q: str | None, limit: int, offset: int) -> dict:
    """The Overview page: summary numbers and the ranked, filtered, paged topics."""
    sources = [source_dict(s) for s in list_sources(session)]
    run = latest_published_run(session)
    base = {"data_as_of": None, "range": range_code, "sources": sources, "total": 0, "limit": limit, "offset": offset, "topics": []}
    feeds = feed_statuses(session)
    summary = {
        "article_count": 0, "topic_count": 0, "rising_topic_count": 0,
        "feeds_ok": feeds["summary"]["feeds_ok"], "feeds_total": feeds["summary"]["feeds_total"],
    }
    if run is None:
        return {**base, "summary": summary}

    window = make_window(range_code, run.data_as_of)
    scored = {
        topic_id: (score, status)
        for topic_id, score, status in session.execute(
            select(TopicScore.topic_id, TopicScore.score, TopicScore.status).where(TopicScore.run_id == run.run_id)
        )
    }
    # Every topic with an article in the range; one with nothing in the latest 24 hours has no score.
    stats = load_stats(session, window, source, None)
    topic_stmt = select(Topic).where(Topic.topic_id.in_([i for i, item in stats.items() if item.count]))
    if q and q.strip():
        pattern = func.unaccent(literal(like_pattern(q.strip())))
        topic_stmt = topic_stmt.where(
            or_(
                func.unaccent(Topic.title).ilike(pattern, escape="\\"),
                func.unaccent(func.array_to_string(Topic.keywords, " ")).ilike(pattern, escape="\\"),
            )
        )
    topics = {t.topic_id: t for t in session.scalars(topic_stmt)}

    rows = []
    for topic_id, item in stats.items():
        if item.count == 0 or topic_id not in topics:
            continue
        score, status = scored.get(topic_id, (None, None))
        score = None if score is None else float(score)
        rows.append((topics[topic_id], item, score, status, growth_pct(item, status)))

    keys = {
        # Unscored topics go after scored ones, the busiest first.
        "score": lambda r: (r[2] is None, -(r[2] or 0), -r[1].count, r[0].topic_id),
        "articles": lambda r: (-r[1].count, -(r[2] or 0), r[0].topic_id),
        "growth": lambda r: (r[4] is None, -(r[4] or 0), -(r[2] or 0), -r[1].count, r[0].topic_id),
    }
    rows.sort(key=keys[sort])

    article_total = session.scalar(
        select(func.count()).select_from(Article).where(Article.effective_at >= window.starts[0], Article.effective_at <= window.end)
        .where(*([Article.source_code == source] if source else []))
    )
    page = rows[offset : offset + limit]
    return {
        "data_as_of": iso(run.data_as_of),
        "range": range_code,
        "summary": {
            **summary,
            "article_count": article_total,
            "topic_count": len(rows),
            "rising_topic_count": sum(1 for r in rows if r[3] == "rising"),
        },
        "sources": sources,
        "total": len(rows),
        "limit": limit,
        "offset": offset,
        "topics": [
            {
                "topic_id": topic.topic_id,
                "rank": offset + i + 1,
                "title": topic.title,
                "keywords": list(topic.keywords),
                "status": status,
                "score": None if score is None else round_half_up(score),
                "article_count": item.count,
                "source_count": len(item.sources),
                "growth_pct": growth,
                "sparkline": item.buckets,
            }
            for i, (topic, item, score, status, growth) in enumerate(page, start=0)
        ],
    }


# --------------------------------------------------------------- keyword trends

def keyword_trends(session: Session, range_code: str, source: str | None, sort: str, limit: int) -> dict:
    """Keywords by the number of articles that carry them, against the baseline period of the range."""
    run = latest_published_run(session)
    if run is None:
        return {"data_as_of": None, "range": range_code, "total": 0, "keywords": []}
    window = make_window(range_code, run.data_as_of)
    stmt = (
        select(ArticleKeyword.keyword, Article.effective_at, Article.source_code)
        .join(Article, Article.article_id == ArticleKeyword.article_id)
        .where(Article.effective_at >= min(window.starts[0], window.prev_start), Article.effective_at <= window.end)
    )
    if source:
        stmt = stmt.where(Article.source_code == source)
    stats: dict[str, Stats] = defaultdict(lambda: Stats([0] * len(window.starts)))
    for keyword, moment, source_code in session.execute(stmt):
        item = stats[keyword]
        if moment >= window.starts[0]:
            item.count += 1
            item.sources.add(source_code)
            index = window.bucket_index(moment)
            if index is not None:
                item.buckets[index] += 1
        elif window.prev_start <= moment < window.prev_end:
            item.prev += 1

    rows = [(keyword, item, growth_pct(item, None)) for keyword, item in stats.items() if item.count >= KEYWORD_MIN_COUNT]
    keys = {
        "growth": lambda r: (r[2] is None, -(r[2] or 0), -r[1].count, r[0]),
        "articles": lambda r: (-r[1].count, r[0]),
    }
    rows.sort(key=keys[sort])
    return {
        "data_as_of": iso(run.data_as_of),
        "range": range_code,
        "total": len(rows),
        "keywords": [
            {
                "keyword": keyword,
                "article_count": item.count,
                "previous_count": item.prev,
                "source_count": len(item.sources),
                "growth_pct": growth,
                "sparkline": item.buckets,
            }
            for keyword, item, growth in rows[:limit]
        ],
    }


# ------------------------------------------------------------------ topic detail

def get_topic(session: Session, topic_id: int) -> Topic | None:
    """One topic by id, or None."""
    return session.get(Topic, topic_id)


def _article_item(article: Article, sources: dict[str, Source]) -> dict:
    """An article as the API shows it."""
    return {
        "url": article.url,
        "title": article.title,
        "excerpt": excerpt(article.description),
        # effective_at: the publish time, or when we first saw the article if the feed gave none
        "published_at": iso(article.effective_at),
        "source": source_dict(sources[article.source_code]),
    }


def topic_articles(session: Session, topic_id: int, range_code: str, source: str | None, limit: int, offset: int, as_of: datetime) -> dict:
    """A page of a topic's articles in the range, newest first."""
    window = make_window(range_code, as_of)
    where = [
        TopicArticle.topic_id == topic_id,
        Article.effective_at >= window.starts[0],
        Article.effective_at <= window.end,
    ]
    if source:
        where.append(Article.source_code == source)
    base = select(Article).join(TopicArticle, TopicArticle.article_id == Article.article_id).where(*where)
    total = session.scalar(select(func.count()).select_from(base.subquery()))
    articles = session.scalars(base.order_by(Article.effective_at.desc(), Article.article_id.desc()).limit(limit).offset(offset))
    sources = {s.code: s for s in list_sources(session)}
    return {"total": total, "limit": limit, "offset": offset, "items": [_article_item(a, sources) for a in articles]}


def topic_detail(session: Session, topic: Topic, range_code: str, run: Run, limit: int) -> dict:
    """One topic: counts, chart, per-source split, related keywords and the first articles."""
    window = make_window(range_code, run.data_as_of)
    sources = list_sources(session)
    by_code = {s.code: s for s in sources}
    item = load_stats(session, window, None, [topic.topic_id]).get(topic.topic_id) or Stats([0] * len(window.starts))

    # Only the published run counts: a topic that cooled down has no score, as on the Overview.
    published = session.execute(
        select(TopicScore.score, TopicScore.status)
        .where(TopicScore.topic_id == topic.topic_id, TopicScore.run_id == run.run_id)
    ).first()
    score, status = (published[0], published[1]) if published else (None, None)

    in_window = [
        TopicArticle.topic_id == topic.topic_id,
        Article.effective_at >= window.starts[0],
        Article.effective_at <= window.end,
    ]
    per_source = dict(
        session.execute(
            select(Article.source_code, func.count()).join(TopicArticle, TopicArticle.article_id == Article.article_id)
            .where(*in_window).group_by(Article.source_code)
        ).all()
    )
    keyword_counts = Counter(
        dict(
            session.execute(
                select(ArticleKeyword.keyword, func.count())
                .join(TopicArticle, TopicArticle.article_id == ArticleKeyword.article_id)
                .join(Article, Article.article_id == ArticleKeyword.article_id)
                .where(*in_window).group_by(ArticleKeyword.keyword)
            ).all()
        )
    )
    related = sorted(keyword_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
    representative = session.get(Article, topic.representative_article_id) if topic.representative_article_id else None

    return {
        "data_as_of": iso(run.data_as_of),
        "range": range_code,
        "topic": {
            "topic_id": topic.topic_id,
            "title": topic.title,
            "keywords": list(topic.keywords),
            "status": status,
            "first_seen_at": iso(topic.first_seen_at),
            "updated_at": iso(topic.updated_at),
            "score": None if score is None else round_half_up(float(score)),
            "article_count": item.count,
            "source_count": len(item.sources),
            "source_total": len(sources),
            "growth_pct": growth_pct(item, status),
            "growth_baseline": window.baseline,
        },
        "timeline": {
            "bucket": window.label,
            "points": [
                {"start": iso(start), "count": item.buckets[i], "complete": start + window.step <= window.end}
                for i, start in enumerate(window.starts)
            ],
        },
        "representative_article": _article_item(representative, by_code) if representative else None,
        "articles": topic_articles(session, topic.topic_id, range_code, None, limit, 0, run.data_as_of),
        "related_keywords": [{"keyword": k, "count": c} for k, c in related],
        "source_distribution": [{"source": source_dict(s), "article_count": per_source.get(s.code, 0)} for s in sources],
    }


# ----------------------------------------------------------------------- status

def feed_statuses(session: Session) -> dict:
    """The state of each of the 20 feeds in its latest run, with totals."""
    feeds = session.execute(
        select(Feed, Source, Category).join(Source, Source.code == Feed.source_code)
        .join(Category, Category.code == Feed.category_code).order_by(Feed.feed_id)
    ).all()
    latest = {
        r.feed_id: r
        for r in session.scalars(
            select(FeedRunResult).distinct(FeedRunResult.feed_id).order_by(FeedRunResult.feed_id, FeedRunResult.run_id.desc())
        )
    }
    last_success = dict(
        session.execute(
            select(FeedRunResult.feed_id, func.max(FeedRunResult.fetched_at))
            .where(FeedRunResult.status == "ok", FeedRunResult.fetched_at.is_not(None)).group_by(FeedRunResult.feed_id)
        ).all()
    )
    items, warnings = [], []
    for feed, source, category in feeds:
        result = latest.get(feed.feed_id)
        status = result.status if result else "no_data"
        items.append(
            {
                "feed_id": feed.feed_id,
                "source": source_dict(source),
                "category": {"code": category.code, "name": category.name},
                "rss_url": feed.rss_url,
                "status": status,
                "last_fetched_at": iso(last_success.get(feed.feed_id)),
                "new_article_count": result.new_article_count if result else 0,
                "error_message": result.error_message if result else None,
            }
        )
        if status == "error":
            warnings.append(
                {
                    "feed_id": feed.feed_id,
                    "source": source_dict(source),
                    "category": {"code": category.code, "name": category.name},
                    "last_success_at": iso(last_success.get(feed.feed_id)),
                }
            )
    counts = Counter(i["status"] for i in items)
    return {
        "summary": {
            "feeds_total": len(items),
            "feeds_ok": counts["ok"],
            "feeds_error": counts["error"],
            "feeds_no_data": counts["no_data"],
        },
        "warnings": warnings,
        "feeds": items,
    }


def _run_dict(run: Run) -> dict:
    """A run as the API shows it."""
    return {
        "run_id": run.run_id,
        "started_at": iso(run.started_at),
        "finished_at": iso(run.finished_at),
        "status": run.status,
        "new_article_count": run.new_article_count,
        "duplicate_count": run.duplicate_count,
        "failed_feed_count": run.failed_feed_count,
        "error_message": run.error_message,
    }


def status(session: Session) -> dict:
    """The System Status page: feed states, the latest run with its steps, and recent runs."""
    done = latest_done_run(session)
    # A poll imported from the collector has only the "collect" step. The log leaves it out: the pipeline
    # run that imported it repeats its counts. A run that failed at "collect" has a message and stays.
    imported = select(RunStep.run_id).group_by(RunStep.run_id).having(func.count().filter(RunStep.step != "collect") == 0)
    logged = select(Run).where(or_(Run.run_id.not_in(imported), Run.error_message.is_not(None))).order_by(Run.started_at.desc())
    completed = session.scalars(logged.where(Run.status.in_(DONE), Run.data_as_of.is_not(None)).limit(1)).first()
    if completed is None:  # no finished pipeline run yet (only imported polls): show every record
        logged, completed = select(Run).order_by(Run.started_at.desc()), done
    latest = session.scalars(logged.limit(1)).first()
    recent = session.scalars(logged.limit(5))
    latest_dict = None
    if latest:
        steps = {s.step: s for s in session.scalars(select(RunStep).where(RunStep.run_id == latest.run_id))}
        latest_dict = {
            **_run_dict(latest),
            "steps": [
                {
                    "step": name,
                    "status": steps[name].status if name in steps else "pending",
                    "started_at": iso(steps[name].started_at) if name in steps else None,
                    "finished_at": iso(steps[name].finished_at) if name in steps else None,
                }
                for name in STEPS
            ],
        }
    return {
        "data_as_of": iso(done.data_as_of) if done else None,
        **feed_statuses(session),
        "latest_run": latest_dict,
        "last_completed_run": _run_dict(completed) if completed else None,
        "recent_runs": [_run_dict(r) for r in recent],
    }
