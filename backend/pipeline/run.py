"""The whole processing flow in one command (P1-3): collect, nlp, cluster, score.

    python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3
    python -m backend.pipeline.run            # skip the import, process what is already in the database
    python -m backend.pipeline.run --collector-db collector/data/collector.sqlite3 --every 15   # repeat

Follows docs/PIPELINE_HANDOFF.md: a `runs` row with status `running` is inserted first and a
`run_steps` row as each step starts; the run becomes visible to the API only at the end, when its
status is set to `completed` (every feed of the latest collection was read) or `partial` (some feed
failed, "Hoàn thành một phần") together with `data_as_of`. A feed that fails never stops the flow: the
collector already records it and the other feeds' articles are processed. If a step itself raises, the
run is marked `failed` with the message and no `data_as_of`, so the dashboard keeps the previous data.
"""
from __future__ import annotations

import argparse
import sqlite3
import tempfile
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.import_collector import import_articles, import_runs
from backend.app.models import Run, RunStep
from backend.pipeline.clustering.pipeline import cluster
from backend.pipeline.nlp.pipeline import run as write_keywords
from backend.pipeline.trends.pipeline import latest_collection, score_topics, write_scores
from collector.storage import SQLiteStore

Step = Callable[[Session, int], None]  # (session, run_id)


def _now() -> datetime:
    """The current time in UTC."""
    return datetime.now(timezone.utc)


def collect_step(collector_db: str | None) -> Step:
    """Step "collect": import the collector file (through a copy) into the database."""
    def step(session: Session, run_id: int) -> None:
        """Import the collector articles and poll results, or just use what is already in the database."""
        if collector_db:
            # The collector writes to its file all the time: read a consistent copy, never the live file.
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                copy = str(Path(tmp) / "collector.sqlite3")
                source = sqlite3.connect(f"{Path(collector_db).resolve().as_uri()}?mode=ro", uri=True)
                target = sqlite3.connect(copy)
                try:
                    source.backup(target)
                finally:
                    source.close()
                    target.close()
                import_articles(session, SQLiteStore(copy))
                import_runs(session, copy)
                session.commit()
        if latest_collection(session) is None:
            raise RuntimeError("no finished collection in the database: give --collector-db")

    return step


def nlp_step(session: Session, run_id: int) -> None:
    """Step "nlp": write the keywords of every article."""
    write_keywords(session)


def cluster_step(session: Session, run_id: int) -> None:
    """Step "cluster": group new articles into topics."""
    cluster(session)


def score_step(session: Session, run_id: int) -> None:
    """Step "score": compute the trend score and status of every active topic."""
    collection = latest_collection(session)
    write_scores(session, run_id, score_topics(session, collection.data_as_of))
    session.commit()


def default_steps(collector_db: str | None) -> dict[str, Step]:
    """The four steps in order."""
    return {"collect": collect_step(collector_db), "nlp": nlp_step, "cluster": cluster_step, "score": score_step}


def run_pipeline(session_factory: Callable[[], Session], steps: dict[str, Step]) -> int:
    """Runs the steps in order and returns the run_id. Raises after recording a failed run."""
    with session_factory() as session:
        run = Run(started_at=_now(), status="running")
        session.add(run)
        session.commit()
        run_id = run.run_id

    for name, step in steps.items():
        with session_factory() as session:
            session.add(RunStep(run_id=run_id, step=name, status="running", started_at=_now()))
            session.commit()
            began = time.monotonic()
            try:
                step(session, run_id)
            except BaseException as error:  # also Ctrl+C: never leave a run "running"; record it, then let it surface
                session.rollback()
                failed_step = session.get(RunStep, (run_id, name))
                failed_step.status, failed_step.finished_at = "failed", _now()
                failed = session.get(Run, run_id)
                failed.status, failed.finished_at = "failed", _now()
                failed.error_message = f"{name}: {error}"
                session.commit()
                raise
            done = session.get(RunStep, (run_id, name))
            done.status, done.finished_at = "completed", _now()
            session.commit()
        print(f"  {name:8} done in {time.monotonic() - began:.1f}s")

    with session_factory() as session:
        collection = latest_collection(session)
        run = session.get(Run, run_id)
        # Last: only now does the API see the run.
        run.new_article_count = collection.new_article_count
        run.duplicate_count = collection.duplicate_count
        run.failed_feed_count = collection.failed_feed_count
        run.finished_at = _now()
        run.data_as_of = collection.data_as_of
        run.status = "partial" if collection.failed_feed_count else "completed"
        session.commit()
        return run_id


def repeat(run_once: Callable[[], None], minutes: float, sleep=time.sleep, clock=time.monotonic) -> None:
    """Calls run_once forever, starting one every `minutes`. A failed run is reported and the loop goes on;
    Ctrl+C stops it."""
    while True:
        began = clock()
        try:
            run_once()
        except Exception as error:  # run_pipeline has already recorded the run as failed
            print(f"run failed: {error}")
        sleep(max(0.0, minutes * 60 - (clock() - began)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--collector-db", help="collector SQLite file to import first (read through a copy)")
    ap.add_argument("--every", type=float, metavar="MINUTES", help="repeat forever, one run started every MINUTES")
    args = ap.parse_args()
    from backend.app.db import make_session

    def run_once() -> None:
        print(f"pipeline run {datetime.now():%H:%M:%S}:")
        finished = run_pipeline(make_session, default_steps(args.collector_db))
        with make_session() as s:
            r = s.get(Run, finished)
            print(f"run {r.run_id} {r.status}, data as of {r.data_as_of:%Y-%m-%d %H:%M}, "
                  f"{r.failed_feed_count} feed(s) failed in that collection")

    if args.every:
        repeat(run_once, args.every)
    else:
        run_once()
