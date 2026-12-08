from scipy.sparse import csr_matrix

from backend.pipeline.clustering.algorithms import merge_close, single_pass
from backend.pipeline.clustering.pipeline import representative, vectorise

# rows: 0,1 share term 0; 2,3 share term 1; 4 is alone (term 2). Rows are L2-normalised.
MATRIX = csr_matrix(
    [[1, 0, 0], [0.9, 0.436, 0], [0, 1, 0], [0, 0.9, 0.436], [0, 0, 1]], dtype=float
)


def test_single_pass_groups_similar_rows_and_keeps_others_apart():
    result = single_pass(MATRIX, order=[0, 1, 2, 3, 4], threshold=0.8)
    assert result[0] == result[1]
    assert result[2] == result[3]
    assert len({result[0], result[2], result[4]}) == 3


def test_single_pass_joins_a_seed_topic_instead_of_starting_a_new_one():
    result = single_pass(MATRIX, order=[1, 2, 3], threshold=0.8, seeds=[[0], [4]])
    assert result[1] == 0  # joined the topic that already holds row 0
    assert result[2] == result[3] >= 2  # new cluster, numbered after the seeds


def test_representative_is_the_row_nearest_the_centre():
    assert representative(MATRIX, [0, 1]) in (0, 1)
    assert representative(MATRIX, [2, 3, 3]) == 3  # row 3 repeated pulls the centre toward it


def test_merge_close_keeps_the_lowest_topic_id():
    groups = {7: [0], 3: [1], 9: [2, 3]}  # rows 0 and 1 are close; 2 and 3 are not close to them
    assert merge_close(MATRIX, groups, threshold=0.8) == {7: 3}


def test_max_span_stops_a_late_article_and_a_wide_merge():
    matrix = vectorise([["vàng", "tăng"]] * 4)
    times = [0.0, 10.0, 60.0, 62.0]  # hours
    result = single_pass(matrix, [0, 1, 2, 3], 0.5, times=times, max_span=48)
    assert result[0] == result[1] != result[2] == result[3]
    assert merge_close(matrix, {1: [0, 1], 2: [2, 3]}, 0.5, times, 48) == {}
    assert merge_close(matrix, {1: [0, 1], 2: [2, 3]}, 0.5, times, 72) == {2: 1}
