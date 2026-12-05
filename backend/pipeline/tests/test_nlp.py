from backend.pipeline.nlp.cleaning import clean
from backend.pipeline.nlp.keywords import extract_keywords
from backend.pipeline.nlp.pipeline import keywords_for, preprocess
from backend.pipeline.nlp.stopwords import remove_stopwords


def test_clean_normalises_html_and_unicode():
    decomposed = "Việt Nam"  # NFD form
    assert clean(f"<b>{decomposed}</b> &amp; http://x.vn/a  Hà  Nội") == "việt nam & hà nội"


def test_remove_stopwords():
    assert remove_stopwords(["giá_vàng", "của", "và", "tăng"]) == ["giá_vàng", "tăng"]


def test_preprocess_drops_punctuation_numbers_stopwords():
    tokens = preprocess("Giá vàng hôm nay tăng 5%!", "Của người dân Hà Nội.")
    assert "giá_vàng" in tokens or "giá" in tokens
    assert not {"!", "5", "%", "của", "hôm_nay"} & set(tokens)


def test_keywords_use_spaces_and_rank_by_tfidf():
    docs = [["giá_vàng", "giá_vàng", "tăng"], ["bóng_đá", "tăng", "điểm"], ["bóng_đá", "giảm"]]
    kws = extract_keywords(docs, k=2)
    assert kws[0] == ["giá vàng", "tăng"]  # repeated + rarer term first
    assert all("_" not in w for row in kws for w in row)


def test_empty_batch_and_empty_doc():
    assert extract_keywords([[], []]) == [[], []]
    assert keywords_for([("", "")]) == [[]]


def test_read_sqlite_uses_description(tmp_path):  # path contains a space, as Windows paths often do
    import sqlite3

    from backend.pipeline.nlp.pipeline import _read_sqlite, keywords_for

    db = tmp_path / "a b" / "c.sqlite3"
    db.parent.mkdir()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE articles (url TEXT, title TEXT, description TEXT)")
    con.execute("INSERT INTO articles VALUES ('u', 'Giá vàng tăng', 'Vàng SJC vượt mốc')")
    con.commit()
    con.close()
    rows = _read_sqlite(str(db))
    assert rows == [{"url": "u", "title": "Giá vàng tăng", "description": "Vàng SJC vượt mốc"}]
    assert any("sjc" in w for w in keywords_for([(rows[0]["title"], rows[0]["description"])])[0])


def test_title_words_outrank_rare_description_words():
    rows = [("Vàng", f"zq{i}") for i in range(5)] + [("Bóng", f"zq{i}") for i in range(5, 10)]
    assert keywords_for(rows, k=1)[0] == ["vàng"]


def test_single_characters_and_money_units_are_dropped():
    tokens = preprocess("U 17 thắng 5 tỷ USD", "u triệu đồng")
    assert not {"u", "tỷ", "usd", "triệu", "đồng"} & set(tokens)
    assert "thắng" in tokens


def test_cluster_labels_name_the_event_not_the_shared_word():
    from backend.pipeline.nlp.labels import label_clusters

    gold = [["giá_vàng", "việt_nam"], ["giá_vàng", "tăng", "việt_nam"]]
    football = [["bóng_đá", "việt_nam"], ["bóng_đá", "u17", "việt_nam"]]
    assert label_clusters([gold, football], k=1) == [["giá vàng"], ["bóng đá"]]
