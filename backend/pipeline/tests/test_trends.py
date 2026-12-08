from datetime import datetime, timedelta

from backend.app.queries import VN, make_window
from backend.pipeline.trends.scoring import growth_ratio, status_of, trend_score


def test_growth_is_unknown_when_the_previous_period_is_too_small():
    assert growth_ratio(10, 2, min_baseline=3) is None
    assert growth_ratio(9, 3, min_baseline=3) == 2.0
    assert growth_ratio(2, 4, min_baseline=3) == -0.5


def test_status_rules():
    assert status_of(is_new=True, growth=-0.9) == "new"  # new wins over any growth
    assert status_of(False, 0.5) == "rising"
    assert status_of(False, -0.3) == "falling"
    assert status_of(False, 0.1) == "stable"
    assert status_of(False, None) == "stable"  # no baseline, nothing to claim


def test_score_stays_between_0_and_100_and_rewards_growth_sources_and_novelty():
    top = trend_score(count=20, max_count=20, source_count=4, source_total=4, growth=5.0, is_new=True)
    assert top == 100
    assert trend_score(0, 20, 0, 4, None, False) == 0
    base = trend_score(5, 20, 2, 4, 0.0, False)
    assert trend_score(5, 20, 2, 4, 1.0, False) > base  # more growth
    assert trend_score(5, 20, 4, 4, 0.0, False) > base  # more sources
    assert trend_score(5, 20, 2, 4, 0.0, True) > base   # new topic
    assert trend_score(5, 20, 2, 4, -0.8, False) == base  # a drop never scores below no growth


def test_each_range_has_its_own_baseline_of_equal_length():
    as_of = datetime(2026, 12, 9, 3, 30, tzinfo=VN)
    six = make_window("6h", as_of)  # same hours on the previous day
    assert six.starts[0] == datetime(2026, 12, 8, 22, tzinfo=VN)
    assert (six.prev_start, six.prev_end) == (six.starts[0] - timedelta(days=1), as_of - timedelta(days=1))
    assert six.baseline == "same_hours_yesterday"
    for code, first in (("24h", datetime(2026, 12, 8, 4, tzinfo=VN)), ("7d", datetime(2026, 12, 3, tzinfo=VN))):
        window = make_window(code, as_of)  # the period just before, as long as the current one
        assert window.starts[0] == first and window.prev_end == first
        assert window.prev_end - window.prev_start == as_of - first
        assert window.baseline == "previous_period"
