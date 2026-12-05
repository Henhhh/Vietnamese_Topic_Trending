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
