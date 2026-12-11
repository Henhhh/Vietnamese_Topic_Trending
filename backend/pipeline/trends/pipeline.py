"""Scores every topic over the latest 24 hours and writes topic_scores for a new run.

    python -m backend.pipeline.trends.pipeline --db --dry-run   # print the ranking, write nothing
    python -m backend.pipeline.trends.pipeline --db             # new run + topic_scores

The window, the previous period and the article counts are the API's own (backend.app.queries), so
the numbers on the dashboard and the score are computed from the same articles. A topic with no
article in the window gets no row, so it drops out of the ranking. Older rows stay as score history.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import MIN_BASELINE
from backend.app.models import Run, RunStep, Topic, TopicScore
from backend.app.queries import DONE, list_sources, load_stats, make_window
from backend.pipeline.trends.scoring import growth_ratio, status_of, trend_score


def score_topics(session: Session, as_of: datetime) -> list[dict]:
    """Score every topic that has an article in the latest 24 hours, as of the given time."""
    window = make_window("24h", as_of)
    stats = {t: s for t, s in load_stats(session, window, None, None).items() if s.count > 0}
    topics = {t.topic_id: t for t in session.scalars(select(Topic).where(Topic.topic_id.in_(list(stats))))}
    source_total = len(list_sources(session))
    max_count = max((s.count for s in stats.values()), default=0)
    rows = []
    for topic_id, s in stats.items():
        is_new = topics[topic_id].first_seen_at >= window.starts[0]
        growth = growth_ratio(s.count, s.prev, MIN_BASELINE)
        rows.append({
            "topic_id": topic_id,
            "title": topics[topic_id].title,
            "count": s.count,
            "sources": len(s.sources),
            "growth": growth,
            "status": status_of(is_new, growth),
            "score": trend_score(s.count, max_count, len(s.sources), source_total, growth, is_new),
        })
    return sorted(rows, key=lambda r: (-r["score"], r["topic_id"]))


def write_scores(session: Session, run_id: int, rows: list[dict]) -> None:
    """Store the scores of one run."""
    session.add_all(
        TopicScore(topic_id=r["topic_id"], run_id=run_id, score=r["score"], status=r["status"]) for r in rows
    )


def latest_collection(session: Session) -> Run | None:
    """The latest finished run that only collected (no scores): what this scoring run is about."""
    return session.scalars(
        select(Run)
        .where(Run.status.in_(DONE), Run.data_as_of.is_not(None), Run.run_id.not_in(select(TopicScore.run_id)))
        .order_by(Run.started_at.desc())
        .limit(1)
    ).first()


def run(session: Session, dry_run: bool = False) -> list[dict]:
    """Score the topics for the latest collection; with dry_run nothing is written."""
    done = latest_collection(session)
    if done is None:
        raise SystemExit("No finished run to take the data time from: run the collector import first.")
    rows = score_topics(session, done.data_as_of)
    if dry_run:
        return rows

    now = datetime.now(timezone.utc)
    # Carry over the counts of the collection being scored, so the Status page does not show 0 new articles.
    new_run = Run(started_at=now, status="running", new_article_count=done.new_article_count,
                  duplicate_count=done.duplicate_count, failed_feed_count=done.failed_feed_count)
    session.add(new_run)
    session.flush()
    step = RunStep(run_id=new_run.run_id, step="score", status="running", started_at=now)
    session.add(step)
    write_scores(session, new_run.run_id, rows)
    # Last: only now does the API see the run (see docs/PIPELINE_HANDOFF.md).
    finished = datetime.now(timezone.utc)
    step.status, step.finished_at = "completed", finished
    new_run.status, new_run.finished_at, new_run.data_as_of = "completed", finished, done.data_as_of
    session.commit()
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", action="store_true", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from backend.app.db import make_session

    with make_session() as s:
        ranked = run(s, args.dry_run)
    counts = {}
    for r in ranked:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(f"{len(ranked)} topics scored {counts}")
    for r in ranked[:10]:
        g = "-" if r["growth"] is None else f"{r['growth']:+.0%}"
        print(f"  {r['score']:5.1f} {r['status']:8} n={r['count']:3} src={r['sources']} growth={g:>6}  {r['title'][:55]}")
