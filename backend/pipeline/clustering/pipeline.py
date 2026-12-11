"""Main method for topic detection: TF-IDF + single-pass cosine; writes topics, topic_articles and
topic_hourly_counts.

    python -m backend.pipeline.clustering.pipeline --db --dry-run     # print cluster sizes, write nothing
    python -m backend.pipeline.clustering.pipeline --db               # write topics, topic_articles

Existing topics keep their topic_id and articles. Only articles without a topic are clustered, and
an article first tries to join an existing topic (cosine to its centroid) before starting a new cluster.
A topic never covers more than MAX_SPAN_HOURS, so a story that runs longer continues as a new topic.
A new cluster becomes a topic once it has MIN_SIZE articles; smaller ones stay unassigned and are
tried again on the next run. Afterwards topics whose centres are very close are merged (the lowest
topic_id survives, so its URL keeps working). Topic keywords are the cluster's top TF-IDF terms (P3-3).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from backend.app.models import Article, Topic, TopicArticle, TopicHourlyCount, TopicScore
from backend.pipeline.clustering.algorithms import merge_close, single_pass
from backend.pipeline.nlp.labels import label_clusters
from backend.pipeline.nlp.pipeline import preprocess

# Chosen on hand-labelled pairs (docs/labels/README.md): about 68% of same-topic pairs are one event,
# against 49% with the earlier 0.45 / 0.6 and no time limit.
THRESHOLD = 0.40        # cosine needed to join a cluster
MERGE_THRESHOLD = 0.55  # cosine between two topic centres needed to merge them; above THRESHOLD on purpose
MAX_SPAN_HOURS = 48     # a topic's first and last article are at most this far apart
MIN_SIZE = 2            # articles needed before a cluster is written as a topic


def vectorise(docs: list[list[str]]) -> csr_matrix:
    """TF-IDF over the tokens of Giang's step (title counted x3); rows are L2-normalised."""
    return TfidfVectorizer(analyzer=lambda tokens: tokens, min_df=2).fit_transform(docs).tocsr()


def representative(matrix: csr_matrix, rows: list[int]) -> int:
    """Row nearest to the centre of `rows`."""
    sub = matrix[rows]
    centre = np.asarray(sub.sum(axis=0)).ravel()
    return rows[int(np.argmax(sub @ centre))]


def count_by_hour(session: Session) -> None:
    """Rebuild topic_hourly_counts: articles per topic, source and clock hour (P6-3)."""
    hour = func.date_trunc("hour", Article.effective_at)  # Vietnam is a whole number of hours from UTC
    session.execute(delete(TopicHourlyCount))
    session.execute(insert(TopicHourlyCount).from_select(
        ["topic_id", "hour_start", "source_code", "article_count"],
        select(TopicArticle.topic_id, hour, Article.source_code, func.count())
        .join(Article, Article.article_id == TopicArticle.article_id)
        .group_by(TopicArticle.topic_id, hour, Article.source_code),
    ))


def cluster(session: Session, threshold: float = THRESHOLD, min_size: int = MIN_SIZE,
            merge_threshold: float = MERGE_THRESHOLD, dry_run: bool = False,
            max_span_hours: float | None = MAX_SPAN_HOURS) -> dict:
    """Group the ungrouped articles into topics and write them; with dry_run only the sizes are returned."""
    articles = session.execute(
        select(Article.article_id, Article.title, Article.description, Article.effective_at)
        .order_by(Article.effective_at, Article.article_id)
    ).all()
    row_of = {a.article_id: i for i, a in enumerate(articles)}
    docs = [preprocess(a.title, a.description) for a in articles]
    matrix = vectorise(docs)
    times = [a.effective_at.timestamp() / 3600 for a in articles]

    members: dict[int, list[int]] = {}  # topic_id -> rows already in the database
    for article_id, topic_id in session.execute(select(TopicArticle.article_id, TopicArticle.topic_id)):
        members.setdefault(topic_id, []).append(row_of[article_id])
    topic_ids = list(members)
    assigned = {i for rows in members.values() for i in rows}

    order = [i for i in range(len(articles)) if i not in assigned]
    result = single_pass(matrix, order, threshold, seeds=[members[t] for t in topic_ids],
                         times=times, max_span=max_span_hours)

    grown: dict[int, list[int]] = {}  # cluster number -> new rows
    for row, c in result.items():
        grown.setdefault(c, []).append(row)
    new_clusters = {c: rows for c, rows in grown.items() if c >= len(topic_ids) and len(rows) >= min_size}

    # Final membership of every topic. New topics get a placeholder id above every existing id
    # (so an existing topic always survives a merge) until they are inserted.
    final: dict[int, list[int]] = {t: list(members[t]) + grown.get(k, []) for k, t in enumerate(topic_ids)}
    placeholder = {c: max(topic_ids, default=0) + 1 + n for n, c in enumerate(new_clusters)}
    final.update({placeholder[c]: rows for c, rows in new_clusters.items()})
    merged = merge_close(matrix, final, merge_threshold, times, max_span_hours) if final else {}
    for gone, keep in merged.items():
        final[keep] += final.pop(gone)

    stats = {
        "articles": len(articles),
        "joined_existing": sum(len(r) for c, r in grown.items() if c < len(topic_ids)),
        "new_topics": len(new_clusters),
        "merged_away": len(merged),
        "left_alone": sum(len(r) for c, r in grown.items() if c >= len(topic_ids) and len(r) < min_size),
        "sizes": sorted((len(r) for r in final.values()), reverse=True),
    }
    if dry_run:
        stats["clusters"] = [[articles[i].title for i in rows] for rows in final.values()]
        return stats

    now = datetime.now(timezone.utc)
    changed = {t for t, rows in final.items() if t not in members or len(rows) != len(members[t])}
    for gone, keep in merged.items():
        if gone in members:  # an existing topic: move its articles, drop its scores, then the row itself
            session.execute(update(TopicArticle).where(TopicArticle.topic_id == gone).values(topic_id=keep))
            session.execute(delete(TopicScore).where(TopicScore.topic_id == gone))
            session.execute(delete(TopicHourlyCount).where(TopicHourlyCount.topic_id == gone))
    session.flush()
    for gone in merged:
        if gone in members:
            session.execute(delete(Topic).where(Topic.topic_id == gone))

    new_id = {}  # placeholder -> the id the database gives the new topic
    for t in [t for t in final if t not in members]:
        topic = Topic(title="", keywords=[], first_seen_at=articles[final[t][0]].effective_at, updated_at=now)
        session.add(topic)
        session.flush()
        new_id[t] = topic.topic_id
    final = {new_id.get(t, t): rows for t, rows in final.items()}
    changed = {new_id.get(t, t) for t in changed}

    labels = dict(zip(final, label_clusters([[docs[i] for i in rows] for rows in final.values()])))
    for topic_id, rows in final.items():
        rep = representative(matrix, rows)
        topic = session.get(Topic, topic_id)
        topic.title = articles[rep].title
        topic.representative_article_id = articles[rep].article_id
        topic.keywords = labels[topic_id]
        if topic_id in changed:
            topic.updated_at = now
        session.add_all(TopicArticle(article_id=articles[i].article_id, topic_id=topic_id)
                        for i in rows if i not in assigned)
    session.flush()
    count_by_hour(session)
    session.commit()
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", action="store_true", required=True)
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--merge-threshold", type=float, default=MERGE_THRESHOLD)
    ap.add_argument("--min-size", type=int, default=MIN_SIZE)
    ap.add_argument("--max-span-hours", type=float, default=MAX_SPAN_HOURS,
                    help="longest first-to-last time a topic may cover")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from backend.app.db import make_session

    with make_session() as s:
        out = cluster(s, args.threshold, args.min_size, args.merge_threshold, args.dry_run, args.max_span_hours)
    sizes = out.pop("sizes")
    out.pop("clusters", None)
    print(out, f"largest={sizes[:10]}")
