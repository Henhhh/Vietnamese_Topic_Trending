"""Main method for topic detection: TF-IDF + single-pass cosine; writes topics and topic_articles.

    python -m backend.pipeline.clustering.pipeline --db --dry-run     # print cluster sizes, write nothing
    python -m backend.pipeline.clustering.pipeline --db               # write topics, topic_articles

Existing topics keep their topic_id and articles. Only articles without a topic are clustered, and
an article first tries to join an existing topic (cosine to its centroid) before starting a new cluster.
A new cluster becomes a topic once it has MIN_SIZE articles; smaller ones stay unassigned and are
tried again on the next run.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Article, ArticleKeyword, Topic, TopicArticle
from backend.pipeline.clustering.algorithms import single_pass
from backend.pipeline.nlp.pipeline import preprocess

THRESHOLD = 0.45  # cosine needed to join a cluster; provisional (picked by eye), to be swept against labelled pairs
MIN_SIZE = 2      # articles needed before a cluster is written as a topic


def vectorise(articles: list) -> csr_matrix:
    """TF-IDF over the same tokens Giang's step produces (title counted x3); rows are L2-normalised."""
    docs = [preprocess(a.title, a.description) for a in articles]
    return TfidfVectorizer(analyzer=lambda tokens: tokens, min_df=2).fit_transform(docs).tocsr()


def representative(matrix: csr_matrix, rows: list[int]) -> int:
    """Row nearest to the centre of `rows`."""
    sub = matrix[rows]
    centre = np.asarray(sub.sum(axis=0)).ravel()
    return rows[int(np.argmax(sub @ centre))]


def cluster(session: Session, threshold: float = THRESHOLD, min_size: int = MIN_SIZE,
            dry_run: bool = False) -> dict:
    articles = session.execute(
        select(Article.article_id, Article.title, Article.description, Article.effective_at)
        .order_by(Article.effective_at, Article.article_id)
    ).all()
    row_of = {a.article_id: i for i, a in enumerate(articles)}
    matrix = vectorise(articles)

    members: dict[int, list[int]] = {}
    for article_id, topic_id in session.execute(select(TopicArticle.article_id, TopicArticle.topic_id)):
        members.setdefault(topic_id, []).append(row_of[article_id])
    topic_ids = list(members)
    assigned = {i for rows in members.values() for i in rows}

    order = [i for i in range(len(articles)) if i not in assigned]
    result = single_pass(matrix, order, threshold, seeds=[members[t] for t in topic_ids])

    grown: dict[int, list[int]] = {}  # cluster number -> new rows
    for row, c in result.items():
        grown.setdefault(c, []).append(row)
    new_clusters = {c: rows for c, rows in grown.items() if c >= len(topic_ids)}
    stats = {
        "articles": len(articles),
        "joined_existing": sum(len(r) for c, r in grown.items() if c < len(topic_ids)),
        "new_topics": sum(1 for r in new_clusters.values() if len(r) >= min_size),
        "left_alone": sum(len(r) for r in new_clusters.values() if len(r) < min_size),
        "sizes": sorted((len(r) for r in new_clusters.values() if len(r) >= min_size), reverse=True),
    }
    if dry_run:
        stats["clusters"] = [[articles[i].title for i in rows] for rows in new_clusters.values()
                             if len(rows) >= min_size]
        return stats

    now = datetime.now(timezone.utc)
    touched: dict[int, list[int]] = {}  # topic_id -> all member rows after this run
    for c, rows in grown.items():
        if c < len(topic_ids):
            touched[topic_ids[c]] = members[topic_ids[c]] + rows
        elif len(rows) >= min_size:
            topic = Topic(title="", keywords=[], first_seen_at=articles[rows[0]].effective_at, updated_at=now)
            session.add(topic)
            session.flush()
            touched[topic.topic_id] = rows
    for topic_id, rows in touched.items():
        rep = representative(matrix, rows)
        topic = session.get(Topic, topic_id)
        topic.title = articles[rep].title
        topic.representative_article_id = articles[rep].article_id
        topic.keywords = top_keywords(session, [articles[i].article_id for i in rows])
        topic.updated_at = now
        known = set(members.get(topic_id, []))
        session.add_all(TopicArticle(article_id=articles[i].article_id, topic_id=topic_id)
                        for i in rows if i not in known)
    session.commit()
    return stats


def top_keywords(session: Session, article_ids: list[int], k: int = 3) -> list[str]:
    """The k keywords found in the most articles of the topic."""
    counts = Counter(session.scalars(
        select(ArticleKeyword.keyword).where(ArticleKeyword.article_id.in_(article_ids))))
    return [kw for kw, _ in sorted(counts.items(), key=lambda p: (-p[1], p[0]))[:k]]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", action="store_true", required=True)
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--min-size", type=int, default=MIN_SIZE)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from backend.app.db import make_session

    with make_session() as s:
        out = cluster(s, args.threshold, args.min_size, args.dry_run)
    sizes = out.pop("sizes")
    out.pop("clusters", None)
    print(out, f"largest={sizes[:10]}")
