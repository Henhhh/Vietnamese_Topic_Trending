"""Database schema v1. Mirrors docs/SCHEMA_REVIEW.md section 3."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    ARRAY,
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class of all tables."""
    pass


TZ = DateTime(timezone=True)


class Source(Base):
    """A news site (VnExpress, Tuổi Trẻ, Thanh Niên, Dân trí)."""
    __tablename__ = "sources"
    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)


class Category(Base):
    """One of the 5 shared categories."""
    __tablename__ = "categories"
    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)


class Feed(Base):
    """One RSS feed: a source and a category."""
    __tablename__ = "feeds"
    __table_args__ = (UniqueConstraint("source_code", "category_code"),)
    feed_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    source_code: Mapped[str] = mapped_column(ForeignKey("sources.code"))
    category_code: Mapped[str] = mapped_column(ForeignKey("categories.code"))
    rss_url: Mapped[str] = mapped_column(Text, unique=True)


class Article(Base):
    """One article: unique per source and URL; `effective_at` is its publish time, or first seen if the feed gave none."""
    __tablename__ = "articles"
    __table_args__ = (UniqueConstraint("source_code", "url"),)
    article_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source_code: Mapped[str] = mapped_column(ForeignKey("sources.code"))
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, server_default="")
    published_at: Mapped[datetime | None] = mapped_column(TZ)
    first_seen_at: Mapped[datetime] = mapped_column(TZ)
    last_seen_at: Mapped[datetime] = mapped_column(TZ)
    effective_at: Mapped[datetime] = mapped_column(
        TZ, Computed("COALESCE(published_at, first_seen_at)", persisted=True)
    )


Index("ix_articles_effective", Article.effective_at.desc(), Article.article_id.desc())


class ArticleFeed(Base):
    """Which feeds an article appeared in."""
    __tablename__ = "article_feeds"
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.article_id", ondelete="CASCADE"), primary_key=True
    )
    feed_id: Mapped[int] = mapped_column(ForeignKey("feeds.feed_id"), primary_key=True)


class ArticleKeyword(Base):
    """A keyword of an article (the top TF-IDF terms)."""
    __tablename__ = "article_keywords"
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.article_id", ondelete="CASCADE"), primary_key=True
    )
    keyword: Mapped[str] = mapped_column(Text, primary_key=True)


class Run(Base):
    """One pipeline run: its status and the time the data is as of."""
    __tablename__ = "runs"
    __table_args__ = (
        CheckConstraint("status IN ('running','completed','partial','failed')", name="ck_runs_status"),
    )
    run_id: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(TZ)
    finished_at: Mapped[datetime | None] = mapped_column(TZ)
    status: Mapped[str] = mapped_column(Text)
    data_as_of: Mapped[datetime | None] = mapped_column(TZ)
    new_article_count: Mapped[int] = mapped_column(Integer, server_default="0")
    duplicate_count: Mapped[int] = mapped_column(Integer, server_default="0")
    failed_feed_count: Mapped[int] = mapped_column(Integer, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)


class RunStep(Base):
    """One step of a run (collect, nlp, cluster or score) and its status."""
    __tablename__ = "run_steps"
    __table_args__ = (
        CheckConstraint("step IN ('collect','nlp','cluster','score')", name="ck_run_steps_step"),
        CheckConstraint(
            "status IN ('completed','running','pending','failed')", name="ck_run_steps_status"
        ),
    )
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True)
    step: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(TZ)
    finished_at: Mapped[datetime | None] = mapped_column(TZ)


class FeedRunResult(Base):
    """How one feed was read in one run."""
    __tablename__ = "feed_run_results"
    __table_args__ = (CheckConstraint("status IN ('ok','error')", name="ck_feed_run_results_status"),)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True)
    feed_id: Mapped[int] = mapped_column(ForeignKey("feeds.feed_id"), primary_key=True)
    status: Mapped[str] = mapped_column(Text)
    fetched_at: Mapped[datetime | None] = mapped_column(TZ)
    new_article_count: Mapped[int] = mapped_column(Integer, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)


class Topic(Base):
    """A group of articles about one event."""
    __tablename__ = "topics"
    topic_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    keywords: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    representative_article_id: Mapped[int | None] = mapped_column(ForeignKey("articles.article_id"))
    first_seen_at: Mapped[datetime] = mapped_column(TZ)
    updated_at: Mapped[datetime] = mapped_column(TZ)


class TopicArticle(Base):
    """The topic an article belongs to (at most one)."""
    __tablename__ = "topic_articles"
    __table_args__ = (Index("ix_topic_articles_topic", "topic_id"),)
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.article_id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.topic_id"))


class TopicScore(Base):
    """The trend score (0-100) and status of a topic in one run."""
    __tablename__ = "topic_scores"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_topic_scores_score"),
        CheckConstraint(
            "status IN ('rising','new','stable','falling')", name="ck_topic_scores_status"
        ),
    )
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.topic_id"), primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True)
    score: Mapped[float] = mapped_column(Numeric(5, 2))
    status: Mapped[str] = mapped_column(Text)


class TopicHourlyCount(Base):
    """Articles of a topic per source and clock hour."""
    __tablename__ = "topic_hourly_counts"
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.topic_id"), primary_key=True)
    hour_start: Mapped[datetime] = mapped_column(TZ, primary_key=True)
    source_code: Mapped[str] = mapped_column(ForeignKey("sources.code"), primary_key=True)
    article_count: Mapped[int] = mapped_column(Integer)
