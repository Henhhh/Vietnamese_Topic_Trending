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
