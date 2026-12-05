"""Needs TEST_DATABASE_URL like backend/tests (see backend/tests/conftest.py)."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app.models import Run, RunStep
from backend.pipeline.run import repeat, run_pipeline
from backend.tests.conftest import URL, schema, session  # noqa: F401  (fixtures)
from backend.app.db import make_session

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


def collection(session, failed_feeds=0, status="completed"):
    run = Run(started_at=NOW - timedelta(hours=1), finished_at=NOW, status=status, data_as_of=NOW - timedelta(hours=1),
              new_article_count=7, duplicate_count=3, failed_feed_count=failed_feeds)
    session.add(run)
    session.commit()


def noop(session, run_id):
    pass


def steps_of(session, run_id):
    return {s.step: s.status for s in session.scalars(select(RunStep).where(RunStep.run_id == run_id))}


def test_a_run_is_completed_with_the_counts_of_its_collection(session):
    collection(session)
    run_id = run_pipeline(lambda: make_session(URL), {"collect": noop, "nlp": noop, "cluster": noop, "score": noop})
    session.expire_all()
    run = session.get(Run, run_id)
    assert (run.status, run.new_article_count, run.duplicate_count) == ("completed", 7, 3)
    assert run.data_as_of == NOW - timedelta(hours=1) and run.finished_at is not None
    assert steps_of(session, run_id) == {"collect": "completed", "nlp": "completed", "cluster": "completed", "score": "completed"}


def test_a_failed_feed_makes_the_run_partial_not_failed(session):
    collection(session, failed_feeds=2, status="partial")
    run_id = run_pipeline(lambda: make_session(URL), {"nlp": noop})
    session.expire_all()
    run = session.get(Run, run_id)
    assert run.status == "partial" and run.failed_feed_count == 2 and run.data_as_of is not None


def test_a_failing_step_fails_the_run_and_hides_it_from_the_dashboard(session):
    collection(session)

    def broken(session, run_id):
        raise ValueError("boom")

    with pytest.raises(ValueError):
        run_pipeline(lambda: make_session(URL), {"nlp": noop, "cluster": broken, "score": noop})
    session.expire_all()
    run = session.scalars(select(Run).where(Run.status == "failed")).one()
    assert run.data_as_of is None and run.error_message == "cluster: boom"
    assert steps_of(session, run.run_id) == {"nlp": "completed", "cluster": "failed"}  # score never started


def test_repeat_keeps_going_after_a_failed_run_and_waits_out_the_rest_of_the_interval():
    calls, slept = [], []

    def run_once():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("step failed")  # the run itself is already recorded as failed

    def sleep(seconds):
        slept.append(seconds)
        if len(slept) == 2:
            raise KeyboardInterrupt  # Ctrl+C

    clock = iter([0, 40, 900, 905]).__next__  # run 1 took 40 s, run 2 took 5 s
    with pytest.raises(KeyboardInterrupt):
        repeat(run_once, minutes=15, sleep=sleep, clock=clock)
    assert len(calls) == 2 and slept == [860, 895]


def test_ctrl_c_in_a_step_does_not_leave_the_run_running(session):
    collection(session)

    def interrupted(session, run_id):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run_pipeline(lambda: make_session(URL), {"nlp": interrupted})
    session.expire_all()
    assert session.scalars(select(Run.status).order_by(Run.run_id.desc())).first() == "failed"
